"""Synthetic-only images and explicit mock API replies. Not live model/likeness testing."""
import io, json, pathlib, tempfile, unittest, base64
from unittest.mock import patch
from PIL import Image, ImageDraw
from pypdfium2 import PdfDocument
import config, engine, studio, personalization, strict_character, providers, knowledge, live_drafts, backup, character_qa

class Resp:
    def __init__(self,d,status=200):self.d=d;self.status_code=status
    def json(self):return self.d

def artificial_reference(n=0,exif=False):
    # Drawn fictional test subject, not a photograph of any real child.
    im=Image.new('RGB',(768,768),(220,215,194));d=ImageDraw.Draw(im)
    d.ellipse((180,80,588,488),fill=(76,58,51));d.ellipse((215,135,553,470),fill=(218,165,120))
    for x in range(225,550,34):d.ellipse((x,95,x+55,157),fill=(66,46,35))
    for x in (335,435):d.ellipse((x-12,276,x+12,300),fill=(30,30,30))
    d.arc((348,320,420,380),0,180,fill=(110,55,42),width=5)
    d.rounded_rectangle((210,455,558,740),radius=50,fill=(39,110+n*15,130));d.rectangle((265,550,500,580),fill=(240,190,65))
    b=io.BytesIO()
    if exif:
        e=im.getexif();e[270]='TEST_METADATA_REMOVE';im.save(b,'JPEG',quality=95,exif=e)
    else:im.save(b,'PNG')
    return b.getvalue()

