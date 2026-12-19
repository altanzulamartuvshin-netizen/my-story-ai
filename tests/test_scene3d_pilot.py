"""Contract/encoding/integration fixtures. Only separate actual Blender run proves rendered quality."""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
import requests
import scene3d_contract as c
import scene3d_pilot as sp
import config
import studio

PID='de'*16
def job(root):
    root.mkdir(parents=True);sp.write(root/'job.json',c.job(PID))
def fixture(work):
    work.mkdir(parents=True)
    for f in range(c.FRAMES):
        p=c.pose(f);im=Image.new('RGB',c.SIZE,(186,220,180));d=ImageDraw.Draw(im)
        d.ellipse((125,110,260,365),fill=(245,245,240));d.ellipse((510,110,645,365),fill=(220,111,45))
        x=384+int(p['ball'][0]*145);d.ellipse((x-24,210,x+24,258),fill=(255,207,22))
        d.rectangle((0,0,f+1,12),fill=(10,30,80))
        im.save(work/f'frame-{f:03d}.png')
    sp.write(work/'trace.json',{'schema':3,'device':'CPU','engine':'4.3.2','frames':[{'pose':p,'visible_geometry':dict.fromkeys(c.ENTITIES,True)} for p in c.timeline()]})
def review(r,fail=None):return {'stage':'preview','report_sha256':c.sha(c.canonical(r)),
    'criteria':{k:{'pass':k!=fail,'observation':'Synthetic fixture only'} for k in sp.CRITERIA}}

