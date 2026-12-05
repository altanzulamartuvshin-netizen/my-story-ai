"""EXEC07: customer site, admin reads, payment UI gates, photo privacy.
Synthetic only. Does not repeat the EXEC06 settlement matrix."""
import json, pathlib, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
import studio, config
from unittest.mock import patch
from test_exec06 import Base
from test_personalization05 import artificial_reference

ROOT=pathlib.Path(__file__).resolve().parents[1]

class Site(Base):
    def setUp(self):
        super().setUp();self.srv=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);self.old=studio.PORT;studio.PORT=self.srv.server_address[1]
        self.srv.daemon_threads=False  # server_close must join request handlers before deleting SQLite files.
        threading.Thread(target=self.srv.serve_forever,daemon=True).start()
    def tearDown(self):self.srv.shutdown();self.srv.server_close();studio.PORT=self.old;super().tearDown()
    def call(self,method,path,body=None,cookie=None,raw=None,ctype='application/json'):
        data=raw if raw is not None else (None if body is None else json.dumps(body).encode())
        headers={'X-Story-Local':'1'}
        if data is not None:headers['Content-Type']=ctype
        if cookie:headers['Cookie']=cookie
        req=urllib.request.Request(f'http://127.0.0.1:{studio.PORT}{path}',data=data,method=method,headers=headers)
        try:
            with urllib.request.urlopen(req) as r:return r.status,r.read(),r.headers.get('Content-Type','')
        except urllib.error.HTTPError as e:
            with e:return e.code,e.read(),e.headers.get('Content-Type','')
    def login(self,u,p):
        s,b,_=self.call('POST','/api/login',{'username':u,'password':p});self.assertEqual(s,200);return json.loads(b) or {}
    def cookie_of(self,u,p):
        req=urllib.request.Request(f'http://127.0.0.1:{studio.PORT}/api/login',data=json.dumps({'username':u,'password':p}).encode(),method='POST',headers={'Content-Type':'application/json','X-Story-Local':'1'})
        with urllib.request.urlopen(req) as r:return r.headers['Set-Cookie'].split(';')[0]
    def test_pages_and_health_flags(self):
        for path in ('/','/site.js','/site.css','/studio','/mark.svg','/media/style-a.png'):
            s,body,ct=self.call('GET',path);self.assertEqual(s,200,path);self.assertGreater(len(body),100,path)
        s,body,_=self.call('GET','/api/health');h=json.loads(body)
        self.assertEqual(h['release'],'EXEC05_PERSONALIZATION_PILOT');self.assertEqual(h['site_release'],'EXEC07')
        self.assertIs(h['print_commercial_ready'],False);self.assertIsNone(h['demo_admin'])
        js=(ROOT/'static'/'site.js').read_text(encoding='utf8')
        pay=js.split('async function payBox')[1].split('function job')[0]
        self.assertNotIn('confirm-bank',pay);self.assertNotIn('confirm-sandbox',pay)
        self.assertIn('PRINT_COMMERCIAL_READY',js)
    def test_customer_cannot_settle_and_admin_cannot_open_source_photo(self):
        ca=self.cookie_of('customer_a','synthetic-password-a');ad=self.cookie_of('test_admin','synthetic-password-admin')
        self.assertEqual(self.call('GET','/api/admin/overview',cookie=ca)[0],403)
        self.assertEqual(self.call('GET','/api/admin/users',cookie=ca)[0],403)
        s,body,_=self.call('GET','/api/admin/users',cookie=ad);users=json.loads(body)['users']
        self.assertTrue(users);self.assertFalse(any('password' in u or 'salt' in u for u in users))
        s,body,_=self.call('GET','/api/admin/overview',cookie=ad);ov=json.loads(body)
        self.assertIs(ov['print_commercial_ready'],False);self.assertIs(ov['admin_source_photo_access'],False)
        self.assertNotIn('nickname',json.dumps(ov))
        q={'age_months':36,'profile_mode':'photo','guardian':True,'local_processing_consent':True,'interest':'art','language':'mn','pages':10}
        # Seed a pre-existing artificial reference, then restore the release guard.
        with patch.object(config,'DESCRIPTION_ONLY',False):
            ch=studio.child_add(self.a,{'nickname':'Наран','age':3,'fictional':True,'consent':True,'questionnaire':q})
            ph=studio.add_photo(self.a,ch['id'],artificial_reference(),True)
        self.assertTrue(config.DESCRIPTION_ONLY)
        with self.assertRaises(ValueError):studio.add_photo(self.a,ch['id'],artificial_reference(1),True)
        self.assertEqual(self.call('GET',f"/api/children/{ch['id']}/photos/{ph['id']}",cookie=ad)[0],403)
        self.assertEqual(self.call('GET',f"/api/children/{ch['id']}/photos/{ph['id']}",cookie=self.cookie_of('customer_b','synthetic-password-b'))[0],403)
        s,raw,ct=self.call('GET',f"/api/children/{ch['id']}/photos/{ph['id']}",cookie=ca)
        self.assertEqual((s,ct.startswith('image/')),(200,True))
        o=studio.order_add(self.a,{'child_id':studio.child_add(self.a,{'nickname':'Сар','age':4,'fictional':True,'consent':True})['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'idempotency':'exec07-invoice-key-01'})
        self.assertEqual(self.call('POST',f"/api/invoices/{'0'*32}/confirm-sandbox",{},cookie=ca)[0],403)
        self.assertEqual(self.call('POST',f"/api/invoices/{'0'*32}/confirm-bank",{'bank_txn':'BANKTXN0099','amount_mnt':5000},cookie=ca)[0],403)
        self.assertEqual(self.call('POST','/api/orders/'+o['id']+'/invoice',{'provider':'SANDBOX'},cookie=ca)[0],400)

if __name__=='__main__':unittest.main()
