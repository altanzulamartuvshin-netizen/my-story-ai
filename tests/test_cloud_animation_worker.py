import copy
import json
import sqlite3
import subprocess
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

from cloud_animation_worker import execute_order, D1Query, QueueUncertain
from studio_animation import run
from studio_media import sha256

ORDER='a'*32
WORKER='b'*32
ADMIN='c'*32
OTHER='d'*32

class WorkerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.source=cls.root/'source';cls.source.mkdir()
        cls.book=cls.root/'book.epub'
        with zipfile.ZipFile(cls.book,'w') as z:
            z.writestr('mimetype','application/epub+zip')
            z.writestr('EPUB/package.opf','<package xmlns="http://www.idpf.org/2007/opf"><spine>'+''.join(f'<itemref idref="p{i}"/>' for i in range(13))+'</spine></package>')
        cls.pages=[]
        for i in range(13):
            stem=cls.source/f'page-{i:02}'
            png=stem.with_suffix('.png');wav=stem.with_suffix('.wav')
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:size=128x128','-frames:v','1','-threads','1',str(png)],check=True)
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*6000)
            cls.pages.append({'page':i,'image_sha256':sha256(png),'audio_sha256':sha256(wav),'motion':'Gentle motion.'})
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def setUp(self):
        self.job=self.root/self._testMethodName
        self.conn=sqlite3.connect(':memory:');self.conn.row_factory=sqlite3.Row
        self.conn.executescript(Path('cloud/order_queue.sql').read_text())
        self.clock=1000000;self.calls=0
        self.manifest={'schema':1,'mode':'SYNTHETIC_TEST','book_sha256':sha256(self.book),'pages':copy.deepcopy(self.pages)}
        self.add(ORDER,'animation',39900)
        self.add(OTHER,'audio',25900)
    def tearDown(self):self.conn.close()
    def add(self,id,package,price):
        self.conn.execute("INSERT INTO cloud_test_orders(id,owner_id,request_key,package_id,catalog_version,price_mnt,state,created,updated,authorized_by) VALUES(?,?,?,?,'2026-12-10-v1',?,'QUEUED',1,1,?)",(id,'e'*32,id,package,price,ADMIN));self.conn.commit()
    def query(self,sql,args):
        rows=self.conn.execute(sql,args).fetchall();self.conn.commit();return [dict(r) for r in rows]
    def status(self,id=ORDER):return self.query('SELECT * FROM cloud_test_orders WHERE id=?',[id])[0]
    def render(self,book,source,manifest,job):
        self.calls+=1
        def fixture(image,motion,frames,seed,output):
            subprocess.run(['ffmpeg','-v','error','-loop','1','-framerate','24','-i',str(image),'-frames:v',str(frames),'-an','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(output)],check=True)
        return run(book,source,manifest,job,fixture,'synthetic-fixture-v1')
    def execute(self,**kw):
        args=dict(query=self.query,order_id=ORDER,worker_id=WORKER,book=self.book,source=self.source,manifest=self.manifest,job=self.job,render=self.render,clock=lambda:self.clock,lease_ms=120000)
        args.update(kw);return execute_order(**args)
    def test_real_assembly_and_idempotent_replay(self):
        r=self.execute();self.assertEqual(r['state'],'ASSEMBLED_TEST');self.assertFalse(r['release_allowed']);self.assertEqual(self.calls,1)
        self.assertEqual(self.status()['manifest_sha256'],sha256(self.job/'cloud-receipt.json'))
        self.assertEqual(self.status(OTHER)['state'],'QUEUED')
        self.assertEqual(self.execute()['state'],'ASSEMBLED_TEST');self.assertEqual(self.calls,1)
    def test_wrong_package_not_claimed(self):
        r=self.execute(order_id=OTHER);self.assertEqual(r['state'],'NOT_CLAIMED');self.assertEqual(self.calls,0);self.assertEqual(self.status(OTHER)['state'],'QUEUED')
    def test_bad_manifest_precedes_claim(self):
        self.manifest['pages'][0]['image_sha256']='0'*64
        with self.assertRaises(ValueError):self.execute()
        self.assertEqual(self.status()['state'],'QUEUED');self.assertEqual(self.calls,0)
    def test_failed_render_is_interrupted_never_retried(self):
        def fail(*a):self.calls+=1;raise RuntimeError('unknown')
        with self.assertRaises(RuntimeError):self.execute(render=fail)
        self.assertEqual(self.status()['state'],'INTERRUPTED');self.assertEqual(self.execute()['state'],'NOT_CLAIMED');self.assertEqual(self.calls,1)
    def test_expired_claim_cannot_complete(self):
        def late(*a):
            result=self.render(*a);self.clock+=120001;return result
        with self.assertRaises(QueueUncertain):self.execute(render=late)
        self.assertNotEqual(self.status()['state'],'ASSEMBLED_TEST');self.assertEqual(self.execute()['state'],'NOT_CLAIMED');self.assertEqual(self.calls,1)
    def test_lost_claim_response_never_renders(self):
        def lost(sql,args):
            rows=self.query(sql,args)
            if "SET state='RUNNING'" in sql:raise QueueUncertain('lost')
            return rows
        with self.assertRaises(QueueUncertain):self.execute(query=lost)
        self.assertEqual(self.status()['state'],'RUNNING');self.assertEqual(self.calls,0)
        self.assertEqual(self.execute()['state'],'NOT_CLAIMED')
    def test_lost_completion_response_reconciles_without_render(self):
        def lost(sql,args):
            rows=self.query(sql,args)
            if "SET state='ASSEMBLED_TEST'" in sql:raise QueueUncertain('lost')
            return rows
        with self.assertRaises(QueueUncertain):self.execute(query=lost)
        self.assertEqual(self.status()['state'],'ASSEMBLED_TEST');self.assertEqual(self.execute()['state'],'ASSEMBLED_TEST');self.assertEqual(self.calls,1)
    def test_corrupt_delivery_never_replays(self):
        self.execute();(self.job/'delivery'/'animation.mp4').write_bytes(b'bad')
        with self.assertRaises(ValueError):self.execute()
        self.assertEqual(self.calls,1)
    def test_other_worker_cannot_publish(self):
        def steal(*a):
            result=self.render(*a);self.query('UPDATE cloud_test_orders SET worker_id=? WHERE id=?',[OTHER,ORDER]);return result
        with self.assertRaises(QueueUncertain):self.execute(render=steal)
        self.assertNotEqual(self.status()['state'],'ASSEMBLED_TEST')
    def test_invalid_rest_config(self):
        for account,db,token in [('bad','11111111-1111-1111-1111-111111111111','a'*32),('a'*32,'https://evil.example','a'*32),('a'*32,'11111111-1111-1111-1111-111111111111','bad\nsecret')]:
            with self.assertRaises(ValueError):D1Query(account,db,token)

if __name__=='__main__':unittest.main()
