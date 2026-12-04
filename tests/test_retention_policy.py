"""No-destructive retention review and full fictional-book recovery. No live AI or bank calls."""
import json
import pathlib
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import backup
import character_revision
import config
import engine
import retention_policy as policy
import studio
from test_exec06 import Base


class Retention(Base):
    def test_proposal_dates_boundaries_and_holds(self):
        _, order = self.order()
        oid = order['id']
        self.assertEqual(order['retention']['status'], 'HOLD_NOT_READY')
        first = 1700000000
        with studio.db() as c:
            self.assertEqual(policy.view(c, oid, 'READY', 'PAID', now=first)['status'], 'HOLD_MISSING_RELEASE_EVIDENCE')
            c.execute('UPDATE audit SET created=? WHERE order_id=? AND action=?', (first-100, oid, 'CREATE'))
            c.execute('INSERT INTO audit(actor,order_id,action,created) VALUES (?,?,?,?)', (self.ad['id'], oid, 'finish_fixture', first))
            c.execute('INSERT INTO audit(actor,order_id,action,created) VALUES (?,?,?,?)', (self.ad['id'], oid, 'finish_live', first+100))
            def status(now, payment='PAID', state='READY'):
                return policy.view(c, oid, state, payment, now=now)
            before = status(first+7*policy.DAY-1)
            self.assertEqual(before['status'], 'PROPOSED_WINDOW')
            self.assertFalse(before['source_review_due'])
            self.assertTrue(status(first+7*policy.DAY)['source_review_due'])
            self.assertFalse(status(first+30*policy.DAY-1)['book_review_due'])
            after = status(first+30*policy.DAY)
            self.assertEqual(after['ready_at'], first)
            self.assertTrue(after['book_review_due'])
            self.assertFalse(after['auto_delete'])
            self.assertTrue(after['shared_photos_excluded'])
            self.assertTrue(after['backups_excluded'])
            self.assertTrue(after['provider_records_excluded'])
            self.assertEqual(status(first-1)['status'], 'HOLD_MISSING_RELEASE_EVIDENCE')
            self.assertEqual(status(first+30*policy.DAY, 'UNPAID')['status'], 'HOLD_PAYMENT_REVIEW')
            self.assertEqual(status(first+30*policy.DAY, 'REFUNDED')['status'], 'HOLD_PAYMENT_REVIEW')
            self.assertEqual(status(first+30*policy.DAY, state='BUILD_FAILED')['status'], 'HOLD_NOT_READY')
            c.execute('INSERT INTO jobs(id,order_id,action,state,created,updated) VALUES (?,?,?,?,?,?)', ('test-job', oid, 'build', 'RUNNING', first, first))
            self.assertEqual(status(first+30*policy.DAY)['status'], 'HOLD_ACTIVE_JOB')
            c.execute('DELETE FROM jobs WHERE id=?', ('test-job',))
            c.execute('UPDATE orders SET state=?,payment_state=? WHERE id=?', ('READY','PAID',oid))
            agg = policy.summary(c, now=first+30*policy.DAY)
            self.assertEqual((agg['book_review_due'],agg['source_review_due']), (1,1))
            self.assertNotIn(oid, json.dumps(agg))
        self.assertFalse(policy.book_available('BOOK_REVIEW','PAID'))
        self.assertFalse(policy.book_available('READY','UNPAID'))
        self.assertFalse(policy.book_available('READY','REFUNDED'))
        self.assertTrue(policy.book_available('READY','SANDBOX_PAID'))

    def test_complete_13_page_restore_and_download_gate(self):
        ch = studio.child_add(self.a, {'nickname':'Synthetic','age':4,'fictional':True,'consent':True,
            'questionnaire':{'age_months':48,'profile_mode':'description','guardian':True,
                             'local_processing_consent':True,'pages':13,'hair_color':'black'}})
        o = studio.order_add(self.a, {'child_id':ch['id'],'topic_id':'SEED-FEELINGS-01','idea':0,
                                     'idempotency':'retention-full-book-001'})
        oid = o['id']
        o = self.step(self.step(o,'styles'),'style:B')
        o = studio.action(self.a,oid,{'action':'request_character_revision','revision':o['revision'],
                                      'master_sha256':o['character_revision']['master_sha256'],
                                      'changes':{'hair_color':'brown'}})
        o = self.step(o,'style:B')
        rev = o['character_revision']
        o = studio.action(self.a,oid,{'action':'approve','approve':True,'revision':o['revision'],
                         'character_choice':rev['active'],'master_sha256':rev['master_sha256'],'angle_sha256':rev['angle_sha256']})
        o = studio.action(self.a,oid,{'action':'approve_story','story_sha256':o['story_sha256']})
        o = self.step(o,'preview_book')
        o = studio.action(self.a,oid,{'action':'approve_book_preview','preview_sha256':o['preview_sha256']})
        with patch.object(config,'PAYMENT_SANDBOX',True):
            invoice = studio.pay_invoice(self.a,oid,'SANDBOX')
            with studio.db() as c:
                studio.payments.confirm_sandbox(c,self.ad,invoice['id'])
        o = self.step(o,'build')
        o = studio.action(self.ad,oid,{'action':'finish_fixture','confirm_fixture_only':True})
        self.assertEqual(o['state'],'READY')
        self.assertEqual(o['retention']['status'],'PROPOSED_WINDOW')
        t = studio.get_order(self.a,oid)['engine_token']
        raw = engine.load(oid,t)
        manifest = {k:engine.digest(engine.asset(raw,k).read_bytes()) for k in raw['assets']}
        original = character_revision.archived_order(raw,'original')
        original_hashes = {k:engine.digest(engine.asset(original,k).read_bytes()) for k in original['assets']}
        with patch.object(studio,'now',return_value=o['retention']['ready_at']+31*policy.DAY):
            late = studio.order_view(self.a,oid)
            self.assertTrue(late['retention']['book_review_due'])
            self.assertTrue(late['retention']['source_review_due'])
            self.assertFalse(late['retention']['auto_delete'])
            self.assertEqual(studio.admin_overview(self.ad)['retention']['book_review_due'],1)
        self.assertEqual({k:engine.digest(engine.asset(raw,k).read_bytes()) for k in raw['assets']},manifest)
        with self.assertRaises(PermissionError):studio.order_view(self.b,oid)
        with self.assertRaises(PermissionError):studio.admin_overview(self.a)
        with tempfile.TemporaryDirectory() as work:
            root = pathlib.Path(work); archive = root/'backup.zip'; dest = root/'restored'
            m = backup.backup(config.DATA,archive)
            self.assertEqual(backup.restore(archive,dest),len(m))
            with patch.object(config,'DATA',dest):
                studio.init()
                restored = studio.order_view(self.a,oid)
                self.assertEqual(restored['story_sha256'],o['story_sha256'])
                self.assertEqual(restored['payment_state'],'SANDBOX_PAID')
                self.assertEqual(restored['retention']['ready_at'],o['retention']['ready_at'])
                r = engine.load(oid,studio.get_order(self.a,oid)['engine_token'])
                self.assertEqual(r['approval'],raw['approval'])
                self.assertEqual({k:engine.digest(engine.asset(r,k).read_bytes()) for k in r['assets']},manifest)
                ro = character_revision.archived_order(r,'original')
                self.assertEqual({k:engine.digest(engine.asset(ro,k).read_bytes()) for k in ro['assets']},original_hashes)
                self.assertEqual(studio.session(studio.login('customer_a','synthetic-password-a'))['id'],self.a['id'])
                with engine.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM usage').fetchone()[0],0)
                self.assert_download_gate(oid)
            with self.assertRaises(ValueError):backup.restore(archive,dest)
        self.assertEqual(studio.order_view(self.a,oid)['state'],'READY')

    def assert_download_gate(self, oid):
        server=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);old=studio.PORT;studio.PORT=server.server_address[1]
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            def login(name,password):
                request=urllib.request.Request(f'http://127.0.0.1:{studio.PORT}/api/login',data=json.dumps({'username':name,'password':password}).encode(),headers={'Content-Type':'application/json','X-Story-Local':'1'},method='POST')
                with urllib.request.urlopen(request,timeout=10) as res:return res.headers['Set-Cookie'].split(';')[0]
            def status(path,cookie):
                req=urllib.request.Request(f'http://127.0.0.1:{studio.PORT}'+path,headers={'Cookie':cookie,'X-Story-Local':'1'})
                try:
                    with urllib.request.urlopen(req,timeout=10) as res:
                        res.read();return res.status
                except urllib.error.HTTPError as e:return e.code
            a=login('customer_a','synthetic-password-a');b=login('customer_b','synthetic-password-b')
            base='/api/orders/'+oid+'/asset/'
            for key in ('book','flipbook?inline=1','guide','printproof','cover','page12'):
                self.assertEqual(status(base+key,a),200,key)
                self.assertEqual(status(base+key,b),403,key)
            for payment in ('UNPAID','REFUNDED'):
                with studio.db() as c:c.execute('UPDATE orders SET payment_state=? WHERE id=?',(payment,oid))
                for key in ('book','flipbook?inline=1','guide','printproof','cover','page12'):
                    self.assertEqual(status(base+key,a),403,(payment,key))
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5);studio.PORT=old

    def test_corrupt_backup_cannot_publish_restore(self):
        self.order()
        with tempfile.TemporaryDirectory() as work:
            root=pathlib.Path(work);good=root/'good.zip';bad=root/'bad.zip';dest=root/'dest'
            backup.backup(config.DATA,good)
            with zipfile.ZipFile(good) as src,zipfile.ZipFile(bad,'x') as dst:
                for name in src.namelist():
                    payload=src.read(name)
                    dst.writestr(name,payload+b'tampered' if name=='orders.sqlite3' else payload)
            with self.assertRaisesRegex(ValueError,'Hash mismatch'):backup.restore(bad,dest)
            self.assertFalse(dest.exists())
