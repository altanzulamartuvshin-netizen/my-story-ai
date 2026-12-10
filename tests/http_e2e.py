"""End-to-end through real local HTTP and worker, not direct functions or mocks."""
import os, sys, tempfile, subprocess, pathlib, time, json, socket, shutil, requests, zipfile, io
from pypdfium2 import PdfDocument
ROOT=pathlib.Path(__file__).resolve().parents[1]

def run():
    with tempfile.TemporaryDirectory() as tmp:
        env=os.environ.copy();env.update(STORY_DATA_DIR=tmp,STORY_ENABLE_AI='0')
        subprocess.run([sys.executable,'-c',"import studio;studio.init();studio.create_user('pilot_admin','synthetic-admin-pass','admin')"],cwd=ROOT,env=env,check=True)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'studio.py','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);checks=[]
        def get(s,path,status=200):
            r=s.get(base+path,timeout=10);assert r.status_code==status,(path,r.status_code,r.text[:300]);return r
        def post(s,path,b,status=200,headers=None):
            r=s.post(base+path,json=b,headers={'X-Story-Local':'1',**(headers or {})},timeout=10);assert r.status_code==status,(path,r.status_code,r.text[:300]);return r.json()
        try:
            for _ in range(100):
                try:
                    if requests.get(base+'/api/health',timeout=1).ok:break
                except requests.RequestException:time.sleep(.1)
            else:raise RuntimeError('Server startup failed')
            h=requests.get(base+'/api/health').json();assert h['live_ready']==False and h['topics']==11;checks.append('Health and live-disabled PASS')
            customer=requests.Session();admin=requests.Session();other=requests.Session();assert 'MY STORY' in get(customer,'/').text;checks.append('HTML entrypoint PASS')
            for s,u,pw in [(customer,'pilot_user','synthetic-user-pass'),(other,'other_user','synthetic-other-pass')]:post(s,'/api/signup',{'username':u,'password':pw},201);post(s,'/api/login',{'username':u,'password':pw})
            post(admin,'/api/login',{'username':'pilot_admin','password':'synthetic-admin-pass'});checks.append('Independent authenticated sessions PASS')
            get(requests.Session(),'/api/orders',403);assert requests.post(base+'/api/children',json={},timeout=10).status_code==403
            post(customer,'/api/children',{},403,{'Origin':'https://example.invalid'});checks.append('Unauthenticated / origin / request-header denial PASS')
            post(customer,'/api/children',{'nickname':'Наран','age':3,'fictional':True,'consent':False},400)
            c=post(customer,'/api/children',{'nickname':'Наран','age':3,'fictional':True,'consent':True},201);ideas=post(customer,f'/api/children/{c["id"]}/ideas',{'topic_id':'SEED-FEELINGS-01'});assert len(ideas)==3
            checks.append('Consent gate and three evidence-linked templates PASS')
            kb=get(customer,'/api/topics?age=3').json();assert len(kb['topics'])==11 and len(kb['sources'])==5;assert get(customer,'/api/topics?age=10').json()['topics']==[]
            post(customer,f'/api/children/{c["id"]}/live-ideas',{'topic_id':'RECON-HELP','interest':'art','external_consent':True,'confirm_api_calls':True},400);checks.append('Age routing + reconstructed topics + live fail-closed HTTP PASS')
            b={'child_id':c['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'mode':'DEMO_FIXTURE','idempotency':'synthetic-e2e-key'};o=post(customer,'/api/orders',b,201);oid=o['id'];url=f'/api/orders/{oid}';assert 'engine_token' not in o;assert post(customer,'/api/orders',b,201)['id']==oid;checks.append('Order creation and idempotency PASS')
            def wait(state):
                for _ in range(250):
                    v=get(customer,url).json();j=v['job'];
                    if j and j['state'] in ('FAILED','INTERRUPTED'):raise AssertionError(j)
                    if v['state']==state and (not j or j['state']=='DONE'):return v
                    time.sleep(.08)
                raise AssertionError((state,v))
            post(customer,url+'/job',{'action':'styles'},202);o=wait('STYLE_PREVIEW');assert {'styleA','styleB','styleC'}<=set(o['assets']);checks.append('Worker generates three non-AI fixture images PASS')
            sample=ROOT/'samples/exec02_fixture';sample.mkdir(exist_ok=True)
            for s in ['A','B','C']:(sample/f'STYLE_{s}_NON_AI.png').write_bytes(get(customer,url+'/asset/style'+s).content)
            post(customer,url+'/job',{'action':'style:B'},202);o=wait('PREVIEW_READY');assert o['style']=='B';post(customer,url+'/action',{'action':'approve','approve':True,'revision':o['revision']});checks.append('Style lock and explicit master approval PASS')
            post(customer,url+'/job',{'action':'build'},400);post(customer,url+'/action',{'action':'authorize_pilot','confirm_test_only':True},403);post(admin,url+'/action',{'action':'authorize_pilot','confirm_test_only':True});checks.append('Admin-only no-payment test authorization gate PASS')
            post(customer,url+'/job',{'action':'build'},202);o=wait('BOOK_REVIEW');assert o['quality']['technical_pass'] and o['quality']['visual_status']=='NOT_REVIEWED';get(customer,url+'/asset/book',403);get(customer,url+'/asset/epub',403);checks.append('Ten-page render and technical QA, private review gate PASS')
            post(admin,url+'/action',{'action':'finish_fixture','confirm_fixture_only':True});o=wait('READY');assert o['release_class']=='FIXTURE_ONLY';(sample/'FIXTURE_BOOK_10P.pdf').write_bytes(get(customer,url+'/asset/book').content)
            with PdfDocument(sample/'FIXTURE_BOOK_10P.pdf') as pdf:assert len(pdf)==10
            (sample/'PARENT_GUIDE_NOT_REVIEWED.pdf').write_bytes(get(customer,url+'/asset/guide').content)
            with PdfDocument(sample/'PARENT_GUIDE_NOT_REVIEWED.pdf') as pdf:assert len(pdf)>=1
            (sample/'FIXTURE_FLIPBOOK.html').write_bytes(get(customer,url+'/asset/flipbook').content);assert 'data:image/jpeg;base64,' in (sample/'FIXTURE_FLIPBOOK.html').read_text(encoding='utf-8');(sample/'PARENT_GUIDE_NOT_REVIEWED.json').write_text(json.dumps(o['guide'],ensure_ascii=False,indent=2),encoding='utf8');(sample/'QA.json').write_text(json.dumps(o['quality'],ensure_ascii=False,indent=2),encoding='utf8');checks.append('Private library PDF and flipbook downloads PASS')
            epub=get(customer,url+'/asset/epub')
            assert epub.headers['Content-Type']=='application/epub+zip' and 'attachment' in epub.headers['Content-Disposition']
            with zipfile.ZipFile(io.BytesIO(epub.content)) as z:assert z.testzip() is None and len([x for x in z.namelist() if x.startswith('EPUB/page-')])==10
            assert '/asset/epub' in get(customer,url+'/asset/flipbook?inline=1').text
            get(requests.Session(),url+'/asset/epub',403);get(other,url+'/asset/epub',403);checks.append('Authenticated EPUB download and isolation PASS')
            get(other,url,403);get(other,url+'/asset/book',403);assert get(other,'/api/orders').json()==[];checks.append('Cross-account order and file isolation PASS')
            post(customer,url+'/action',{'action':'delete'});get(customer,url,403);post(customer,f'/api/children/{c["id"]}/delete',{});assert get(customer,'/api/orders').json()==[];checks.append('Order and fictional child deletion PASS')
            post(customer,'/api/logout',{});get(customer,'/api/orders',403);checks.append('Logout revokes session PASS')
        finally:p.terminate();p.wait(timeout=10)
        print('\n'.join(checks));(ROOT/'evidence/exec02/HTTP_RESULTS.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'status':'PASS','provider':'DEMO_FIXTURE','network':'actual localhost HTTP','browser':'not tested here'},indent=2))
if __name__=='__main__':run()
