"""Artificial fixture tests. No GPU execution or real identity claim."""
import json
import os
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image,ImageDraw
import requests
import colab_cast_pilot as cp
import colab_cast_import as ci
import colab_free_pilot as base
import config
import studio

PID='cd'*16


def create_job(root):
    root.mkdir(parents=True);base.write_json(root/'job.json',cp.job(PID))


def fixture(root):
    create_job(root)
    for i,name in enumerate(cp.IMAGES):
        im=Image.new('RGB',cp.SIZE,(219,212,190))
        d=ImageDraw.Draw(im);d.ellipse((20+i*10,40,300,360),fill=(40+i*35,80,190))
        d.rectangle((400,150,650,350),fill=(255,190-i*20,30));im.save(root/name)
    def receipt(models,names,inputs):
        return dict(schema=2, job_sha256=base.file_sha(root/'job.json'),mode='UNVERIFIED_GPU_RESEARCH',
          models={m:'a'*40 for m in models},diffusers=base.DIFFUSERS_VERSION,torch='CPU fixture',dtype='float16',gpu='Fixture only',
          gpu_total_mib=14912,peak_allocated_mib=4000,elapsed_ms=123,artifacts=cp.artifact_hashes(root,names),inputs=inputs)
    base.write_json(root/'image-receipt.json',receipt(cp.IMAGE_MODELS,cp.IMAGES,{}))
    subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',f'testsrc2=size={cp.VIDEO_SIZE[0]}x{cp.VIDEO_SIZE[1]}:rate={cp.FPS}',
       '-frames:v',str(cp.FRAMES),'-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(root/'motion.mp4')],check=True)
    base.write_json(root/'video-receipt.json',receipt(cp.VIDEO_MODELS,('motion.mp4',),cp.artifact_hashes(root,(*cp.SCENES,'image-receipt.json'))))


def review(report,*,fail=None):
    keys=cp.CRITERIA if report['stage']=='image-preview' else cp.MOTION_CRITERIA
    return {'stage':report['stage'],'report_sha256':base.sha(base.canonical(report)),
            'criteria':{k:{'pass':k!=fail,'observation':'Synthetic test fixture only'} for k in keys}}


class CastPilotTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.base=Path(t.name)
        self.source=self.base/'source';fixture(self.source);self.root=self.base/'target';create_job(self.root)
        self.images=self.base/'images.zip';self.full=self.base/'full.zip'
        cp.bundle(self.source,self.images,True);cp.bundle(self.source,self.full,False)

    def test_fixed_contract_and_spatial_masks(self):
        d=cp.job(PID);self.assertEqual(d['cast'],['rabbit','fox']);self.assertFalse(d['customer_data_allowed']);self.assertFalse(d['release_allowed'])
        for p in (None,'../other'):
            with self.assertRaises(ValueError):cp.job(p)
        a,b=cp.masks(*cp.SIZE);self.assertEqual(a.getpixel((0,0)),255);self.assertEqual(a.getpixel((767,447)),0)
        self.assertEqual(b.getpixel((767,447)),255);self.assertEqual(b.getpixel((0,0)),0)
        d['cast']=['customer'];(self.root/'job.json').write_bytes(base.canonical(d))
        with self.assertRaises(ValueError):cp.read_job(self.root)

    def test_prompt_budget_checks_every_tokenizer_and_disallows_truncation(self):
        class Tokenizer:
            model_max_length=77
            def __init__(self,n):self.n=n
            def __call__(self,text,**kw):
                assert kw['truncation'] is False and kw['add_special_tokens'] is True
                return {'input_ids':list(range(self.n if text=='scene' else 2))}
        cp.assert_prompt_budget((Tokenizer(77),Tokenizer(77)),[('action','scene')])
        with self.assertRaisesRegex(ValueError,'tokenizer 2, action: 81 > 77'):
            cp.assert_prompt_budget((Tokenizer(77),Tokenizer(81)),[('action','scene')])
        with self.assertRaisesRegex(ValueError,'Missing text tokenizer'):
            cp.assert_prompt_budget((None,),[('action','scene')])

    def test_stage_review_strict_and_success(self):
        with self.assertRaises(ValueError):ci.import_bundle(self.root,self.full)
        image=ci.import_bundle(self.root,self.images);self.assertEqual(ci.report_view(self.root,'image-preview')['review']['state'],'REVIEW_REQUIRED')
        with self.assertRaises(ValueError):ci.import_bundle(self.root,self.full)
        bad=review(image);bad['criteria'].pop('action_after')
        with self.assertRaises(ValueError):ci.record_review(self.root,bad)
        bad=review(image);bad['report_sha256']='0'*64
        with self.assertRaises(ValueError):ci.record_review(self.root,bad)
        self.assertEqual(ci.record_review(self.root,review(image))['state'],'PASS_RESEARCH_ONLY')
        with self.assertRaises(FileExistsError):ci.record_review(self.root,review(image))
        movie=ci.import_bundle(self.root,self.full);self.assertEqual(movie['media']['distinct_frame_hashes'],cp.FRAMES)
        self.assertEqual(ci.record_review(self.root,review(movie))['state'],'PASS_RESEARCH_ONLY')
        for r in (image,movie,ci.report_view(self.root,'video-preview')):
            self.assertFalse(r['release_allowed']);self.assertFalse(r['identity_verified']);self.assertFalse(r['customer_data_allowed']);self.assertFalse(r['model_provenance_verified'])
        self.assertEqual(ci.asset(self.root,'video-preview','motion.mp4'),(self.source/'motion.mp4').read_bytes())
        with self.assertRaises(FileExistsError):ci.import_bundle(self.root,self.images)

    def test_failed_action_blocks_video_even_with_valid_receipt(self):
        image=ci.import_bundle(self.root,self.images)
        self.assertEqual(ci.record_review(self.root,review(image,fail='action_after'))['state'],'FAILED_QUALITY')
        with self.assertRaises(ValueError):ci.import_bundle(self.root,self.full)
        self.assertFalse((self.root/'video-preview').exists())
        self.assertIn(b'FAILED_QUALITY',ci.comparison_html(self.root,'image-preview'))

    def test_archive_hash_tamper_and_invalid_members(self):
        for mode in ('changed','extra','duplicate','compressed'):
            zpath=self.base/(mode+'.zip')
            with zipfile.ZipFile(zpath,'w',compression=zipfile.ZIP_DEFLATED if mode=='compressed' else zipfile.ZIP_STORED) as z:
                for n in cp.IMAGE_NAMES:z.writestr(n,b'fake' if mode=='changed' and n=='fox.png' else (self.source/n).read_bytes())
                if mode=='extra':z.writestr('../private.txt',b'bad')
                if mode=='duplicate':z.writestr('rabbit.png',b'fake')
            with self.assertRaises(ValueError):ci.import_bundle(self.root,zpath)
            self.assertFalse((self.root/'image-preview').exists())
        image=ci.import_bundle(self.root,self.images);ci.record_review(self.root,review(image))
        (self.root/'image-preview'/'after.png').write_bytes(b'tamper')
        with self.assertRaises(ValueError):ci.asset(self.root,'image-preview','after.png')
        with self.assertRaises(ValueError):ci.import_bundle(self.root,self.full)

    def test_motion_binding_rejects_unreviewed_hash_and_changed_images(self):
        h=base.file_sha(self.source/'image-receipt.json');self.assertEqual(cp.check_image_binding(self.source,h),h)
        with self.assertRaises(ValueError):cp.check_image_binding(self.source,'0'*64)
        (self.source/'after.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):cp.check_image_binding(self.source,h)

    def test_local_operator_http(self):
        data=self.base/'db';root=data/'colab-cast-pilots'/PID;create_job(root);r=ci.import_bundle(root,self.images)
        env={'STORY_COLAB_PILOT_PREVIEW':'1','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1','STORY_CODESPACE_PILOT':'0','CODESPACES':'false'}
        with patch.object(config,'DATA',data),patch.dict(os.environ,env):
            studio.init();studio.create_user('operator','operator-test-password','admin');studio.create_user('customer','customer-test-password','customer')
            server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
            with patch.object(studio,'PORT',server.server_address[1]):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f'http://127.0.0.1:{studio.PORT}';p=url+'/api/admin/colab-cast-pilot/'+PID+'/image-preview'
                try:
                    a=requests.Session();b=requests.Session();h={'X-Story-Local':'1'}
                    for sess,name in ((a,'operator'),(b,'customer')):self.assertEqual(sess.post(url+'/api/login',json={'username':name,'password':name+'-test-password'},headers=h).status_code,200)
                    self.assertEqual(b.get(p).status_code,403);resp=a.get(p);self.assertEqual(resp.status_code,200);self.assertIn('cast-pilot-review',resp.text);self.assertIn("frame-ancestors 'none'",resp.headers['Content-Security-Policy'])
                    self.assertEqual(a.get(p+'/rabbit.png').headers['Content-Type'],'image/png')
                    self.assertEqual(a.get(p,headers={'X-Forwarded-For':'127.0.0.1'}).status_code,403)
                    self.assertEqual(a.post(p+'/review',json=review(r)).status_code,403)
                    self.assertEqual(b.post(p+'/review',json=review(r),headers=h).status_code,403)
                    self.assertEqual(a.post(p+'/review',json=review(r,fail='action_after'),headers=h).status_code,200)
                    self.assertEqual(a.get(p+'/report.json').json()['review']['state'],'FAILED_QUALITY')
                    with patch.dict(os.environ,{'STORY_COLAB_PILOT_PREVIEW':'0'}):self.assertEqual(a.get(p).status_code,403)
                    with patch.dict(os.environ,{'STORY_PREVIEW':'1'}):self.assertEqual(a.get(p).status_code,403)
                finally:server.shutdown();server.server_close();thread.join(timeout=5)

if __name__=='__main__':unittest.main()
