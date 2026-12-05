"""Contract tests only: all remote responses are mocks, no real provider or billing."""
import base64,json,tempfile,pathlib,unittest,io
from unittest.mock import patch
from PIL import Image,ImageDraw
from pypdfium2 import PdfDocument
import config,engine,studio,knowledge,live_drafts,providers,character_qa
class Resp:
    def __init__(self,data,status=200):self.data,self.status_code=data,status
    def json(self):return self.data
class BookFactory(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=patch.object(config,'DATA',pathlib.Path(self.tmp.name));self.data.start();studio.init()
        self.cfg=patch.multiple(config,LIVE=True,FREE_CONFIRMED=True,CF_ACCOUNT='a'*32,CF_TOKEN='MOCK_NOT_A_SECRET',GEMINI_KEY='',IMAGE_LIMIT=20,TEXT_LIMIT=2,CLOUD_REAL_PHOTOS=False);self.cfg.start()
        self.user={'id':studio.create_user('factory_user','synthetic-user-password'),'role':'customer'};self.other={'id':studio.create_user('factory_other','synthetic-other-password'),'role':'customer'};self.admin={'id':studio.create_user('factory_admin','synthetic-admin-password','admin'),'role':'admin'}
        self.child=studio.child_add(self.user,{'nickname':'НууцТуршилт','age':3,'consent':True,'fictional':True});self.calls=[];self.seq=0
        self.req={'topic_id':'RECON-HELP','interest':'art','external_consent':True,'confirm_api_calls':True}
        self.mock=patch('providers.requests.post',self.remote);self.mock.start()
    def tearDown(self):self.mock.stop();self.cfg.stop();self.data.stop();self.tmp.cleanup()
    def remote(self,url,**kw):
        self.calls.append((url,kw))
        if url.endswith('/chat/completions'):
            plans=[]
            for i in range(3):
                p=knowledge.plan(live_drafts.HERO,3,'RECON-HELP',i)
                plans.append(p|{'summary':f'БААТАР тусламж хүсэх {i+1} дахь адал явдалд гарлаа.'})
            return Resp({'model':config.CF_TEXT_MODEL,'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'ideas':plans},ensure_ascii=False)}}],'usage':{'prompt_tokens':200,'completion_tokens':1600,'total_tokens':1800}})
        self.seq+=1
        im=Image.new('RGB',(1024,1024),(self.seq*7%255,100,150));ImageDraw.Draw(im).rectangle((10,10,90+self.seq,100),fill='white');b=io.BytesIO();im.save(b,'PNG');return Resp({'success':True,'result':{'image':base64.b64encode(b.getvalue()).decode()}})
    def draft(self):return studio.make_draft(self.user,self.child,self.req)
    def order(self):
        d=self.draft();b=self.req|{'child_id':self.child['id'],'idea':0,'draft_id':d['draft_id'],'mode':'FREE_CF_BOOK','idempotency':'synthetic-book-key01'};return studio.order_add(self.user,b),b
    def job(self,o,a):
        studio.queue(self.user,o['id'],a,{'confirm_api_calls':True});self.assertTrue(studio.work_one());v=studio.order_view(self.user,o['id']);self.assertEqual(v['job']['state'],'DONE',v['job']);return v
    def legacy_checkpoint(self,o):
        # These original end-to-end assertions describe existing pre-W08 orders.
        # Only this isolated test fixture removes the new-order marker. The API
        # cannot do so; test_visual_continuity separately enforces new orders.
        row=studio.get_order(self.user,o['id']);raw=engine.load(o['id'],row['engine_token'])
        raw.pop('continuity_policy',None);raw.pop('illustration_policy',None);engine.save(raw);return o
    def build(self):
        o,b=self.order();self.legacy_checkpoint(o);o=self.job(o,'styles');o=self.job(o,'style:A');studio.action(self.user,o['id'],{'action':'approve','approve':True,'revision':o['revision'],'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}});studio.action(self.admin,o['id'],{'action':'authorize_pilot','confirm_test_only':True});return self.job(o,'build')
    def test_reconstructed_topics_and_abstention(self):
        self.assertEqual(len(knowledge.TOPICS),11);self.assertEqual(len(knowledge.CLAIMS),5)
        self.assertEqual(len([t for t in knowledge.topics(3) if t['topic_id'].startswith('RECON-')]),10)
        for t in knowledge.topics(3):self.assertTrue(all(knowledge.CLAIMS[x]['source_id'] in t['source_ids'] for x in t['claim_ids']));self.assertEqual(t['review_status'],'NOT_REVIEWED')
        self.assertEqual(knowledge.topics(10),[])
        with self.assertRaises(ValueError):knowledge.topic_for(2,'RECON-HELP')
    def test_cloud_mode_disabled_without_confirmation_or_capacity(self):
        for name,value in [('FREE_CONFIRMED',False),('CF_TOKEN',''),('IMAGE_LIMIT',14)]:
            with patch.object(config,name,value):
                with self.assertRaises(ValueError):self.draft()
        self.assertEqual(self.calls,[])
    def test_owned_draft_cache_and_no_private_payload(self):
        d=self.draft();self.assertEqual(len(d['ideas']),3);self.assertEqual(d['draft_id'],self.draft()['draft_id']);self.assertEqual(len(self.calls),1)
        payload=json.dumps(self.calls[0][1]['json'],ensure_ascii=False);self.assertNotIn(self.child['nickname'],payload);self.assertNotIn(self.child['id'],payload);self.assertNotIn('MOCK_NOT_A_SECRET',payload);self.assertIn(config.CF_TEXT_MODEL,payload)
        o,b=self.order();self.assertIn(self.child['nickname'],o['plan']['title']);self.assertNotIn(live_drafts.HERO,o['plan']['title']);self.assertEqual(o['story_origin'],'AI_DRAFT');self.assertEqual(o['draft_receipt']['usage']['total_tokens'],1800)
        self.assertEqual(o['id'],studio.order_add(self.user,b|{'idempotency':'different-idem-key02'})['id'])
        with self.assertRaises(ValueError):studio.order_add(self.user,b|{'idempotency':'different-idem-key03','idea':1})
        ch=studio.child_add(self.other,{'nickname':'Өөр','age':3,'consent':True,'fictional':True})
        with self.assertRaises(ValueError):studio.order_add(self.other,b|{'child_id':ch['id'],'idempotency':'other-order-key-01'})
    def test_text_429_stops_and_no_retry(self):
        with patch('providers.requests.post',return_value=Resp({},429)) as post:
            with self.assertRaises(RuntimeError):self.draft()
            with self.assertRaises(ValueError):self.draft()
            self.assertEqual(post.call_count,1)
        with engine.db() as c:self.assertEqual(c.execute("SELECT count(*) FROM usage WHERE kind='text'").fetchone()[0],1)
        with self.assertRaises(ValueError):engine.check_cloud_stop()
    def test_invalid_output_does_not_publish(self):
        with patch('providers.requests.post',return_value=Resp({'model':'unexpected','choices':[{'finish_reason':'stop','message':{'content':'{}'}}]})):
            with self.assertRaises(RuntimeError):self.draft()
        with studio.db() as c:self.assertEqual(c.execute('SELECT state FROM live_drafts').fetchone()[0],'BLOCKED')
    def test_restart_unknown_text_outcome(self):
        with studio.db() as c:c.execute("INSERT INTO live_drafts(id,child_id,topic_id,interest,kb_version,state,created) VALUES (?,?,?,?,?,'RUNNING',?)",('interrupted',self.child['id'],'RECON-HELP','art',knowledge.KB['version'],studio.now()))
        studio.init()
        with self.assertRaises(ValueError):self.draft()
        with self.assertRaises(ValueError):engine.check_cloud_stop()
        self.assertEqual(self.calls,[])
    def test_live_mock_full_contract_and_selective_repair(self):
        o=self.build();self.assertEqual(o['state'],'BOOK_REVIEW');self.assertEqual(len(self.calls),16);self.assertEqual(len(o['image_receipts']),15)
        self.assertTrue(all(x['status']=='ASSET_VALIDATED' for x in o['image_receipts']));self.assertTrue(o['quality']['technical_pass']);self.assertEqual(o['quality']['visual_status'],'NOT_REVIEWED')
        for url,k in self.calls[1:]:self.assertTrue(url.endswith(config.CF_MODEL));self.assertNotIn(self.child['nickname'],k['data']['prompt']);self.assertFalse(k['allow_redirects'])
        with self.assertRaises(PermissionError):studio.order_view(self.other,o['id'])
        r=studio.get_order(self.user,o['id']);raw=engine.load(o['id'],r['engine_token']);root=engine.root(raw)
        with PdfDocument(root/'book.pdf') as pdf:self.assertEqual(len(pdf),10)
        self.assertTrue((root/'flipbook.html').is_file() and (root/'guide.pdf').is_file())
        # Must not publish without an actual operator rating. Test only fabricated low ratings for rejection.
        with self.assertRaises(ValueError):studio.action(self.admin,o['id'],{'action':'finish_live','confirm_pilot_only':True,'review_digest':o['review_digest'],'review':{}})
        prior={k:v['sha256'] for k,v in raw['assets'].items() if k.startswith('page') or k=='cover'}
        studio.action(self.admin,o['id'],{'action':'repair','pages':['page02'],'review_digest':o['review_digest'],'confirm_api_calls':True});o=self.job(o,'build');self.assertEqual(len(self.calls),17)
        raw=engine.load(o['id'],r['engine_token']);self.assertNotEqual(prior['page02'],raw['assets']['page02']['sha256']);self.assertTrue(all(raw['assets'][k]['sha256']==v for k,v in prior.items() if k!='page02'))
        self.assertEqual(o['guide']['review_status'],'NOT_REVIEWED');self.assertEqual(o['state'],'BOOK_REVIEW')
    def test_image_quota_denial(self):
        o,b=self.order();studio.queue(self.user,o['id'],'styles',{'confirm_api_calls':True});
        with patch.object(config,'IMAGE_LIMIT',14):studio.work_one()
        self.assertEqual(studio.order_view(self.user,o['id'])['job']['state'],'FAILED');self.assertEqual(len(self.calls),1)
    def test_identical_previews_rejected(self):
        o,b=self.order();raw=providers.fixture_art('scene',0)
        with patch('providers.requests.post',return_value=Resp({'success':True,'result':{'image':base64.b64encode(raw).decode()}})) as post:
            studio.queue(self.user,o['id'],'styles',{'confirm_api_calls':True});studio.work_one();self.assertEqual(post.call_count,3)
        v=studio.order_view(self.user,o['id']);self.assertEqual(v['state'],'PREVIEW_FAILED');self.assertEqual(v['job']['state'],'FAILED');self.assertIn('Duplicate style',v['job']['error'])
    def test_image_429_stops_pipeline(self):
        o,b=self.order()
        with patch('providers.requests.post',return_value=Resp({},429)) as post:
            studio.queue(self.user,o['id'],'styles',{'confirm_api_calls':True});studio.work_one();self.assertEqual(post.call_count,1)
            studio.queue(self.user,o['id'],'styles',{'confirm_api_calls':True});studio.work_one();self.assertEqual(post.call_count,1)
        v=studio.order_view(self.user,o['id']);self.assertEqual(v['state'],'PREVIEW_FAILED');self.assertEqual(v['image_receipts'][0]['status'],'FAILED_OR_UNKNOWN')
    def test_cloud_interrupted_image_outcome(self):
        o,b=self.order();r=studio.get_order(self.user,o['id']);raw=engine.load(o['id'],r['engine_token']);raw['state']='PREPARING';raw['image_receipts']=[{'status':'RESERVED_UNKNOWN'}];engine.save(raw);studio.init()
        with self.assertRaises(ValueError):engine.check_cloud_stop()
        self.assertEqual(studio.order_view(self.user,o['id'])['state'],'PREVIEW_FAILED')
if __name__=='__main__':unittest.main()