class Personalization(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=pathlib.Path(self.tmp.name)/'data'
        # Retained photo code is tested only with generated references, fake
        # credentials and a mocked provider. Never reopen the release policy.
        self.cfg=patch.multiple(config,DESCRIPTION_ONLY=False,DATA=self.data,LIVE=True,FREE_CONFIRMED=True,CF_ACCOUNT='a'*32,CF_TOKEN='MOCK_TOKEN_NOT_REAL',IMAGE_LIMIT=20,TEXT_LIMIT=2,PRIVATE_PHOTO_STORAGE_CONFIRMED=False,LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED=False);self.cfg.start();studio.init()
        self.a={'id':studio.create_user('qa_parent_a','test-password-a'),'role':'customer'};self.b={'id':studio.create_user('qa_parent_b','test-password-b'),'role':'customer'};self.admin={'id':studio.create_user('qa_admin','test-password-admin','admin'),'role':'admin'};self.calls=[];self.seq=0
        self.remote_patch=patch('providers.requests.post',self.mock_response);self.remote_patch.start()
    def tearDown(self):self.remote_patch.stop();self.cfg.stop();self.tmp.cleanup()
    def body(self,fictional=True,**q):
        return {'nickname':'ЗохиомолНэр','age':3,'fictional':fictional,'consent':True,'questionnaire':{'guardian':True,'local_processing_consent':True,'profile_mode':'photo','age_months':39,'goal':'Тусламж хүсэх','interest':'toys','language':'mn','pages':10,'daily_context':'PrivateContextMarker','appearance':'PrivateAppearanceMarker',**q}}
    def create(self,**kw):return studio.child_add(self.a,self.body(**kw))
    def mock_response(self,url,**kw):
        self.calls.append((url,kw))
        if url.endswith('/chat/completions'):
            plans=[]
            for i in range(3):
                p=knowledge.plan(live_drafts.HERO,3,'RECON-HELP',i)
                plans.append(p|{'summary':f'БААТАР тусламж хүсэх {i+1} дахь үлгэр.'})
            return Resp({'model':config.CF_TEXT_MODEL,'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'ideas':plans},ensure_ascii=False)}}],'usage':{'total_tokens':1200}})
        self.seq+=1
        im=Image.new('RGB',(1024,1024),(self.seq*11%255,100,150));ImageDraw.Draw(im).rectangle((10,10,90+self.seq,100),fill='white');b=io.BytesIO();im.save(b,'PNG')
        return Resp({'success':True,'result':{'image':base64.b64encode(b.getvalue()).decode()}})
    def refs(self,c,n=1):
        return [studio.add_photo(self.a,c['id'],artificial_reference(i),True) for i in range(n)]
    def order_body(self,c,mode='FREE_CLOUD_TEMPLATE',**kw):return {'child_id':c['id'],'topic_id':'RECON-HELP','idea':0,'idempotency':'exec05-order-key-001','mode':mode,'external_consent':True,'confirm_api_calls':True,**kw}
    def job(self,o,a,expect='DONE'):
        studio.queue(self.a,o['id'],a,{'confirm_api_calls':True});self.assertTrue(studio.work_one());v=studio.order_view(self.a,o['id']);self.assertEqual(v['job']['state'],expect,v['job']);return v
    def approve(self,o,**kw):return studio.action(self.a,o['id'],{'action':'approve','approve':True,'revision':o['revision'],'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True},**kw})
    def test_questionnaire_consent_age_and_recommendation(self):
        for q in [{'guardian':False},{'local_processing_consent':False},{'age_months':132},{'age_months':True},{'pages':20}]:
            with self.assertRaises(ValueError):self.create(**q)
        c=self.create();self.assertEqual(c['questionnaire']['age_months'],39);self.assertEqual(c['recommendation']['recommended_topic_id'],'RECON-HELP');self.assertEqual(c['recommendation']['review_status'],'NOT_REVIEWED')
        self.assertEqual(len(knowledge.ideas(c['nickname'],3,'RECON-HELP','toys')),3)
        unsupported=studio.child_add(self.a,self.body(age_months=18)|{'age':1});self.assertEqual(unsupported['recommendation']['status'],'INSUFFICIENT_EVIDENCE')
        unknown=self.create(goal='unknown');self.assertEqual(unknown['recommendation']['status'],'NEEDS_TOPIC_SELECTION')
        with self.assertRaises(PermissionError):studio.child_view(self.b,c['id'])
    def test_photo_validation_metadata_limits(self):
        c=self.create();i=c['id']
        with self.assertRaises(ValueError):studio.add_photo(self.a,i,b'invalid',True)
        with self.assertRaises(ValueError):studio.add_photo(self.a,i,artificial_reference(),False)
        b=io.BytesIO();Image.new('RGB',(300,300),'black').save(b,'PNG')
        with self.assertRaises(ValueError):studio.add_photo(self.a,i,b.getvalue(),True)
        r=studio.add_photo(self.a,i,artificial_reference(0,True),True);clean=studio.photo_get(self.a,i,r['id'])
        with Image.open(io.BytesIO(clean)) as im:self.assertEqual(im.format,'PNG');self.assertEqual(len(im.getexif()),0);self.assertFalse(im.info)
        self.assertEqual(engine.digest(clean),r['sha256']);self.assertEqual(r['quality']['person_count'],'NOT_AUTOMATICALLY_VERIFIED')
        with self.assertRaises(ValueError):studio.add_photo(self.a,i,artificial_reference(0,True),True)
        for n in (1,2):studio.add_photo(self.a,i,artificial_reference(n),True)
        with self.assertRaises(ValueError):studio.add_photo(self.a,i,artificial_reference(3),True)
    def test_photo_ownership_and_delete(self):
        c=self.create();r=self.refs(c)[0];i,k=c['id'],r['id'];other=studio.child_add(self.b,self.body())
        for user,childid in [(self.b,i),(self.b,other['id']),(self.admin,i)]:
            with self.assertRaises(PermissionError):studio.photo_get(user,childid,k)
            with self.assertRaises(PermissionError):studio.photo_delete(user,childid,k)
        with self.assertRaises(PermissionError):studio.add_photo(self.b,i,artificial_reference(),True)
        studio.photo_delete(self.a,i,k)
        with self.assertRaises(PermissionError):studio.photo_get(self.a,i,k)
        studio.delete_child(self.a,i);self.assertEqual(self.calls,[])
    def test_photo_no_reference_and_no_fixture_substitute(self):
        c=self.create()
        with self.assertRaises(ValueError):studio.order_add(self.a,self.order_body(c))
        self.refs(c)
        with self.assertRaises(ValueError):studio.order_add(self.a,self.order_body(c,'DEMO_FIXTURE'))
        with self.assertRaises(PermissionError):studio.order_add(self.b,self.order_body(c))
        with patch.object(config,'IMAGE_LIMIT',15):
            with self.assertRaises(ValueError):studio.order_add(self.a,self.order_body(c))
        self.assertEqual(self.calls,[])
    def test_real_label_denies_external_and_unencrypted_backup(self):
        # This is an artificial image, flagged real only to exercise deny branches.
        with self.assertRaises(ValueError):self.create(fictional=False)
        with patch.object(config,'PRIVATE_PHOTO_STORAGE_CONFIRMED',True):
            c=self.create(fictional=False);self.refs(c)
            with self.assertRaises(ValueError):studio.make_draft(self.a,c,{'topic_id':'RECON-HELP','interest':'art','external_consent':True,'confirm_api_calls':True})
            with self.assertRaises(ValueError):studio.order_add(self.a,self.order_body(c))
            with self.assertRaises(ValueError):studio.order_add(self.a,self.order_body(c,'LOCAL_QWEN'))
            with self.assertRaises(ValueError):backup.backup(self.data,pathlib.Path(self.tmp.name)/'unsafe.zip')
            with patch.object(config,'CLOUD_REAL_PHOTOS',True):
                with self.assertRaises(ValueError):engine.new({'mode':'FREE_CLOUD_TEMPLATE','nickname':'Test','age':3,'theme':'Test','outfit':'Test','theme_code':'forest','consent':True,'synthetic_only':False,'adult_operator':True,'external_consent':True})
        self.assertEqual(self.calls,[])
    def test_strict_provider_output_preserves_original_metadata(self):
        from PIL.PngImagePlugin import PngInfo
        c=self.create();self.refs(c);o=studio.order_add(self.a,self.order_body(c));r=studio.get_order(self.a,o['id']);raw=engine.load(o['id'],r['engine_token'])
        im=Image.new('RGB',(1024,1024),'blue');meta=PngInfo();meta.add_text('synthetic_test_provenance','test credential marker');b=io.BytesIO();im.save(b,'PNG',pnginfo=meta);original=b.getvalue()
        out=engine.put(raw,'styleA',original,[]);self.assertEqual(out.read_bytes(),original)
        with Image.open(out) as image:self.assertEqual(image.info['synthetic_test_provenance'],'test credential marker')
        self.assertEqual(self.calls,[])

    def legacy_checkpoint(self, order):
        # These EXEC05 assertions concern the pre-W08/W09 photo workflow.
        # Only this isolated test store is converted to a legacy fixture.
        row=studio.get_order(self.a,order['id']);raw=engine.load(order['id'],row['engine_token'])
        raw.pop('continuity_policy',None);raw.pop('illustration_policy',None);engine.save(raw)
        return order

    def test_extended_photo_book_locks_bible_and_uses_illustrated_sheet(self):
        child = self.create(pages=13)
        self.refs(child)
        with self.assertRaises(ValueError):
            studio.order_add(self.a, self.order_body(child))
        illustrated_calls = []

        class LocalIllustrator:
            def edit(self, refs, prompt):
                sequence = len(illustrated_calls) + 1
                illustrated_calls.append((list(refs), prompt))
                stream = io.BytesIO()
                # Nonblank synthetic geometry satisfies the technical fixture's
                # input contract; this is not evidence of identity or scene quality.
                image=Image.new('RGB', (800, 800), (sequence * 10, 130, 200))
                ImageDraw.Draw(image).ellipse((100,100,300+sequence*5,500),fill='white')
                image.save(stream, 'PNG')
                return stream.getvalue()

        with patch.object(config,'local_ready',return_value=True), patch.object(engine,'provider',return_value=LocalIllustrator()):
            order = self.legacy_checkpoint(studio.order_add(self.a, self.order_body(child,'LOCAL_QWEN')))
            oid = order['id']
            order = self.job(order,'styles')
            with self.assertRaises(ValueError):
                self.job(order,'style:B')
            details = {'hair':'Богино хар үс','eyes':'Бор нүд, дугуй шил',
                       'mark':'Зүүн хацартаа нэг мэнгэтэй','outfit':'Товчтой ногоон цамц, хар гутал'}
            order = studio.action(self.a,oid,{'action':'approve_character_bible','details':details})
            self.assertTrue(order['character_bible_ready'])
            order = self.job(order,'style:B')
            self.assertEqual(len(illustrated_calls),6)
            self.assertIn('exactly four views',illustrated_calls[5][1])
            self.assertIn(details['hair'],illustrated_calls[5][1])
            order = self.approve(order,sheet_review=True)
            self.assertIn('character_bible_sha256',order['character_lock'])
            order = studio.action(self.a,oid,{'action':'approve_story','story_sha256':order['story_sha256']})
            order = self.job(order,'preview_book')
            order = studio.action(self.a,oid,{'action':'approve_book_preview','preview_sha256':order['preview_sha256']})
            studio.action(self.admin,oid,{'action':'authorize_pilot','confirm_test_only':True})
            order = self.job(order,'build')
            self.assertTrue(order['quality']['technical_pass'])
            self.assertEqual(len(illustrated_calls),19)
            self.assertEqual(self.calls,[])
            for refs,prompt in illustrated_calls[6:]:
                self.assertEqual(len(refs),3)
                self.assertIn('-sheet.',refs[2].name)
                self.assertTrue(all(not p.name.startswith('photo-') for p in refs))
                self.assertIn(details['mark'],prompt)

    def test_mock_photo_pipeline_strict_reference_lineage_review_repair(self):
        c=self.create();refs=self.refs(c,3);req={'topic_id':'RECON-HELP','interest':'toys','external_consent':True,'confirm_api_calls':True}
        draft=studio.make_draft(self.a,c,req);self.assertEqual(len(draft['ideas']),3)
        o=self.legacy_checkpoint(studio.order_add(self.a,self.order_body(c,'FREE_CF_BOOK',draft_id=draft['draft_id'])));i=o['id'];self.assertTrue(o['strict_character']);self.assertEqual(studio.order_add(self.a,self.order_body(c,'FREE_CF_BOOK',draft_id=draft['draft_id']))['id'],i)
        with self.assertRaises(ValueError):studio.photo_delete(self.a,c['id'],refs[0]['id'])
        o=self.job(o,'styles');self.assertEqual(o['state'],'STYLE_PREVIEW');self.assertEqual(len(self.calls),4)
        for _,kw in self.calls[1:]:self.assertEqual(len(kw['files']),3);self.assertIn(strict_character.MASTER,kw['data']['prompt'])
        o=self.job(o,'style:B');self.assertIn('sheet',o['assets']);self.assertEqual(len(self.calls),9);self.assertEqual(len(self.calls[4][1]['files']),4)
        with self.assertRaises(ValueError):self.approve(o)
        o=self.approve(o,sheet_review=True);self.assertEqual(o['character_lock']['source_asset_ids'],[r['id'] for r in refs]);self.assertEqual(o['character_lock']['style_id'],'B')
        studio.action(self.admin,i,{'action':'authorize_pilot','confirm_test_only':True})
        r=studio.get_order(self.a,i);token=r['engine_token'];raw=engine.load(i,token);lock=raw['character_lock'].copy();raw['character_lock']['style_id']='A';engine.save(raw)
        self.job(o,'build','FAILED');self.assertEqual(len(self.calls),9)
        raw=engine.load(i,token);raw['character_lock']=lock;engine.save(raw);o=self.job(o,'build');self.assertEqual(o['state'],'BOOK_REVIEW');self.assertEqual(len(self.calls),17);self.assertTrue(o['quality']['technical_pass']);self.assertEqual(o['quality']['visual_status'],'NOT_REVIEWED')
        for url,kw in self.calls[1:]:
            self.assertIn(strict_character.MASTER,kw['data']['prompt']);self.assertNotIn(c['nickname'],kw['data']['prompt']);self.assertNotIn('PrivateContextMarker',kw['data']['prompt']);self.assertNotIn('PrivateAppearanceMarker',kw['data']['prompt'])
        self.assertNotIn('PrivateContextMarker',json.dumps(self.calls[0][1]['json']));raw=engine.load(i,token);master=raw['assets']['master']['sha256'];angle=raw['assets']['angle']['sha256']
        self.assertEqual(len(raw['image_receipts']),16)
        for receipt,(_,kw) in zip(raw['image_receipts'],self.calls[1:]):
            self.assertEqual(receipt['transport']['wire_reference_sha256'],[engine.digest(f[1]) for f in kw['files'].values()]);self.assertEqual(receipt['transport']['http_status'],200)
        for k in character_qa.KEYS:self.assertEqual(raw['assets'][k]['reference_sha256'],[master,angle]);self.assertEqual(raw['assets'][k]['policy_sha256'],strict_character.POLICY_SHA)
        with PdfDocument(engine.asset(raw,'book')) as pdf:self.assertEqual(len(pdf),10)
        self.assertTrue(engine.asset(raw,'flipbook').is_file());self.assertTrue(engine.asset(raw,'guide').is_file())
        # Verify review cannot be bypassed and a safety/anatomy rejection blocks delivery.
        rating={k:{f:5 for f in character_qa.WEIGHTS} for k in character_qa.KEYS};checks={k:{f:True for f in strict_character.CHECKS} for k in character_qa.KEYS};checks['page02']['anatomy']=False
        args={'action':'finish_live','confirm_pilot_only':True,'review_digest':o['review_digest'],'review':{'pages':rating,'language_ok':True,'layout_ok':True}}
        with self.assertRaises(ValueError):studio.action(self.admin,i,args)
        with self.assertRaises(ValueError):studio.action(self.admin,i,args|{'character_review':checks})
        v=studio.order_view(self.a,i);self.assertEqual(v['state'],'BOOK_REVIEW');self.assertEqual(v['quality']['human_review']['character_pages']['page02']['status'],'REJECTED')
        old={k:raw['assets'][k]['sha256'] for k in character_qa.KEYS}
        for attempt in range(2):
            studio.action(self.admin,i,{'action':'repair','pages':['page02'],'review_digest':v['review_digest'],'confirm_api_calls':True});v=self.job(v,'build')
        with self.assertRaises(ValueError):studio.action(self.admin,i,{'action':'repair','pages':['page02'],'review_digest':v['review_digest'],'confirm_api_calls':True})
        raw=engine.load(i,token);self.assertEqual(len(self.calls),19);self.assertTrue(all(raw['assets'][k]['sha256']==h for k,h in old.items() if k!='page02'));self.assertNotEqual(raw['assets']['page02']['sha256'],old['page02']);self.assertEqual(v['state'],'BOOK_REVIEW')
        self.assertEqual(v['quality']['visual_status'],'NOT_REVIEWED')
        # Strict cover repair: same master, existing 9 pages preserved; new revision requires guardian reapproval.
        old_revision=v['revision'];old_page_hashes={k:raw['assets'][k]['sha256'] for k in character_qa.KEYS}
        v=studio.action(self.admin,i,{'action':'repair','pages':['cover'],'review_digest':v['review_digest'],'confirm_api_calls':True});self.assertEqual(v['state'],'PREVIEW_FAILED');self.assertEqual(v['revision'],old_revision+1);self.assertIsNone(v['character_lock'])
        v=self.job(v,'style:B');self.assertEqual(v['state'],'PREVIEW_READY');self.assertEqual(len(self.calls),20)
        with self.assertRaises(ValueError):self.approve(v,sheet_review=True,revision=old_revision)
        v=self.approve(v,sheet_review=True);v=self.job(v,'build');raw=engine.load(i,token);self.assertEqual(len(self.calls),20);self.assertEqual(v['state'],'BOOK_REVIEW')
        self.assertTrue(all(raw['assets'][k]['sha256']==h for k,h in old_page_hashes.items() if k!='cover'));self.assertNotEqual(raw['assets']['cover']['sha256'],old_page_hashes['cover'])
        self.assertTrue(all(raw['assets'][k]['original_provider_bytes'] for k in character_qa.KEYS));root=engine.root(raw);studio.action(self.a,i,{'action':'delete'});self.assertFalse(root.exists());studio.delete_child(self.a,c['id']);self.assertEqual(studio.orders(self.a),[])

if __name__=='__main__':unittest.main()
