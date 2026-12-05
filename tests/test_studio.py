import tempfile, pathlib, unittest, json, shutil
from unittest.mock import patch
import config, engine, studio, knowledge
from pypdfium2 import PdfDocument
class Studio(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=patch.object(config,'DATA',pathlib.Path(self.tmp.name));self.data.start();studio.init()
        self.a={'id':studio.create_user('customer_a','synthetic-password-a'),'role':'customer'}
        self.b={'id':studio.create_user('customer_b','synthetic-password-b'),'role':'customer'}
        self.ad={'id':studio.create_user('test_admin','synthetic-password-admin','admin'),'role':'admin'}
    def tearDown(self):self.data.stop();self.tmp.cleanup()
    def create(self):
        c=studio.child_add(self.a,{'nickname':'Наран','age':3,'fictional':True,'consent':True})
        b={'child_id':c['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'idempotency':'test-idempotency-key'}
        return c,studio.order_add(self.a,b),b
    def step(self,o,action):
        studio.queue(self.a,o['id'],action,{})
        self.assertTrue(studio.work_one());r=studio.order_view(self.a,o['id']);self.assertEqual(r['job']['state'],'DONE',r['job']);return r
    def test_auth_and_consent(self):
        token=studio.login('customer_a','synthetic-password-a');self.assertEqual(studio.session(token)['id'],self.a['id'])
        with self.assertRaises(PermissionError):studio.login('customer_a','wrong-password')
        with self.assertRaises(ValueError):studio.child_add(self.a,{'nickname':'Наран','age':3,'fictional':True,'consent':False})
        with self.assertRaises(ValueError):studio.child_add(self.a,{'nickname':'Наран','age':3,'fictional':False,'consent':True})
        with self.assertRaises(ValueError):knowledge.topic_for(9,'SEED-FEELINGS-01')
        self.assertEqual(len(knowledge.ideas('Наран',3,'SEED-FEELINGS-01')),3)
    def test_isolation_and_idempotency(self):
        c,o,b=self.create();self.assertEqual(o['id'],studio.order_add(self.a,b)['id'])
        with self.assertRaises(PermissionError):studio.order_view(self.b,o['id'])
        with self.assertRaises(PermissionError):studio.child(self.b,c['id'])
        with self.assertRaises(PermissionError):studio.action(self.a,o['id'],{'action':'authorize_pilot','confirm_test_only':True})
        with self.assertRaises(ValueError):studio.queue(self.a,o['id'],'build',{})
        studio.queue(self.a,o['id'],'styles',{})
        with self.assertRaises(ValueError):studio.queue(self.a,o['id'],'styles',{})
        with self.assertRaises(ValueError):studio.action(self.a,o['id'],{'action':'delete'})
    def test_full_fixture(self):
        c,o,b=self.create();i=o['id'];o=self.step(o,'styles');self.assertEqual(o['state'],'STYLE_PREVIEW');self.assertTrue({'styleA','styleB','styleC'}<=set(o['assets']))
        o=self.step(o,'style:B');self.assertEqual(o['state'],'PREVIEW_READY');self.assertEqual(o['style'],'B')
        with self.assertRaises(ValueError):studio.action(self.a,i,{'action':'approve','approve':True,'revision':0})
        studio.action(self.a,i,{'action':'approve','approve':True,'revision':o['revision']})
        with self.assertRaises(ValueError):studio.queue(self.a,i,'build',{})
        studio.action(self.ad,i,{'action':'authorize_pilot','confirm_test_only':True});o=self.step(o,'build');self.assertEqual(o['state'],'BOOK_REVIEW');self.assertTrue(o['quality']['technical_pass'],o['quality']);self.assertEqual(o['quality']['visual_status'],'NOT_REVIEWED')
        r=studio.get_order(self.a,i);rec=engine.load(i,r['engine_token']);root=engine.root(rec)
        with PdfDocument(root/'book.pdf') as pdf:self.assertEqual(len(pdf),10)
        self.assertIn('data:image/jpeg;base64,',(root/'flipbook.html').read_text(encoding='utf-8'))
        self.assertEqual(o['guide']['review_status'],'NOT_REVIEWED');self.assertEqual(len(o['guide']['sources']),3)
        o=studio.action(self.ad,i,{'action':'finish_fixture','confirm_fixture_only':True});self.assertEqual(o['state'],'READY');self.assertEqual(o['release_class'],'FIXTURE_ONLY')
        studio.action(self.a,i,{'action':'delete'});self.assertFalse(root.exists());studio.delete_child(self.a,c['id'])
        self.assertEqual(studio.orders(self.a),[])
    def test_restart_reconcile(self):
        c,o,b=self.create();i=o['id'];studio.queue(self.a,i,'styles',{})
        with studio.db() as db:db.execute("UPDATE jobs SET state='RUNNING' WHERE order_id=?",(i,))
        r=studio.get_order(self.a,i);rec=engine.load(i,r['engine_token']);rec['state']='PREPARING';engine.save(rec)
        studio.init();v=studio.order_view(self.a,i);self.assertEqual(v['job']['state'],'INTERRUPTED');self.assertEqual(v['state'],'PREVIEW_FAILED');self.assertFalse(studio.work_one());self.step(v,'styles')
    def test_no_paid_provider(self):
        c,o,b=self.create();b['idempotency']='new-idempotency-key'
        with self.assertRaises(ValueError):studio.order_add(self.a,b|{'mode':'LIVE_OPENAI'})
        with patch.object(config,'LIVE',False):
            with self.assertRaises(ValueError):studio.order_add(self.a,b|{'mode':'FREE_CLOUD_TEMPLATE','external_consent':True,'confirm_api_calls':True})
if __name__=='__main__':unittest.main()
