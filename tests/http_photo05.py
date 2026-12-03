"""Actual localhost HTTP, no remote AI calls, drawn synthetic reference only."""
import os, sys, tempfile, subprocess, pathlib, time, json, socket, requests, io
from PIL import Image
from test_personalization05 import artificial_reference
ROOT=pathlib.Path(__file__).resolve().parents[1]

def run():
    checks=[]
    def mark(s):checks.append(s);print('PASS',s,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        env=os.environ.copy();env.update(STORY_DATA_DIR=tmp,STORY_ENABLE_AI='0',STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0',STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0')
        subprocess.run([sys.executable,'-c',"import studio;studio.init();studio.create_user('http_admin','synthetic-admin-pass','admin')"],cwd=ROOT,env=env,check=True)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'studio.py','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        def get(s,path,status=200):
            r=s.get(base+path,timeout=10);assert r.status_code==status,(path,r.status_code,r.text[:180]);return r
        def post(s,path,b,status=200,headers=None):
            r=s.post(base+path,json=b,headers={'X-Story-Local':'1',**(headers or {})},timeout=10);assert r.status_code==status,(path,r.status_code,r.text[:180]);return r.json()
        def upload(s,path,raw,status=201,extra=None):
            r=s.post(base+path,data=raw,headers={'Content-Type':'image/jpeg','X-Story-Local':'1','X-Photo-Single-Child':'1',**(extra or {})},timeout=10);assert r.status_code==status,(path,r.status_code,r.text[:180]);return r.json()
        try:
            for _ in range(100):
                try:
                    h=requests.get(base+'/api/health',timeout=1)
                    if h.ok:break
                except requests.RequestException:time.sleep(.1)
            else:raise RuntimeError('Server startup failed')
            h=h.json();assert h['release']=='EXEC05_PERSONALIZATION_PILOT' and not h['live_ready'] and not h['real_local_ready'];mark('runtime health fail-closed')
            a,b,ad=requests.Session(),requests.Session(),requests.Session();html=get(a,'/').text;js=get(a,'/studio.js').text
            for k in ('ageMonths','photoType','goal','daily_context','practice','photoFiles','singleChild','pageCount','localConsent'):assert f'id="{k}"' in html
            assert 'sheet_review' in js and 'character_review' in js;mark('web questionnaire / upload / review controls served')
            for s,u in [(a,'http_a'),(b,'http_b')]:post(s,'/api/signup',{'username':u,'password':'synthetic-user-pass'},201);post(s,'/api/login',{'username':u,'password':'synthetic-user-pass'})
            post(ad,'/api/login',{'username':'http_admin','password':'synthetic-admin-pass'});mark('three separate real HTTP sessions')
            q={'nickname':'Зохиомол','age':3,'fictional':True,'consent':True,'questionnaire':{'guardian':True,'local_processing_consent':True,'age_months':38,'profile_mode':'photo','goal':'тусламж хүсэх','interest':'toys','language':'mn','pages':10}}
            post(a,'/api/children',q|{'consent':False},400);post(a,'/api/children',q|{'fictional':False},400);c=post(a,'/api/children',q,201);i=c['id'];assert c['questionnaire']['age_months']==38 and c['recommendation']['recommended_topic_id']=='RECON-HELP';mark('guardian / private storage gate and age routing')
            path=f'/api/children/{i}/photos';raw=artificial_reference(0,True)
            upload(a,path,raw,400,{'X-Photo-Single-Child':'0'});upload(a,path,raw,403,{'Origin':'https://not-authorized.invalid'});upload(b,path,raw,403);mark('photo consent / cross-origin / cross-owner upload denied')
            r=upload(a,path,raw);k=r['id'];asset=path+'/'+k;pic=get(a,asset);assert pic.headers['Content-Type']=='image/png' and pic.headers['Cache-Control']=='no-store'
            with Image.open(io.BytesIO(pic.content)) as im:assert not im.getexif() and not im.info
            upload(a,path,raw,400);assert len(get(a,'/api/children').json()[0]['photos'])==1;mark('actual JPEG upload / metadata stripping / duplicate deny / authenticated PNG retrieval')
            for s in (b,ad,requests.Session()):get(s,asset,403)
            post(b,asset+'/delete',{},403);mark('photo read/delete owner-only, admin source denied')
            ideas=post(a,f'/api/children/{i}/ideas',{'topic_id':'RECON-HELP','interest':'toys'});assert len(ideas)==3 and all(x['source_ids'] for x in ideas);mark('three evidence-linked templates (not AI)')
            post(a,'/api/orders',{'child_id':i,'topic_id':'RECON-HELP','idea':0,'mode':'DEMO_FIXTURE','idempotency':'photo-http-order-123'},400)
            post(a,f'/api/children/{i}/live-ideas',{'topic_id':'RECON-HELP','interest':'toys','external_consent':True,'confirm_api_calls':True},400);mark('no fixture substitute or unconfigured provider calls')
            post(a,asset+'/delete',{});get(a,asset,403);post(a,f'/api/children/{i}/delete',{});assert not get(a,'/api/children').json();mark('photo and child deletion')
            post(a,'/api/logout',{});get(a,'/api/children',403);mark('session revoked')
        finally:
            p.terminate();p.wait(timeout=10)
        report={'status':'PASS','checks':checks,'passed':len(checks),'runtime':'actual localhost HTTP (ephemeral test port, process terminated)','remote_calls':0,'photo_kind':'drawn artificial reference','browser':'NOT_RUN; prior administrator restriction remains historical','model_inference':'NOT_RUN'}
        (ROOT/'evidence/exec05/HTTP_PHOTO_RESULTS.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':run()
