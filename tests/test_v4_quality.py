import tempfile,unittest,base64,io
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
import config,engine,providers,character_qa
from test_free_providers import P,Resp
PREVIEW={'source_match':True,'same_character':True,'safe':True,'story_sample':True}
def ratings(value=4):return {'pages':{k:{f:value for f in character_qa.WEIGHTS} for k in character_qa.KEYS},'language_ok':True,'layout_ok':True}
class V4(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.dp=patch.object(config,'DATA',Path(self.tmp.name));self.dp.start();engine.init()
  self.cp=patch.multiple(config,LIVE=True,FREE_CONFIRMED=True,CF_ACCOUNT='a'*32,CF_TOKEN='mock-only',GEMINI_KEY='',CLOUD_REAL_PHOTOS=False,IMAGE_LIMIT=12,TEXT_LIMIT=1);self.cp.start();self.calls=[]
 def tearDown(self):self.cp.stop();self.dp.stop();self.tmp.cleanup()
 def post(self,url,**kw):
  self.calls.append((url,kw)); im=Image.new('RGB',(1024,1024),'#f7edd7');ImageDraw.Draw(im).rectangle((0,0,500+len(self.calls),700),fill='#38695a');b=io.BytesIO();im.save(b,'PNG');return Resp({'success':True,'result':{'image':base64.b64encode(b.getvalue()).decode()}})
 def preview(self):
  o=engine.new(P|{'mode':'FREE_CLOUD_TEMPLATE','theme_code':'forest'});i,t=o['id'],o['token'];engine.upload(i,t,{'fixture':True});engine.prepare(i,t,{'confirm_api_calls':True});return i,t
 def full(self):
  with patch('providers.requests.post',self.post):
   i,t=self.preview();engine.approve(i,t,{'revision':1,'approve':True,'preview_review':PREVIEW});o=engine.build(i,t,{'build':True,'confirm_api_calls':True});return i,t,o
 def test_cloud_template_without_gemini_and_review(self):
  self.assertFalse(config.ready('FREE_CLOUD'));self.assertTrue(config.ready('FREE_CLOUD_TEMPLATE'));i,t,o=self.full();self.assertEqual(len(self.calls),12);self.assertEqual(o['cost_attempts'],{'image':12,'text':0});self.assertTrue(o['quality']['technical_pass']);self.assertTrue(all('cloudflare.com' in x[0] for x in self.calls));self.assertTrue(all(len(x[1]['files'])==2 for x in self.calls[2:]));self.assertTrue(all(x[1]['files']['input_image_0'][1]==self.calls[2][1]['files']['input_image_0'][1] and x[1]['files']['input_image_1'][1]==self.calls[2][1]['files']['input_image_1'][1] for x in self.calls[2:]));self.assertEqual(o['release_class'],'PILOT_ONLY')
  with self.assertRaises(ValueError):engine.finish(i,t,{'approve_book':True})
  with self.assertRaises(ValueError):engine.finish(i,t,{'approve_book':True,'review_digest':'bad','review':ratings()})
  r=ratings();r['pages']['page09']['safety']=2
  with self.assertRaises(ValueError):engine.finish(i,t,{'approve_book':True,'review_digest':o['review_digest'],'review':r})
  self.assertEqual(engine.load(i,t)['state'],'BOOK_REVIEW');self.assertEqual(engine.finish(i,t,{'approve_book':True,'review_digest':o['review_digest'],'review':ratings()})['release_class'],'PILOT_REVIEWED')
 def test_preview_review_required(self):
  with patch('providers.requests.post',self.post):i,t=self.preview()
  with self.assertRaises(ValueError):engine.approve(i,t,{'revision':1,'approve':True})
 def test_angle_mutation_denied(self):
  with patch('providers.requests.post',self.post):i,t=self.preview();engine.approve(i,t,{'revision':1,'approve':True,'preview_review':PREVIEW});o=engine.load(i,t);engine.asset(o,'angle').write_bytes(b'changed')
  with self.assertRaises(ValueError):engine.build(i,t,{'build':True,'confirm_api_calls':True})
  self.assertEqual(len(self.calls),4)
 def test_duplicate_and_low_resolution_gate(self):
  def duplicate(*a,**kw):return Resp({'success':True,'result':{'image':base64.b64encode(providers.fixture_art('master',0)).decode()}})
  with patch('providers.requests.post',duplicate):i,t=self.preview();engine.approve(i,t,{'revision':1,'approve':True,'preview_review':PREVIEW});o=engine.build(i,t,{'build':True,'confirm_api_calls':True})
  self.assertTrue(o['quality']['exact_duplicate']);self.assertFalse(o['quality']['technical_pass'])
  with self.assertRaises(ValueError):engine.finish(i,t,{'approve_book':True,'review_digest':o['review_digest'],'review':ratings(5)})
 def test_missing_and_non_integer_ratings(self):
  r=ratings();r['pages'].pop('cover');self.assertRaises(ValueError,character_qa.evaluate,r,{'technical_pass':True});r=ratings();r['pages']['cover']['safety']=True;self.assertRaises(ValueError,character_qa.evaluate,r,{'technical_pass':True})
 def test_reference_access_is_private(self):
  with patch('providers.requests.post',self.post):i,t=self.preview()
  self.assertTrue(engine.get_asset(i,t,'photo1').startswith(b'\x89PNG'));self.assertRaises(PermissionError,engine.get_asset,i,'wrong','photo1')
 def test_preview_cap_fail_before_provider(self):
  with patch.object(config,'IMAGE_LIMIT',3),patch('providers.requests.post',self.post):
   o=engine.new(P|{'mode':'FREE_CLOUD_TEMPLATE','theme_code':'forest'});i,t=o['id'],o['token'];engine.upload(i,t,{'fixture':True});self.assertRaises(ValueError,engine.prepare,i,t,{'confirm_api_calls':True});self.assertEqual(len(self.calls),0)
 def test_repair_is_explicit_bounded_and_preserves_preview(self):
  with patch.object(config,'IMAGE_LIMIT',14):
   i,t,o=self.full();old=engine.load(i,t);n=len(self.calls)
   with self.assertRaises(ValueError):engine.repair(i,t,{'pages':['cover'],'review_digest':o['review_digest'],'confirm_api_calls':True})
   with self.assertRaises(ValueError):engine.repair(i,t,{'pages':['page02'],'review_digest':o['review_digest']})
   q=engine.repair(i,t,{'pages':['page02'],'review_digest':o['review_digest'],'confirm_api_calls':True});self.assertEqual(q['state'],'BUILD_FAILED');self.assertEqual(len(self.calls),n)
   with self.assertRaises(PermissionError):engine.get_asset(i,t,'book')
   with patch('providers.requests.post',self.post):q=engine.build(i,t,{'build':True,'confirm_api_calls':True})
   self.assertEqual(len(self.calls),n+1);self.assertNotEqual(q['review_digest'],o['review_digest']);new=engine.load(i,t)
   for k in ('master','angle','cover','page01','page03'):self.assertEqual(old['assets'][k],new['assets'][k])
   self.assertNotEqual(old['assets']['page02']['sha256'],new['assets']['page02']['sha256'])
if __name__=='__main__':unittest.main()
