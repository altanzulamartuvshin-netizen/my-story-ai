"""Synthetic import fixtures only. Real GPU success must be independently observed."""
import io
import json
import os
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import requests
from PIL import Image,ImageDraw
import colab_free_pilot as cp
import colab_pilot_import as ci
import config
import studio

PID='ab'*16


def create_job(root):
    root.mkdir(parents=True)
    cp.write_json(root/'job.json',cp.job(PID))


def fixture(root):
    """Structurally valid pretend receipts; importer must never attest provenance."""
    create_job(root)
    for name,xy in [('reference.png',(40,40,200,200)),('scene.png',(50,40,210,200))]:
        im=Image.new('RGB',(768,448),'skyblue')
        ImageDraw.Draw(im).ellipse(xy,fill='white'); im.save(root/name)
    subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=768x448:rate=7',
                    '-frames:v','25','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',
                    str(root/'motion.mp4')],check=True)
    for kind,model,names in [('image',cp.IMAGE_MODEL,('reference.png','scene.png')),
                             ('video',cp.VIDEO_MODEL,('scene.png','motion.mp4'))]:
        r=dict(schema=1,job_sha256=cp.file_sha(root/'job.json'),model=model,revision='a'*40,
               diffusers=cp.DIFFUSERS_VERSION,torch='2.4.0+cpu-fixture',dtype='float16',
               gpu='Tesla T4 fixture only',gpu_total_mib=15360,peak_allocated_mib=7000,
               elapsed_ms=42,artifacts={n:cp.file_sha(root/n) for n in names},mode='UNVERIFIED_GPU_PREVIEW')
        cp.write_json(root/(kind+'-receipt.json'),r)


class ColabPilotTest(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.base=Path(self.t.name);self.source=self.base/'source';fixture(self.source)
        self.root=self.base/'target';create_job(self.root)
        self.archive=self.base/'bundle.zip';cp.bundle(self.source,self.archive)

    def test_import_report_and_media(self):
        r=ci.import_bundle(self.root,self.archive)
        self.assertEqual(r['media']['video_frames'],25)
        self.assertGreater(r['media']['distinct_frame_hashes'],1)
        self.assertFalse(r['model_provenance_verified'])
        self.assertFalse(r['release_allowed'])
        self.assertFalse(r['customer_data_allowed'])
        self.assertEqual(ci.preview_report(self.root),r)
        self.assertEqual(ci.preview_asset(self.root,'scene.png'),(self.source/'scene.png').read_bytes())
        self.assertIn(b'<video',ci.comparison_html(self.root))
        with self.assertRaises(FileExistsError):ci.import_bundle(self.root,self.archive)

    def test_malformed_job_rejected(self):
        with self.assertRaises(ValueError):cp.job('../private')
        d=cp.job(PID);d['customer_data_allowed']=1
        (self.root/'job.json').write_bytes(cp.canonical(d))
        with self.assertRaises(ValueError):cp.read_job(self.root)
        with self.assertRaises(ValueError):ci.import_bundle(self.root,self.archive)

    def test_tamper_and_extra_files(self):
        for bad in ('scene.png','image-receipt.json','extra'):
            dest=self.base/(bad+'.zip')
            with zipfile.ZipFile(dest,'w') as z:
                for n in cp.NAMES:z.writestr(n,b'forged' if n==bad else (self.source/n).read_bytes())
                if bad=='extra':z.writestr('../private.txt',b'bad')
            with self.assertRaises((ValueError,json.JSONDecodeError)):
                ci.import_bundle(self.root,dest)
            self.assertFalse((self.root/'preview').exists())

    def test_changed_import_not_served(self):
        ci.import_bundle(self.root,self.archive)
        (self.root/'preview'/'scene.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):ci.preview_asset(self.root,'scene.png')

    def test_admin_local_http(self):
        data=self.base/'db'
        root=data/'colab-pilots'/PID
        create_job(root);ci.import_bundle(root,self.archive)
        with patch.multiple(config,DATA=data),patch.dict(os.environ,{
                'STORY_COLAB_PILOT_PREVIEW':'1','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1',
                'STORY_CODESPACE_PILOT':'0','CODESPACES':'false'}):
            studio.init()
            studio.create_user('operator','operator-test-password','admin')
            studio.create_user('customer','customer-test-password','customer')
            server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
            with patch.object(studio,'PORT',server.server_address[1]):
                th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
                url=f'http://127.0.0.1:{studio.PORT}'
                route=url+'/api/admin/colab-pilot/'+PID
                try:
                    with requests.Session() as s,requests.Session() as other:
                        for sess,user in ((s,'operator'),(other,'customer')):
                            r=sess.post(url+'/api/login',json={'username':user,'password':user+'-test-password'},
                                        headers={'X-Story-Local':'1'},timeout=10)
                            self.assertEqual(r.status_code,200,r.text)
                        self.assertEqual(other.get(route,timeout=10).status_code,403)
                        self.assertEqual(s.get(route,timeout=10).status_code,200)
                        self.assertEqual(s.get(route+'/motion.mp4',timeout=10).headers['Content-Type'],'video/mp4')
                        self.assertFalse(s.get(route+'/report.json',timeout=10).json()['release_allowed'])
                        self.assertEqual(s.get(route,headers={'X-Forwarded-For':'192.0.2.1'},timeout=10).status_code,403)
                        with patch.dict(os.environ,{'STORY_COLAB_PILOT_PREVIEW':'0'}):
                            self.assertEqual(s.get(route,timeout=10).status_code,403)
                finally:
                    server.shutdown();server.server_close();th.join(timeout=5)
