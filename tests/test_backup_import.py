import tempfile,pathlib,unittest,json,zipfile
from unittest.mock import patch
import config,studio,backup,research_import
class Recovery(unittest.TestCase):
    def test_backup_restore(self):
        with tempfile.TemporaryDirectory() as t:
            r=pathlib.Path(t);data=r/'data';dest=r/'restore'
            with patch.object(config,'DATA',data):
                studio.init();u=studio.create_user('restore_user','synthetic-restore-pass');studio.child_add({'id':u,'role':'customer'},{'nickname':'Наран','age':3,'fictional':True,'consent':True})
            m=backup.backup(data,r/'backup.zip');self.assertEqual(backup.restore(r/'backup.zip',dest),len(m))
            with patch.object(config,'DATA',dest):
                studio.init();self.assertEqual(studio.session(studio.login('restore_user','synthetic-restore-pass'))['id'],u)
            with self.assertRaises(ValueError):backup.restore(r/'backup.zip',dest)
    def test_quarantine_no_auto_promotion(self):
        with tempfile.TemporaryDirectory() as t:
            r=pathlib.Path(t);p=r/'raw.json';p.write_text('{"topics":[]}');receipt=research_import.stage(p,r/'q');self.assertEqual(receipt['status'],'PENDING_SOURCE_VERIFICATION');self.assertTrue((r/'q'/receipt['sha256']/'RECEIPT.json').exists())
if __name__=='__main__':unittest.main()
