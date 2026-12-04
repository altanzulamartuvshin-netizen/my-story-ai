"""New zero-network tests for the customer-site live draft preflight."""
import pathlib, tempfile, unittest
from unittest.mock import patch
import config, engine, studio
from test_personalization05 import artificial_reference

class DraftPreflight(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        # Legacy photo preflight contract, artificial reference and no remote calls.
        self.env=patch.multiple(config,DESCRIPTION_ONLY=False,DATA=pathlib.Path(self.tmp.name),LIVE=True,FREE_CONFIRMED=True,CF_ACCOUNT='a'*32,CF_TOKEN='TEST_ONLY_NOT_A_SECRET',IMAGE_LIMIT=16,TEXT_LIMIT=1,PRIVATE_PHOTO_STORAGE_CONFIRMED=False)
        self.env.start();studio.init()
        self.user={'id':studio.create_user('preflight_parent','test-only-password'),'role':'customer'}
        self.child=studio.child_add(self.user,{'nickname':'Наран','age':3,'fictional':True,'consent':True,'questionnaire':{'guardian':True,'local_processing_consent':True,'profile_mode':'photo','age_months':36,'interest':'art','language':'mn','pages':10}})
        self.req={'topic_id':'RECON-HELP','interest':'art','external_consent':True,'confirm_api_calls':True}
        self.remote=patch('providers.requests.post',side_effect=AssertionError('No provider request permitted in preflight tests'));self.post=self.remote.start()
    def tearDown(self):self.remote.stop();self.env.stop();self.tmp.cleanup()
    def untouched(self):
        self.post.assert_not_called()
        with engine.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM usage').fetchone()[0],0)
        with studio.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM live_drafts').fetchone()[0],0)
    def test_missing_photo_blocks_before_spending_text_quota(self):
        with self.assertRaises(ValueError):studio.make_draft(self.user,self.child,self.req)
        self.untouched()
    def test_fifteen_attempts_insufficient_for_strict_photo_book(self):
        studio.add_photo(self.user,self.child['id'],artificial_reference(),True)
        with patch.object(config,'IMAGE_LIMIT',15):
            with self.assertRaisesRegex(ValueError,'Insufficient configured attempts'):studio.make_draft(self.user,self.child,self.req)
        self.untouched()
    def test_withdrawn_consent_blocks_even_with_reference(self):
        studio.add_photo(self.user,self.child['id'],artificial_reference(),True)
        with studio.db() as c:c.execute('UPDATE child_questionnaires SET local_processing_consent=0 WHERE child_id=?',(self.child['id'],))
        with self.assertRaisesRegex(ValueError,'Consent missing'):studio.make_draft(self.user,self.child,self.req)
        self.untouched()
    def test_real_label_blocks_cloud_before_text(self):
        with studio.db() as c:c.execute('UPDATE child_questionnaires SET fictional=0 WHERE child_id=?',(self.child['id'],))
        with self.assertRaisesRegex(ValueError,'Real child data stays local'):studio.make_draft(self.user,self.child,self.req)
        self.untouched()

if __name__=='__main__':unittest.main()
