import copy
import json
import math
import sqlite3
import struct
import subprocess
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

from cloud_audio_worker import execute_audio_order
from cloud_animation_worker import QueueUncertain
from studio_media import sha256

ORDER = 'a'*32
WORKER = 'b'*32
ADMIN = 'c'*32
OTHER = 'd'*32

class AudioOrderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.job = self.root/'job'
        self.book = self.root/'book.epub'
        self.source = self.root/'source'
        self.source.mkdir()
        with zipfile.ZipFile(self.book,'w') as z:
            z.writestr('mimetype','application/epub+zip')
            z.writestr('EPUB/package.opf','<package xmlns="http://www.idpf.org/2007/opf"><spine>'+''.join(f'<itemref idref="p{i}"/>' for i in range(13))+'</spine></package>')
            for i in range(13): z.writestr(f'EPUB/p{i}.xhtml',f'<html><body><p>Test {i}</p></body></html>')
        pages=[]
        self.samples=0
        for i in range(13):
            path=self.source/f'page-{i:02}.wav'
            n=6000+37*i
            self.samples+=n
            with wave.open(str(path),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed'))
                w.writeframes(b''.join(struct.pack('<h',int(1000*math.sin(2*math.pi*(220+i*7)*j/24000))) for j in range(n)))
            pages.append({'page':i,'audio_sha256':sha256(path)})
        self.manifest={'schema':1,'mode':'SYNTHETIC_TEST','package_id':'audio','book_sha256':sha256(self.book),'pages':pages}
        self.dbpath=self.root/'queue.sqlite'
        self.db=sqlite3.connect(self.dbpath)
        self.db.row_factory=sqlite3.Row
        self.addCleanup(lambda:self.db.close())
        self.db.executescript(Path('cloud/order_queue.sql').read_text())
        self.add(ORDER,'audio',25900)
        self.add(OTHER,'animation',39900)
        self.clock=1000000
    def add(self,id,package,price,state='QUEUED'):
        self.db.execute('INSERT INTO cloud_test_orders(id,owner_id,request_key,package_id,catalog_version,price_mnt,state,created,updated,authorized_by) VALUES(?,?,?,?,?,?,?,?,?,?)',(id,'e'*32,id,package,'2026-12-10-v1',price,state,1,1,None if state=='AWAITING_SANDBOX_AUTH' else ADMIN))
        self.db.commit()
    def query(self,sql,args):
        rows=self.db.execute(sql,args).fetchall();self.db.commit();return [dict(r) for r in rows]
    def state(self,id=ORDER):return self.query('SELECT * FROM cloud_test_orders WHERE id=?',[id])[0]
    def execute(self,**kw):
        args=dict(query=self.query,order_id=ORDER,worker_id=WORKER,book=self.book,source=self.source,manifest=self.manifest,job=self.job,clock=lambda:self.clock,lease_ms=120000)
        args.update(kw);return execute_audio_order(**args)
    def test_real_ffmpeg_delivery_and_receipt(self):
        r=self.execute();self.assertEqual(r,{'state':'ASSEMBLED_TEST','release_allowed':False,'reused':False})
        receipt=json.loads((self.job/'cloud-receipt.json').read_text())
        self.assertEqual(self.state()['manifest_sha256'],sha256(self.job/'cloud-receipt.json'))
        self.assertEqual(receipt['result']['audio_samples'],self.samples)
        self.assertEqual(receipt['result']['timeline'][-1]['end_sample'],self.samples)
        self.assertEqual((self.job/'delivery'/'book.epub').read_bytes(),self.book.read_bytes())
        mp3=self.job/'delivery'/'narration.mp3'
        self.assertEqual(receipt['result']['artifacts']['narration.mp3'],sha256(mp3))
        decoded=subprocess.check_output(['ffmpeg','-v','error','-i',str(mp3),'-ac','1','-ar','24000','-f','s16le','pipe:1'])
        self.assertEqual(len(decoded),self.samples*2)
        self.assertEqual(self.state(OTHER)['state'],'QUEUED')
    def test_restart_reuses_exact_output(self):
        self.execute();path=self.job/'delivery'/'narration.mp3';before=(sha256(path),path.stat().st_mtime_ns)
        self.db.close();self.db=sqlite3.connect(self.dbpath);self.db.row_factory=sqlite3.Row
        self.assertTrue(self.execute()['reused']);self.assertEqual(before,(sha256(path),path.stat().st_mtime_ns))
    def test_bad_input_before_queue_claim(self):
        self.manifest['pages'][12]['audio_sha256']='0'*64
        with self.assertRaises(ValueError):self.execute()
        self.assertEqual(self.state()['state'],'QUEUED');self.assertFalse(self.job.exists())
    def test_missing_cover_before_claim(self):
        self.manifest['pages'].pop(0)
        with self.assertRaises(ValueError):self.execute()
        self.assertEqual(self.state()['state'],'QUEUED')
    def test_wrong_package_not_claimed(self):
        self.assertEqual(self.execute(order_id=OTHER)['state'],'NOT_CLAIMED');self.assertEqual(self.state(OTHER)['state'],'QUEUED')
    def test_new_catalog_and_legacy_version_are_bound(self):
        self.query("UPDATE cloud_test_orders SET catalog_version=?,price_mnt=? WHERE id=?",["2026-12-17-hero-preview-v1",19900,ORDER])
        self.assertEqual(self.execute()["state"],"ASSEMBLED_TEST")
        receipt=json.loads((self.job/"cloud-receipt.json").read_text())
        self.assertEqual((receipt["catalog_version"],receipt["price_mnt"]),("2026-12-17-hero-preview-v1",19900))
        self.assertTrue(self.execute()["reused"])
    def test_unknown_catalog_not_claimed(self):
        self.query("UPDATE cloud_test_orders SET catalog_version=? WHERE id=?",["unknown",ORDER])
        self.assertEqual(self.execute()["state"],"NOT_CLAIMED")
        self.assertEqual(self.state()["state"],"QUEUED")
    def test_price_mismatch_not_claimed(self):
        self.query('UPDATE cloud_test_orders SET price_mnt=1 WHERE id=?',[ORDER])
        self.assertEqual(self.execute()['state'],'NOT_CLAIMED');self.assertEqual(self.state()['state'],'QUEUED')
    def test_unauthorized_order_not_claimed(self):
        self.add('f'*32,'audio',25900,'AWAITING_SANDBOX_AUTH')
        self.assertEqual(self.execute(order_id='f'*32)['state'],'NOT_CLAIMED')
        self.assertEqual(self.state('f'*32)['state'],'AWAITING_SANDBOX_AUTH')
    def test_lost_completion_reconciled_without_regeneration(self):
        def lost(sql,args):
            rows=self.query(sql,args)
            if "SET state='ASSEMBLED_TEST'" in sql:raise QueueUncertain('lost')
            return rows
        with self.assertRaises(QueueUncertain):self.execute(query=lost)
        self.assertEqual(self.state()['state'],'ASSEMBLED_TEST');self.assertTrue(self.execute()['reused'])
    def test_lost_claim_no_render(self):
        def lost(sql,args):
            rows=self.query(sql,args)
            if "SET state='RUNNING'" in sql:raise QueueUncertain('lost')
            return rows
        with self.assertRaises(QueueUncertain):self.execute(query=lost)
        self.assertEqual(self.state()['state'],'RUNNING');self.assertFalse((self.job/'delivery').exists())
        self.assertEqual(self.execute()['state'],'NOT_CLAIMED')
    def test_corrupt_book_or_audio_denied_on_replay(self):
        self.execute();p=self.job/'delivery'/'book.epub';p.write_bytes(b'bad')
        with self.assertRaises(ValueError):self.execute()
        p.write_bytes(self.book.read_bytes());(self.job/'delivery'/'narration.mp3').write_bytes(b'bad')
        with self.assertRaises(ValueError):self.execute()
    def test_existing_delivery_is_not_overwritten(self):
        self.job.mkdir(mode=0o700);(self.job/'delivery').mkdir();p=self.job/'delivery'/'keep';p.write_text('keep')
        with self.assertRaises(QueueUncertain):self.execute()
        self.assertEqual(p.read_text(),'keep');self.assertEqual(self.state()['state'],'QUEUED')
    def test_source_change_after_claim_interrupts(self):
        def change(sql,args):
            rows=self.query(sql,args)
            if "SET state='RUNNING'" in sql:(self.source/'page-12.wav').write_bytes(b'bad')
            return rows
        with self.assertRaises(ValueError):self.execute(query=change)
        self.assertEqual(self.state()['state'],'INTERRUPTED');self.assertFalse((self.job/'delivery').exists())
    def test_manifest_replacement_refused(self):
        self.execute();m=copy.deepcopy(self.manifest);m['mode']='OPERATOR_PREVIEW_ONLY'
        with self.assertRaises(ValueError):self.execute(manifest=m)
    def test_expired_lease_does_not_complete(self):
        def late(sql,args):
            rows=self.query(sql,args)
            if "SET state='RUNNING'" in sql:self.clock+=120001
            return rows
        with self.assertRaises(QueueUncertain):self.execute(query=late)
        self.assertNotEqual(self.state()['state'],'ASSEMBLED_TEST');self.assertFalse((self.job/'delivery').exists())

if __name__=='__main__':unittest.main()