class Scene3DTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.tmp=Path(t.name)
    def test_poses_and_contract(self):
        poses=c.timeline();self.assertEqual(len(poses),36)
        for p in poses:self.assertTrue(c.check_pose(p))
        self.assertEqual([poses[i]['owner'] for i in c.KEYFRAMES],['rabbit','both','fox'])
        self.assertEqual(len({tuple(p['ball']) for p in poses}),27)
        d=c.job(PID);self.assertFalse(d['customer_data_allowed']);self.assertFalse(d['release_allowed'])
        for id in (None,'../escape','child'):
            with self.assertRaises(ValueError):c.job(id)
        p=c.pose(17);p['fox_hand']=[10,10,10]
        with self.assertRaises(ValueError):c.check_pose(p)
    def test_missing_actor_geometry_and_wrong_job(self):
        work=self.tmp/'work';fixture(work);trace=json.loads((work/'trace.json').read_text())
        trace['frames'][20]['visible_geometry']['rabbit']=False
        with self.assertRaisesRegex(ValueError,'Missing entity'):sp.validate_trace(trace)
        trace['frames'][20]['visible_geometry']['rabbit']=1
        with self.assertRaisesRegex(ValueError,'Missing entity'):sp.validate_trace(trace)
        root=self.tmp/'job';job(root);d=c.job(PID);d['customer_data_allowed']=True;(root/'job.json').write_bytes(c.canonical(d))
        with self.assertRaises(ValueError):sp.check_job(root)
    def test_incomplete_frames_never_publish(self):
        work=self.tmp/'work';fixture(work);root=self.tmp/'job';job(root)
        (work/'frame-022.png').unlink()
        with self.assertRaisesRegex(ValueError,'Missing or extra'):sp.assemble(root,work,100)
        self.assertFalse((root/'preview').exists())
    def test_real_encoding_and_immutable_review(self):
        work=self.tmp/'work';fixture(work);root=self.tmp/'job';job(root)
        r=sp.assemble(root,work,120);self.assertFalse(r['release_allowed']);self.assertFalse(r['ai_generated'])
        self.assertEqual(r['media']['video_frames'],c.FRAMES);self.assertGreaterEqual(r['media']['distinct_frame_hashes'],18)
        self.assertEqual(len(r['media']['keyframe_rgb_mae']),3)
        self.assertEqual(sp.report_view(root)['review']['state'],'REVIEW_REQUIRED')
        bad=review(r);bad['criteria'].pop('cast_continuity')
        with self.assertRaises(ValueError):sp.record_review(root,bad)
        bad=review(r);bad['report_sha256']='0'*64
        with self.assertRaises(ValueError):sp.record_review(root,bad)
        self.assertEqual(sp.record_review(root,review(r,fail='transfer'))['state'],'FAILED_QUALITY')
        with self.assertRaises(FileExistsError):sp.record_review(root,review(r))
        with self.assertRaises(ValueError):sp.assemble(root,work,120)
        (root/'preview'/'start.png').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError,'Asset changed'):sp.asset(root,'start.png')
    def test_clip_binding_and_http(self):
        work=self.tmp/'work';fixture(work);data=self.tmp/'data';root=data/'scene3d-pilots'/PID;job(root)
        report=sp.assemble(root,work,120)
        self.assertEqual(sp.list_jobs(data/'scene3d-pilots'),[{'job_id':PID,'state':'REVIEW_REQUIRED','frames':c.FRAMES}])
        key=root/'preview'/'handoff.png';old=key.read_bytes();Image.new('RGB',c.SIZE,'magenta').save(key)
        with self.assertRaisesRegex(ValueError,'Video keyframe'):sp.verify_keyframe_binding(root/'preview'/'motion.mp4',root/'preview')
        key.write_bytes(old)
        env={'STORY_SCENE3D_PILOT_PREVIEW':'1','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1','STORY_CODESPACE_PILOT':'0','CODESPACES':'false'}
        with patch.object(config,'DATA',data),patch.dict(os.environ,env):
            studio.init();studio.create_user('operator','operator-test-password','admin');studio.create_user('customer','customer-test-password','customer')
            server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
            with patch.object(studio,'PORT',server.server_address[1]):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f'http://127.0.0.1:{studio.PORT}';p=url+'/api/admin/scene3d-pilot/'+PID+'/preview'
                try:
                    a=requests.Session();b=requests.Session();h={'X-Story-Local':'1'}
                    for sess,name in ((a,'operator'),(b,'customer')):
                        self.assertEqual(sess.post(url+'/api/login',json={'username':name,'password':name+'-test-password'},headers=h).status_code,200)
                    self.assertEqual(b.get(p).status_code,403);self.assertEqual(b.get(url+'/api/admin/scene3d-pilot').status_code,403)
                    index=a.get(url+'/api/admin/scene3d-pilot').json();self.assertEqual(index['jobs'][0]['job_id'],PID);self.assertFalse(index['release_allowed'])
                    self.assertTrue(a.get(url+'/api/health').json()['scene3d_preview_enabled']);resp=a.get(p)
                    self.assertEqual(resp.status_code,200);self.assertIn('3D дүрийн үйлдлийн туршилт',resp.text)
                    self.assertIn("frame-ancestors 'none'",resp.headers['Content-Security-Policy'])
                    self.assertEqual(a.get(p+'/motion.mp4').headers['Content-Type'],'video/mp4')
                    self.assertEqual(a.get(p,headers={'X-Forwarded-For':'127.0.0.1'}).status_code,403)
                    self.assertEqual(a.post(p+'/review',json=review(report)).status_code,403)
                    self.assertEqual(b.post(p+'/review',json=review(report),headers=h).status_code,403)
                    self.assertEqual(a.post(p+'/review',json=review(report),headers=h).status_code,200)
                    self.assertEqual(a.get(p+'/report.json').json()['review']['state'],'PASS_RESEARCH_ONLY')
                    self.assertFalse(a.get(p+'/report.json').json()['release_allowed'])
                    with patch.dict(os.environ,{'STORY_SCENE3D_PILOT_PREVIEW':'0'}):self.assertEqual(a.get(p).status_code,403)
                finally:server.shutdown();server.server_close();thread.join(timeout=5)
if __name__=='__main__':unittest.main()
