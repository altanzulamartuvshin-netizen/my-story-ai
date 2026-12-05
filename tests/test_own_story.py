"""Customer-authored manuscript entry; isolated synthetic data, no live API."""
import copy
import unittest
from unittest.mock import patch
import config, engine, studio, studio_pipeline as pipe, providers
from test_exec06 import Base

TEXTS = [
    'Наран цаасан шувуу хийж эхлэв.',
    'Цаас нь салхинд хийслээ.',
    'Наран цаасаа барьж авав.',
    'Булан нь урагдсан байлаа.',
    'Наран жаахан гуниглав.',
    'Ээж ээ, надад туслаач!',
    'Ээж нь цаас наах тууз авчрав.',
    'Тэд урагдсан буланг наав.',
    'Наран шувуунд цэнхэр далавч зурав.',
    'Шувууг цонхны дэргэд тавилаа.',
    'Салхинд далавч нь хөдөллөө.',
    'Наран инээгээд ээждээ талархав.',
]

class OwnStory(Base):
    def setUp(self):
        super().setUp()
        self.ch=studio.child_add(self.a,{'nickname':'Наран','age':4,'fictional':True,'consent':True,
            'questionnaire':{'age_months':48,'profile_mode':'description','guardian':True,'local_processing_consent':True,'pages':13,'hair_color':'brown'}})
        self.bod={'child_id':self.ch['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'idempotency':'own-story-test-0001',
                  'mode':'DEMO_FIXTURE','own_story':{'title':'Наран ба цаасан шувуу','texts':TEXTS[:],'cover_scene':'','scenes':[],'rights_confirmed':True}}

    def test_preserve_manuscript_no_ai_and_idempotency(self):
        o=studio.order_add(self.a,self.bod)
        self.assertEqual(o['story_origin'],'USER_WRITTEN')
        self.assertEqual(o['title'],self.bod['own_story']['title'])
        self.assertEqual([p['text'] for p in o['plan']['pages']],TEXTS)
        self.assertFalse(o['story_ready']);self.assertIsNone(o['draft_receipt'])
        self.assertEqual(o['guide']['sources'],[]);self.assertEqual(o['guide']['claim_ids'],[])
        self.assertEqual(studio.order_add(self.a,self.bod)['id'],o['id'])
        with self.assertRaises(PermissionError):studio.order_view(self.b,o['id'])
        with engine.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM usage').fetchone()[0],0)

    def test_reject_invalid_before_creating_order(self):
        for changes in ({'texts':TEXTS[:-1]},{'rights_confirmed':False},{'title':'http://example.com'}, {'scenes':['one scene']}, {'texts':[TEXTS[0]]*11+['Contact 123456789']}):
            b=copy.deepcopy(self.bod);b['own_story'].update(changes)
            with self.assertRaises(ValueError):studio.order_add(self.a,b)
        with studio.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0],0)
        with engine.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM usage').fetchone()[0],0)

    def test_block_cloud_and_allow_direct_local_manuscript(self):
        for m in config.CLOUD_MODES:
            with patch.object(config,'extended_cloud_ready',return_value=True),patch.object(config,'ready',return_value=True):
                with self.assertRaises(ValueError):studio.order_add(self.a,{**self.bod,'mode':m,'external_consent':True,'confirm_api_calls':True})
        with patch.multiple(config,IMAGE_LIMIT=20),patch.object(config,'ready',return_value=True):
            direct=studio.order_add(self.a,{**self.bod,'idempotency':'own-story-local-0001','mode':'LOCAL_QWEN','confirm_api_calls':True})
            self.assertEqual([p['text'] for p in direct['plan']['pages']],TEXTS)
            self.assertIsNone(direct['draft_receipt'])
            self.assertEqual(direct['state'],'PHOTO_UPLOADED')
        o=studio.order_add(self.a,self.bod)
        r=studio.get_order(self.a,o['id']);raw=engine.load(o['id'],r['engine_token'])
        with self.assertRaisesRegex(ValueError,'local-only'):engine.generation_guard({**raw,'mode':'FREE_CF_BOOK'})

    def test_local_direct_illustration_receives_current_text_no_text_model(self):
        # Use the real Studio queue/receipt/approval code; only the image model is faked.
        prompts=[]
        class LocalMock:
            def __init__(self,mode,reserve):self.reserve=reserve
            def edit(self,refs,prompt):
                self.reserve('image');prompts.append(prompt)
                # Unique deterministic test images, not evidence of illustration quality.
                import io
                from PIL import Image,ImageDraw
                im=Image.new('RGB',(768,768),(20+len(prompts)*9,110,140))
                ImageDraw.Draw(im).rectangle((10,20,50+len(prompts)*10,160),fill='white')
                out=io.BytesIO();im.save(out,format='PNG');return out.getvalue()
        with patch.multiple(config,IMAGE_LIMIT=20),patch.object(config,'ready',return_value=True),patch.object(providers,'LocalProvider',LocalMock):
            o=studio.order_add(self.a,{**self.bod,'mode':'LOCAL_QWEN','confirm_api_calls':True});i=o['id']
            # Legacy local transport regression. New local orders remain blocked
            # until reference support is verified; W08 tests assert that boundary.
            row=studio.get_order(self.a,i);raw=engine.load(i,row['engine_token']);raw.pop('continuity_policy',None);raw.pop('illustration_policy',None);engine.save(raw)
            def step(o,a):
                studio.queue(self.a,i,a,{'confirm_api_calls':True});self.assertTrue(studio.work_one())
                r=studio.order_view(self.a,i);self.assertEqual(r['job']['state'],'DONE',r['job']);return r
            o=step(step(o,'styles'),'style:B')
            o=studio.action(self.a,i,{'action':'approve','approve':True,'revision':o['revision'],'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}})
            edited=TEXTS[:];edited[1]='Цаас салхинд нисэн одлоо.'
            o=studio.action(self.a,i,{'action':'edit_story_text','story_sha256':o['story_sha256'],'texts':edited})
            with self.assertRaises(ValueError):studio.queue(self.a,i,'preview_book',{'confirm_api_calls':True})
            o=studio.action(self.a,i,{'action':'approve_story','story_sha256':o['story_sha256']});o=step(o,'preview_book')
            self.assertEqual(len(prompts),8);self.assertIn(edited[0],prompts[6]);self.assertIn(edited[1],prompts[7]);self.assertNotIn(TEXTS[1],prompts[7]);self.assertNotIn(edited[2],prompts[7])
            self.assertIn('ONE child',prompts[7]);self.assertIn('MANUSCRIPT_DATA',prompts[7]);self.assertEqual(o['state'],'BOOK_PREVIEW_READY')
            o=studio.action(self.a,i,{'action':'approve_book_preview','preview_sha256':o['preview_sha256']})
            with self.assertRaises(ValueError):studio.queue(self.a,i,'build',{'confirm_api_calls':True})
            studio.action(self.ad,i,{'action':'authorize_pilot','confirm_test_only':True});o=step(o,'build')
            self.assertEqual(len(prompts),18);self.assertEqual(len(o['image_receipts']),18)
            self.assertTrue(o['quality']['technical_pass']);self.assertEqual(o['quality']['visual_status'],'NOT_REVIEWED');self.assertEqual(o['state'],'BOOK_REVIEW')
            self.assertEqual([p['text'] for p in o['plan']['pages']],edited)
            for idx in range(1,13):
                self.assertIn(edited[idx-1],prompts[idx+5]);self.assertIn('current_text',prompts[idx+5])
            with engine.db() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM usage WHERE kind='text'").fetchone()[0],0)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM usage WHERE kind='image'").fetchone()[0],18)

    def test_user_story_full_fixture_review_and_pdf(self):
        o=studio.order_add(self.a,self.bod);i=o['id']
        o=self.step(self.step(o,'styles'),'style:B')
        o=studio.action(self.a,i,{'action':'approve','approve':True,'revision':o['revision']})
        with self.assertRaises(ValueError):studio.queue(self.a,i,'preview_book',{})
        o=studio.action(self.a,i,{'action':'approve_story','story_sha256':o['story_sha256']})
        self.assertTrue(o['story_ready'])
        o=self.step(o,'preview_book');o=studio.action(self.a,i,{'action':'approve_book_preview','preview_sha256':o['preview_sha256']})
        studio.action(self.ad,i,{'action':'authorize_pilot','confirm_test_only':True});o=self.step(o,'build')
        self.assertEqual(o['state'],'BOOK_REVIEW');self.assertEqual(o['story_origin'],'USER_WRITTEN')
        self.assertEqual([p['text'] for p in o['plan']['pages']],TEXTS)
        self.assertTrue(o['quality']['technical_pass'])
        from pypdf import PdfReader
        r=studio.get_order(self.a,i);raw=engine.load(i,r['engine_token']);pdf=PdfReader(str(engine.asset(raw,'book')))
        self.assertEqual(len(pdf.pages),13)
        for idx, text in enumerate(TEXTS,1):self.assertIn(text,' '.join(pdf.pages[idx].extract_text().split()))
        with engine.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM usage').fetchone()[0],0)

if __name__=='__main__':unittest.main()
