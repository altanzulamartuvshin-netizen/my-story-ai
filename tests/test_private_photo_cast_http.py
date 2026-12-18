"""Actual localhost HTTP routes. Artificial PNGs; offline model calls mocked."""
import io
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import requests
from PIL import Image, ImageDraw
import config
import private_photo_cast as pc
import studio


def image_bytes(n):
    im=Image.new('RGB',(512,512),(235,218,177));d=ImageDraw.Draw(im)
    d.ellipse((70,40,440,390),fill=(190,130,95),outline='black',width=9)
    for x in (155,320):d.ellipse((x,170,x+38,210),fill='black')
    d.rectangle((125,385,385,510),fill=(n*12+10,80,180))
    b=io.BytesIO();im.save(b,'PNG');return b.getvalue()


class LocalHTTP(unittest.TestCase):
    def test_workflow_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(config,DATA=Path(tmp)/'data',PRIVATE_PHOTO_STORAGE_CONFIRMED=True,LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED=True), patch.dict(os.environ,{'STORY_PRIVATE_CAST_LOCAL_CONFIRMED':'1','STORY_CODESPACE_PILOT':'0','CODESPACES':'false','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1'}):
            studio.init();studio.create_user('http_owner','test-password-owner');studio.create_user('http_other','test-password-other')
            server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
            with patch.object(studio,'PORT',server.server_address[1]):
                url=f'http://127.0.0.1:{studio.PORT}'
                th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
                calls=[]
                def mock_render(pid,images,prompt):
                    calls.append((len(images),prompt));return image_bytes(len(calls)+5)
                try:
                    with patch.object(pc,'render_ready',return_value=True),patch.object(pc,'local_render',side_effect=mock_render),requests.Session() as s,requests.Session() as other:
                        base=url+'/api/private-photo-cast'
                        header={'X-Story-Local':'1'}
                        def post(path,body,expected=200):
                            r=s.post(base+path,json=body,headers=header,timeout=10)
                            self.assertEqual(r.status_code,expected,r.text[:200]);return r.json()
                        for session,name in [(s,'owner'),(other,'other')]:
                            r=session.post(url+'/api/login',json={'username':'http_'+name,'password':'test-password-'+name},headers=header,timeout=10);self.assertEqual(r.status_code,200)
                        self.assertEqual(s.get(url+'/private-photo-cast',timeout=10).status_code,200)
                        self.assertEqual(s.get(url+'/private-photo-cast.js',timeout=10).status_code,200)
                        self.assertEqual(s.get(base+'/status',timeout=10).json()['max_people'],10)
                        p='/'+post('',{'label':'HTTP QA','local_consent':True},201)['id']
                        paths=[]
                        for role in ('girl','mother'):
                            paths.append(p+'/people/'+post(p+'/people',{'label':'QA '+role,'role':role,'authorized':True,'single_subject':True},201)['id'])
                        for n,path in enumerate(paths):
                            r=s.post(base+path+'/refs',data=image_bytes(n),headers=header|{'Content-Type':'image/png','X-Photo-Single-Subject':'1'},timeout=10)
                            self.assertEqual(r.status_code,201,r.text)
                            img_url=base+path+'/refs/'+r.json()['id']
                            r=s.get(img_url,timeout=10);self.assertEqual(r.status_code,200);self.assertEqual(r.headers['Cache-Control'],'no-store');self.assertEqual(r.headers['Content-Type'],'image/png')
                            self.assertEqual(other.get(img_url,timeout=10).status_code,403)
                            master=post(path+'/render',{'confirm_local_render':True})
                            post(path+'/approve',{'sha256':master['sha256'],'matches_photo':True,'only_this_subject':True,'safe':True})
                            if n==0:
                                post(p+'/scenes',{'character_ids':[paths[0].split('/')[-1]],'action':'Read a book','confirm_cast_complete':True,'confirm_local_render':True},400)
                                self.assertEqual(len(calls),1)
                        result=post(p+'/scenes',{'character_ids':[path.split('/')[-1] for path in paths],'action':'Read a book','confirm_cast_complete':True,'confirm_local_render':True},201)
                        scene=p+'/scenes/'+result['id']
                        self.assertEqual(s.get(base+scene+'/image?download=1',timeout=10).status_code,403)
                        post(scene+'/approve',{'sha256':result['sha256'],'all_selected_match':True,'no_extra_people_or_pets':True,'safe':True})
                        r=s.get(base+scene+'/image?download=1',timeout=10);self.assertEqual(r.status_code,200);self.assertIn('attachment',r.headers['Content-Disposition'])
                        self.assertEqual([x[0] for x in calls],[1,1,2])
                        self.assertEqual(other.get(base+p,timeout=10).status_code,403)
                        self.assertEqual(s.get(base+p,headers={'X-Forwarded-For':'192.0.2.1'},timeout=10).status_code,403)
                        post(p+'/delete',{})
                        self.assertEqual(s.get(base+p,timeout=10).status_code,403)
                finally:
                    server.shutdown();server.server_close();th.join(timeout=5)


if __name__=='__main__':unittest.main()
