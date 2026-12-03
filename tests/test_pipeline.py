import base64, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import config, engine, providers

PROFILE={'mode':'DEMO_FIXTURE','nickname':'Ану','age':5,'theme':'Ид шидийн ой','outfit':'Шар алчуур','consent':True}
class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.data=patch.object(config,'DATA',Path(self.tmp.name));self.data.start();engine.init()
    def tearDown(self):self.data.stop();self.tmp.cleanup()
    def order(self,**kw):
        o=engine.new(PROFILE|kw);return o['id'],o['token']
    def prepared(self):
        i,t=self.order();engine.upload(i,t,{'fixture':True});return i,t,engine.prepare(i,t,{'confirm_api_calls':True})
    def approved(self):
        i,t,p=self.prepared();engine.approve(i,t,{'revision':p['revision'],'approve':True});return i,t
    def test_consent_gate(self):
        with self.assertRaises(ValueError): self.order(consent=False)
    def test_live_disabled(self):
        with self.assertRaises(ValueError):self.order(mode='LIVE_OPENAI',external_consent=True)
    def test_order_isolation(self):
        a,ta=self.order(); b,tb=self.order()
        with self.assertRaises(PermissionError):engine.load(a,tb)
        with self.assertRaises(PermissionError):engine.get_asset(a,tb,'master')
    def test_no_preview_without_reference(self):
        i,t=self.order()
        with self.assertRaises(ValueError):engine.prepare(i,t,{'confirm_api_calls':True})
    def test_demo_blocks_real_photo(self):
        i,t=self.order()
        with self.assertRaises(ValueError):engine.upload(i,t,{'data':'abcd'})
    def test_upload_max_three(self):
        i,t=self.order()
        for _ in range(3):engine.upload(i,t,{'fixture':True})
        with self.assertRaises(ValueError):engine.upload(i,t,{'fixture':True})
    def test_upload_validation_and_metadata(self):
        im=Image.new('RGB',(90,90),'red'); ex=im.getexif();ex[270]='private caption';b=io.BytesIO();im.save(b,'JPEG',exif=ex)
        out=engine.normalized(b.getvalue())
        with Image.open(io.BytesIO(out)) as clean:self.assertEqual(len(clean.getexif()),0);self.assertEqual(clean.format,'PNG')
        with self.assertRaises(ValueError):engine.normalized(b'not image')
    def test_preview_has_four_assets(self):
        i,t,p=self.prepared();self.assertEqual(p['state'],'PREVIEW_READY');self.assertEqual(p['assets'],['angle','cover','master','page01']);self.assertEqual(p['revision'],1)
    def test_approval_required(self):
        i,t,p=self.prepared()
        with self.assertRaises(ValueError):engine.build(i,t,{'build':True,'confirm_api_calls':True})
        with self.assertRaises(PermissionError):engine.get_asset(i,t,'book')
    def test_revision_invalidates_old_approval(self):
        i,t,p=self.prepared();p2=engine.prepare(i,t,{'feedback':'Шар хүрэм'});self.assertEqual(p2['revision'],2)
        with self.assertRaises(ValueError):engine.approve(i,t,{'revision':1,'approve':True})
        with self.assertRaises(ValueError):engine.prepare(i,t,{'confirm_api_calls':True})
    def test_approved_assets_integrity(self):
        i,t=self.approved();o=engine.load(i,t);engine.asset(o,'master').write_bytes(b'broken')
        with self.assertRaises(ValueError):engine.build(i,t,{'build':True,'confirm_api_calls':True})
    def test_full_book(self):
        i,t=self.approved();o=engine.load(i,t);master=o['assets']['master']['sha256'];sample=o['assets']['page01']['sha256'];calls=[]
        real=providers.FixtureProvider.edit
        def spy(self,refs,prompt):calls.append(engine.digest(Path(refs[0]).read_bytes()));return real(self,refs,prompt)
        with patch.object(providers.FixtureProvider,'edit',spy):p=engine.build(i,t,{'build':True,'confirm_api_calls':True})
        self.assertEqual(calls,[master]*8);self.assertEqual(p['state'],'BOOK_REVIEW');self.assertEqual(len(p['assets']),13);self.assertEqual(engine.load(i,t)['assets']['page01']['sha256'],sample)
        self.assertTrue(engine.get_asset(i,t,'book').startswith(b'%PDF'));self.assertEqual(engine.finish(i,t,{'approve_book':True})['state'],'READY')
    def test_restart_marks_incomplete(self):
        i,t=self.approved();o=engine.load(i,t);o['state']='BUILDING';engine.save(o);engine.init();self.assertEqual(engine.load(i,t)['state'],'BUILD_FAILED')
    def test_delete(self):
        i,t,p=self.prepared();path=engine.root(engine.load(i,t));engine.erase(i,t);self.assertFalse(path.exists())
        with self.assertRaises(PermissionError):engine.load(i,t)
    def test_failed_build_resume_skips_completed_pages(self):
        i,t=self.approved();real=providers.FixtureProvider.edit;calls=[]
        def fail(self,refs,prompt):
            calls.append(prompt)
            if len(calls)==3:raise RuntimeError('synthetic error')
            return real(self,refs,prompt)
        with patch.object(providers.FixtureProvider,'edit',fail):
            with self.assertRaises(RuntimeError):engine.build(i,t,{'build':True,'confirm_api_calls':True})
        self.assertEqual(engine.load(i,t)['state'],'BUILD_FAILED');self.assertIn('page03',engine.load(i,t)['assets'])
        calls=[]
        def spy(self,refs,prompt):calls.append(prompt);return real(self,refs,prompt)
        with patch.object(providers.FixtureProvider,'edit',spy):engine.build(i,t,{'build':True,'confirm_api_calls':True})
        self.assertEqual(len(calls),6)
if __name__=='__main__':unittest.main()
