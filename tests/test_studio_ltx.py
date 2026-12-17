import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from studio_animation import run
from studio_media import sha256, probe, stream
from cloud_animation_worker import execute_order, renderer_command
from pricing_catalog import CATALOG_VERSION
from studio_ltx import (MODEL_ID, REVISION, DIFFUSERS_VERSION, native_frames,
                        render_clip, validate_snapshot)


class LTXTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.image = self.root / 'ref.png'
        Image.new('RGB', (128, 128), 'blue').save(self.image)

    def test_frame_schedule_all_supported_counts(self):
        for n in range(1, 242):
            native = native_frames(n)
            self.assertTrue(n <= native <= 241)
            self.assertEqual((native - 1) % 8, 0)
            self.assertGreaterEqual(native, 9)
        for n in (0, 242, True, 3.5):
            with self.assertRaises(ValueError): native_frames(n)

    def test_frame_trim_and_no_short_output(self):
        seen = []
        def generate(image, motion, frames, seed):
            seen.append((image, motion, frames, seed))
            return list(range(frames))
        def export(frames, output):
            self.assertEqual(frames, list(range(13)))
            output.write_bytes(b'fixture')
        out = self.root / 'clip.mp4'
        render_clip(generate, export, self.image, 'motion', 13, 42, out)
        self.assertEqual(seen, [(self.image, 'motion', 17, 42)])
        self.assertTrue(out.is_file())
        with self.assertRaises(ValueError):
            render_clip(generate, export, self.image, 'motion', 13, 42, out)
        with self.assertRaises(ValueError):
            render_clip(lambda *a: list(range(12)), export, self.image, 'motion', 13, 42, self.root / 'bad.mp4')

    def test_snapshot_receipt_and_offline_gate(self):
        snapshot = self.root / 'model'; snapshot.mkdir()
        index = snapshot / 'model_index.json'
        index.write_text('{"_class_name":"LTXConditionPipeline"}')
        receipt = self.root / 'receipt.json'
        m = dict(schema=1, model_id=MODEL_ID, revision=REVISION,
                 diffusers_version=DIFFUSERS_VERSION,
                 model_index_sha256=sha256(index), rights_reviewed=True,
                 private_compute_confirmed=True)
        receipt.write_text(json.dumps(m))
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError): validate_snapshot(snapshot, receipt)
        with patch.dict(os.environ, {'STORY_ANIMATION_FREE_COMPUTE_CONFIRMED':'1'}):
            self.assertIn(REVISION, validate_snapshot(snapshot, receipt)[1])
            index.write_text('{}')
            with self.assertRaises(ValueError): validate_snapshot(snapshot, receipt)
            index.write_text('{"_class_name":"LTXConditionPipeline"}')
            m['rights_reviewed'] = False; receipt.write_text(json.dumps(m))
            with self.assertRaises(ValueError): validate_snapshot(snapshot, receipt)

    def test_worker_selects_one_renderer(self):
        from argparse import Namespace
        a = Namespace(wan_repo=None, wan_revision=None, python=None, weights=None,
                      weights_receipt=None, ltx_snapshot=self.root/'model', ltx_receipt=self.root/'receipt')
        cmd = renderer_command(a, self.image, self.root, self.image, self.root)
        self.assertTrue(cmd[1].endswith('/studio_ltx.py'))
        self.assertIn('--snapshot', cmd)
        a.wan_repo = self.root
        with self.assertRaises(ValueError): renderer_command(a, self.image, self.root, self.image, self.root)
        a.ltx_snapshot = a.ltx_receipt = None
        a.wan_revision = 'a'*40; a.python = a.weights = a.weights_receipt = self.root
        cmd = renderer_command(a, self.image, self.root, self.image, self.root)
        self.assertTrue(cmd[1].endswith('/studio_animation.py'))
        self.assertIn('--wan-repo', cmd)

    def test_real_13_scene_queue_assembly_with_fixture_model(self):
        src = self.root/'source'; src.mkdir()
        book = self.root/'book.epub'
        with zipfile.ZipFile(book,'w') as z:
            z.writestr('mimetype','application/epub+zip')
            z.writestr('EPUB/package.opf','<package xmlns="http://www.idpf.org/2007/opf"><spine>'+''.join(f'<itemref idref="p{i}"/>' for i in range(13))+'</spine></package>')
        pages=[]
        for i in range(13):
            p=src/f'page-{i:02}.png'; w=src/f'page-{i:02}.wav'
            Image.new('RGB',(128,128),(i*15,50,100)).save(p)
            with wave.open(str(w),'wb') as a:
                a.setparams((1,2,24000,0,'NONE','not compressed'));a.writeframes(b'\0\0'*(6000+i*137))
            pages.append(dict(page=i,image_sha256=sha256(p),audio_sha256=sha256(w),motion='Gentle motion.'))
        manifest=dict(schema=1,mode='SYNTHETIC_TEST',book_sha256=sha256(book),pages=pages)
        db=sqlite3.connect(':memory:'); self.addCleanup(db.close); db.row_factory=sqlite3.Row
        db.executescript(Path('cloud/order_queue.sql').read_text())
        db.execute("INSERT INTO cloud_test_orders(id,owner_id,request_key,package_id,catalog_version,price_mnt,state,created,updated,authorized_by) VALUES(?,?,?,'animation',?,39900,'QUEUED',1,1,?)",('a'*32,'b'*32,'c'*32,CATALOG_VERSION,'d'*32));db.commit()
        def query(sql,args):
            rows=db.execute(sql,args).fetchall();db.commit();return [dict(r) for r in rows]
        generated=[]
        def generate(image,motion,n,seed):
            generated.append(n)
            self.assertEqual((n-1)%8,0)
            with Image.open(image) as img:
                return [img.copy() for _ in range(n)]
        def export(frames,out):
            subprocess.run(['ffmpeg','-nostdin','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','128x128','-r','24','-i','pipe:0','-c:v','libx264','-threads','1','-pix_fmt','yuv420p','-n',str(out)],input=b''.join(x.tobytes() for x in frames),check=True,timeout=30)
        def render(book,source,m,job):
            return run(book,source,m,job,lambda *a:render_clip(generate,export,*a),'ltx-fixture-not-inference')
        job=self.root/'job'
        args=dict(query=query,order_id='a'*32,worker_id='e'*32,book=book,source=src,manifest=manifest,job=job,render=render,lease_ms=120000)
        result=execute_order(**args)
        self.assertEqual(result['state'],'ASSEMBLED_TEST');self.assertFalse(result['release_allowed']);self.assertEqual(len(generated),13)
        receipt=json.loads((job/'cloud-receipt.json').read_text())['result']
        self.assertLessEqual(receipt['av_delta_ms'],42)
        mp4=job/'delivery/animation.mp4'
        self.assertEqual(sha256(mp4),receipt['artifacts']['animation.mp4'])
        self.assertEqual(int(stream(probe(mp4,True),'video')['nb_read_frames']),receipt['video_frames'])
        self.assertTrue(execute_order(**args)['reused']);self.assertEqual(len(generated),13)
        print(json.dumps({'scope':'SQLite + FFmpeg, fixture model only','scenes':13,'frames':receipt['video_frames'],'av_delta_ms':receipt['av_delta_ms'],'audio_duration_s':receipt['audio_duration_s'],'pipeline_elapsed_ms':receipt['pipeline_elapsed_ms'],'mp4_sha256':sha256(mp4)}))


if __name__ == '__main__': unittest.main()
