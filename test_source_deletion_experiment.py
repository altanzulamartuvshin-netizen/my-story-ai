import sys, tempfile, types, unittest
from pathlib import Path
sys.modules['requests']=types.ModuleType('requests')  # Demo test has no network calls.
import config, engine

class SourceDeletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        config.DATA=Path(self.tmp.name)
        config.DESCRIPTION_ONLY=False
        engine.init()
    def tearDown(self):self.tmp.cleanup()
    def test_confirm_delete_resume_and_book(self):
        data={'mode':'DEMO_FIXTURE','consent':True,'age':5,'nickname':'Ану',
              'theme':'Ой','outfit':'Ногоон','theme_code':'forest'}
        o=engine.new(data);token=o['token'];oid=o['id']
        engine.upload(oid,token,{'fixture':True})
        engine.prepare(oid,token,{})
        # Synthetic fixture simulates a real-photo state; no actual child image.
        o=engine.load(oid,token);o['reference_kind']='photo';o['synthetic_only']=False;engine.save(o)
        root=engine.root(o);original=root/'photo-1.png'
        self.assertTrue(original.exists())
        with self.assertRaises(ValueError):
            engine.approve(oid,token,{'revision':o['revision'],'approve':True})
        self.assertTrue(original.exists())
        o=engine.approve(oid,token,{'revision':o['revision'],'approve':True,'delete_source_confirmed':True})
        self.assertEqual(o['source_deletion']['status'],'LOCAL_PATHS_REMOVED')
        self.assertFalse(original.exists())
        with self.assertRaises(PermissionError):engine.get_asset(oid,token,'photo1')
        self.assertEqual(engine.build(oid,token,{'build':True})['state'],'BOOK_REVIEW')
    def test_pending_is_resumable(self):
        data={'mode':'DEMO_FIXTURE','consent':True,'age':5,'nickname':'Ану',
              'theme':'Ой','outfit':'Ногоон','theme_code':'forest'}
        o=engine.new(data);token=o['token'];oid=o['id']
        engine.upload(oid,token,{'fixture':True})
        o=engine.load(oid,token);o['state']='SOURCE_DELETION_PENDING'
        o['source_deletion']={'status':'PENDING'};engine.save(o)
        with self.assertRaises(PermissionError):engine.get_asset(oid,token,'photo1')
        o=engine.approve(oid,token,{})
        self.assertEqual(o['source_deletion']['status'],'LOCAL_PATHS_REMOVED')
        self.assertFalse((engine.root(o)/'photo-1.png').exists())

if __name__=='__main__':unittest.main()
