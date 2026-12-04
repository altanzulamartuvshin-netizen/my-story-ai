import json, os, subprocess, sys, tempfile, time, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
import codespace_security as cs

ORIGIN='https://synthetic-test-8770.app.github.dev'
HOST=ORIGIN.removeprefix('https://')
ENV={'CODESPACES':'true','CODESPACE_NAME':'synthetic-test','GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN':'app.github.dev','STORY_CODESPACE_PILOT':'1'}

class Guards(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,ENV,clear=True);self.env.start()
    def tearDown(self):self.env.stop()
    def test_exact_origin(self):
        self.assertEqual(cs.origin(8770),ORIGIN)
        for host in (HOST,'127.0.0.1:8770','localhost:8770'):
            cs.guard(host,ORIGIN,'POST','127.0.0.1','1',8770)
    def test_no_other_hosts_or_origin(self):
        for host in ('other-8770.app.github.dev','bad.invalid',HOST+'.bad.invalid'):
            with self.assertRaises(PermissionError):cs.guard(host,ORIGIN,'POST','127.0.0.1','1',8770)
        for origin in ('https://evil.invalid','http://'+HOST,None,'null'):
            with self.assertRaises(PermissionError):cs.guard(HOST,origin,'POST','127.0.0.1','1',8770)
    def test_proxy_only_and_header(self):
        with self.assertRaises(PermissionError):cs.guard(HOST,ORIGIN,'GET','192.0.2.1',None,8770)
        with self.assertRaises(PermissionError):cs.guard(HOST,ORIGIN,'POST','127.0.0.1',None,8770)
    def test_bad_environment(self):
        for k,v in [('CODESPACES','false'),('CODESPACE_NAME','bad/host'),('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN','evil.invalid')]:
            with patch.dict(os.environ,{k:v}),self.assertRaises(PermissionError):cs.origin(8770)
        with self.assertRaises(PermissionError):cs.origin(8771)
    def test_startup_safety(self):
        cs.startup('127.0.0.1',8770)
        with self.assertRaises(SystemExit):cs.startup('0.0.0.0',8770)
        for k in ('STORY_PREVIEW','STORY_ENABLE_AI','STORY_FREE_PLANS_CONFIRMED','STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED','STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED','STORY_CLOUD_PRIVACY_REVIEWED','STORY_BANK_INSTRUCTIONS','STORY_PREVIEW_ADMIN_PASSWORD'):
            with patch.dict(os.environ,{k:'1'}),self.assertRaises(SystemExit):cs.startup('127.0.0.1',8770)
    def test_private_flux_requires_verified_budget(self):
        flags={'STORY_CODESPACE_FLUX_PILOT':'1','STORY_IMAGE_LIMIT':'20',
               'STORY_ENABLE_AI':'1','STORY_FREE_PLANS_CONFIRMED':'1'}
        report={'status':'READ_VERIFIED','pilot_remaining_if_all_today_usage_counted':4500}
        with patch.dict(os.environ,flags),patch('cloudflare_preflight.preflight',return_value=report):
            cs.startup('127.0.0.1',8770)
            report['pilot_remaining_if_all_today_usage_counted']=2500
            with self.assertRaises(SystemExit):cs.startup('127.0.0.1',8770)
            with patch.dict(os.environ,{'STORY_CLOUD_PRIVACY_REVIEWED':'1'}),self.assertRaises(SystemExit):
                cs.startup('127.0.0.1',8770)

class ActualHTTP(unittest.TestCase):
    def test_forwarded_http_contract(self):
        import socket
        root=Path(__file__).resolve().parents[1]
        # The adapter intentionally requires 8770. Never displace another process.
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind(('127.0.0.1',8770))
        with tempfile.TemporaryDirectory() as tmp:
            env={k:v for k,v in os.environ.items() if not k.startswith(('STORY_','CLOUDFLARE_')) and k not in ('GEMINI_API_KEY','OPENAI_API_KEY','GROQ_API_KEY')}
            env.update(ENV,STORY_DATA_DIR=tmp,STORY_PAYMENT_SANDBOX='1',PYTHONDONTWRITEBYTECODE='1')
            proc=subprocess.Popen([sys.executable,'studio.py','--bind','127.0.0.1','--port','8770'],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            def req(path,body=None,host=HOST,origin=ORIGIN,header='1',cookie=None):
                headers={'Host':host,'Content-Type':'application/json'}
                if origin is not None:headers['Origin']=origin
                if header is not None:headers['X-Story-Local']=header
                if cookie:headers['Cookie']=cookie
                r=urllib.request.Request('http://127.0.0.1:8770'+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
                try:
                    with urllib.request.urlopen(r,timeout=3) as x:return x.status,x.headers,x.read()
                except urllib.error.HTTPError as x:return x.code,x.headers,x.read()
            try:
                for _ in range(80):
                    if proc.poll() is not None:self.fail('Server exited: '+str(proc.communicate()[0][:400]))
                    try:status,h,b=req('/api/health');break
                    except OSError:time.sleep(.1)
                else:self.fail('Server not ready')
                self.assertEqual(status,200);health=json.loads(b)
                self.assertTrue(health['description_only']);self.assertFalse(health['live_ready']);self.assertFalse(health['real_local_ready']);self.assertIsNone(health['demo_admin']);self.assertTrue(health['payment_sandbox']);self.assertFalse(health['bank_configured'])
                self.assertEqual(req('/')[0],200);self.assertEqual(h['X-Frame-Options'],'DENY')
                data={'username':'synthetic_test','password':'fake-test-password-42'}
                for args in ({'origin':'https://evil.invalid'},{'host':'wrong.app.github.dev'},{'origin':None},{'header':None}):self.assertEqual(req('/api/signup',data,**args)[0],403)
                self.assertEqual(req('/api/signup',data)[0],201)
                status,h,b=req('/api/login',data,host='localhost:8770');self.assertEqual(status,200)
                c=h['Set-Cookie'];self.assertIn('; Secure',c);self.assertIn('HttpOnly',c);self.assertIn('SameSite=Strict',c);cookie=c.split(';')[0]
                self.assertEqual(req('/api/me',cookie=cookie)[0],200)
                real={'nickname':'Synthetic test','age':3,'fictional':False,'consent':True,'questionnaire':{'guardian':True,'local_processing_consent':True,'age_months':36,'profile_mode':'photo'}}
                self.assertEqual(req('/api/children',real,cookie=cookie)[0],400)
                real['fictional']=True;self.assertEqual(req('/api/children',real,cookie=cookie)[0],400)
                real['questionnaire']['profile_mode']='description'
                self.assertEqual(req('/api/children',real,cookie=cookie)[0],201)
                self.assertEqual(req('/api/logout',{},cookie=cookie)[0],200)
                self.assertEqual(req('/api/me',cookie=cookie)[0],403)
            finally:
                proc.terminate()
                try:proc.communicate(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.communicate()
if __name__=='__main__':unittest.main()
