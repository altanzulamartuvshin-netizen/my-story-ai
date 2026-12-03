import json,os,subprocess,sys,tempfile,time
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1];PORT=18767;BASE=f'http://127.0.0.1:{PORT}'
with tempfile.TemporaryDirectory() as d:
 env=os.environ.copy();env.update(STORY_DATA_DIR=d,STORY_ENABLE_AI='0')
 p=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(PORT)],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  for _ in range(60):
   try:
    r=requests.get(BASE+'/api/config',timeout=1);assert r.status_code==200 and not r.json()['live_ready'];break
   except requests.RequestException:time.sleep(.1)
  else:raise RuntimeError('Server did not start')
  for file in ['/', '/style.css','/app.js']:assert requests.get(BASE+file).status_code==200
  profile={'mode':'DEMO_FIXTURE','nickname':'Ану','age':5,'theme':'Ид шидийн ой','outfit':'Шар алчуур','consent':True}
  r=requests.post(BASE+'/api/orders',json=profile);assert r.status_code==201;o=r.json();url=BASE+'/api/orders/'+o['id'];h={'X-Order-Token':o['token']}
  assert requests.get(url).status_code==403
  assert requests.get(url,headers=h).status_code==200
  assert requests.post(url+'/build',headers=h,json={'build':True}).status_code==400
  assert requests.post(url+'/upload',headers=h,json={'fixture':True}).status_code==200
  r=requests.post(url+'/preview',headers=h,json={});assert r.status_code==200,r.text;assert r.json()['state']=='PREVIEW_READY'
  for key in ('photo1','master','angle','cover','page01'):assert requests.get(url+'/'+key,headers=h).content.startswith(b'\x89PNG')
  assert requests.get(url+'/book',headers=h).status_code==403
  assert requests.post(url+'/approve',headers=h,json={'revision':0,'approve':True}).status_code==400
  assert requests.post(url+'/approve',headers=h,json={'revision':1,'approve':True}).json()['state']=='APPROVED'
  r=requests.post(url+'/build',headers=h,json={'build':True});assert r.status_code==200,r.text;assert r.json()['state']=='BOOK_REVIEW'
  assert requests.get(url+'/book',headers=h).content.startswith(b'%PDF')
  assert requests.post(url+'/finish',headers=h,json={'approve_book':True}).json()['state']=='READY'
  assert requests.post(url+'/delete',headers=h,json={}).json()['state']=='DELETED'
  assert requests.get(url,headers=h).status_code==403
  assert requests.get(BASE+'/',headers={'Host':'evil.test'}).status_code==403
  assert requests.get(BASE+'/',headers={'Origin':'https://evil.test'}).status_code==403
  print('HTTP_E2E PASS: static assets, config, consent, token access, preview, stale approval, PDF, final review, deletion, host/origin guard')
 finally:
  p.terminate();p.wait(timeout=10)
