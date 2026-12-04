import base64, io, json, tempfile, unittest, types, sys
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import config,engine,providers

P={'mode':'FREE_CLOUD','nickname':'НууцНэр','age':6,'theme':'НууцСэдэв','theme_code':'space','outfit':'Шар алчуур','consent':True,'external_consent':True,'adult_operator':True,'synthetic_only':True}
class Resp:
    def __init__(self,d=None,status=200):self.d=d;self.status_code=status
    def json(self):return self.d

class FreeProviders(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=patch.object(config,'DATA',Path(self.tmp.name));self.data.start();engine.init()
        self.cfg=patch.multiple(config,LIVE=True,FREE_CONFIRMED=True,CF_ACCOUNT='a'*32,CF_TOKEN='not-real',GEMINI_KEY='not-real',CLOUD_REAL_PHOTOS=False,IMAGE_LIMIT=12,TEXT_LIMIT=1);self.cfg.start()
        self.calls=[];self.raw=providers.fixture_art('scene',0)
    def tearDown(self):self.cfg.stop();self.data.stop();self.tmp.cleanup();providers._LOCAL_CACHE.clear()
    def order(self,**kwargs):
        o=engine.new(P|kwargs);return o['id'],o['token']
    def preview(self):
        i,t=self.order();engine.upload(i,t,{'fixture':True});p=engine.prepare(i,t,{'confirm_api_calls':True});return i,t,p
    def mock(self,url,**kwargs):
        self.calls.append((url,kwargs))
        if 'googleapis.com' in url:
            plan=providers.FixtureProvider().plan({'nickname':'БААТАР','theme':'space'})
            return Resp({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(plan,ensure_ascii=False)}]}}]})
        return Resp({'success':True,'result':{'image':base64.b64encode(self.raw).decode()}})
    def test_paid_mode_removed(self):
        with self.assertRaises(ValueError):self.order(mode='LIVE_OPENAI')
    def test_free_attestation_required(self):
        with patch.object(config,'FREE_CONFIRMED',False):
            with self.assertRaises(ValueError):self.order()
    def test_adult_and_cloud_consent_required(self):
        for key in ('adult_operator','external_consent','synthetic_only'):
            with self.assertRaises(ValueError):self.order(**{key:False})
    def test_synthetic_upload_attestation(self):
        i,t=self.order();raw=base64.b64encode(self.raw).decode()
        with self.assertRaises(ValueError):engine.upload(i,t,{'data':raw})
        with self.assertRaises(ValueError):engine.upload(i,t,{'data':raw,'synthetic_confirmed':True})
        self.assertEqual(engine.load(i,t)['photo_count'],0)
        # Verify the retained legacy attestation check without changing release config.
        with patch.object(config,'DESCRIPTION_ONLY',False):
            with self.assertRaises(ValueError):engine.upload(i,t,{'data':raw})
            self.assertEqual(engine.upload(i,t,{'data':raw,'synthetic_confirmed':True})['photo_count'],1)
        with self.assertRaises(ValueError):engine.generation_guard(engine.load(i,t))
    def test_free_cloud_end_to_end_payload_and_provenance(self):
        with patch('providers.requests.post',self.mock):
            i,t,p=self.preview();self.assertEqual(p['cost_attempts'],{'image':4,'text':1})
            self.assertIn(P['nickname'],p['title']);o=engine.load(i,t)
            self.assertEqual(o['plan']['pages'][0]['text'].find('БААТАР'),-1)
            engine.approve(i,t,{'revision':1,'approve':True,'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}});p=engine.build(i,t,{'build':True,'confirm_api_calls':True});o=engine.load(i,t)
        self.assertEqual(p['state'],'BOOK_REVIEW');self.assertEqual(p['cost_attempts'],{'image':12,'text':1});self.assertEqual(len(self.calls),13)
        text=self.calls[0][1]['json'];encoded=json.dumps(text,ensure_ascii=False)
        self.assertNotIn(P['nickname'],encoded);self.assertNotIn(P['theme'],encoded);self.assertNotIn(P['outfit'],encoded);self.assertIn('space adventure',encoded)
        self.assertIn('responseJsonSchema',text['generationConfig']);self.assertNotIn('tools',text)
        master=o['assets']['master']['sha256'];self.assertEqual(o['assets']['master']['reference_sha256'],[engine.digest((engine.root(o)/'photo-1.png').read_bytes())])
        angle=o['assets']['angle']['sha256'];self.assertEqual(o['assets']['angle']['reference_sha256'],[master])
        for k in ['cover']+[f'page{i:02d}' for i in range(1,10)]:self.assertEqual(o['assets'][k]['reference_sha256'],[master,angle])
        sent=[call[1]['files']['input_image_0'][1] for call in self.calls[3:]];self.assertTrue(all(b==sent[0] for b in sent))
        for url,kw in self.calls[1:]:
            self.assertTrue(url.endswith(config.CF_MODEL));self.assertEqual(kw['data']['width'],'1024');self.assertFalse(kw['allow_redirects']);self.assertNotIn(P['nickname'],kw['data']['prompt'])
            for f in kw['files'].values():
                with Image.open(io.BytesIO(f[1])) as im:self.assertLess(max(im.size),512)
        self.assertTrue(engine.get_asset(i,t,'book').startswith(b'%PDF'))
    def test_quota_latch_survives_restart_and_blocks_new_orders(self):
        def deny(url,**kwargs):self.calls.append(url);return Resp(status=429)
        with patch('providers.requests.post',deny):
            i,t=self.order();engine.upload(i,t,{'fixture':True})
            with self.assertRaises(RuntimeError):engine.prepare(i,t,{'confirm_api_calls':True})
            engine.init()
            with self.assertRaises(ValueError):engine.prepare(i,t,{'confirm_api_calls':True})
            with self.assertRaises(ValueError):self.order()
            engine.erase(i,t)
            with self.assertRaises(ValueError):self.order()
        self.assertEqual(len(self.calls),1)
    def test_image_billing_failure_stops_before_next_image(self):
        def deny(url,**kwargs):
            if 'googleapis' in url:return self.mock(url,**kwargs)
            self.calls.append((url,kwargs));return Resp(status=402)
        with patch('providers.requests.post',deny):
            i,t=self.order();engine.upload(i,t,{'fixture':True})
            with self.assertRaises(RuntimeError):engine.prepare(i,t,{'confirm_api_calls':True})
            self.assertEqual(len(self.calls),2)
            self.assertEqual(engine.load(i,t)['cost_attempts'],{'image':1,'text':1})
    def test_private_flux_checks_quota_before_each_image_and_keeps_local_margin(self):
        usage = {'data': {'viewer': {'accounts': [{'today': [{'sum': {'totalNeurons': 4760}}]}]}}}
        calls = []

        def post(url, **kwargs):
            if url.endswith('/graphql'):
                calls.append('usage')
                return Resp(usage)
            calls.append('image')
            return Resp({'success': True, 'result': {'image': base64.b64encode(self.raw).decode()}})

        with patch.multiple(config, PRIVATE_FLUX_PILOT=True, IMAGE_LIMIT=20), patch('providers.requests.post', post):
            order_id, token = self.order(mode='FREE_CF_BOOK')
            order = engine.load(order_id, token)
            provider = providers.FreeCloudProvider(
                lambda kind: engine.reserve(order, kind), engine.stop_cloud, mode='FREE_CF_BOOK')
            self.assertEqual(provider.generate('a fictional child'), self.raw)
            self.assertEqual(provider.last_request_meta['quota']['account_neurons_today'], 4760)
            with self.assertRaisesRegex(ValueError, 'quota insufficient'):
                provider.generate('same fictional child')
            usage['errors'] = [{'message': 'Analytics unavailable'}]
            with self.assertRaisesRegex(ValueError, 'quota unavailable'):
                provider.generate('same fictional child')
            self.assertEqual(engine.load(order_id, token)['cost_attempts']['image'], 1)
        self.assertEqual(calls, ['usage', 'image', 'usage', 'usage'])
    def test_global_cap_persists_after_deletion(self):
        with patch('providers.requests.post',self.mock),patch.object(config,'IMAGE_LIMIT',4):
            i,t,p=self.preview();engine.approve(i,t,{'revision':1,'approve':True,'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}})
            with self.assertRaises(ValueError):engine.build(i,t,{'build':True,'confirm_api_calls':True})
            engine.erase(i,t);j,u=self.order();engine.upload(j,u,{'fixture':True})
            with self.assertRaises(ValueError):engine.prepare(j,u,{'confirm_api_calls':True})
        self.assertEqual(len(self.calls),5)
    def test_no_automatic_fallback_on_transport_error(self):
        def fail(*a,**k):self.calls.append(1);raise providers.requests.Timeout()
        with patch('providers.requests.post',fail):
            i,t=self.order();engine.upload(i,t,{'fixture':True})
            with self.assertRaises(RuntimeError):engine.prepare(i,t,{'confirm_api_calls':True})
            self.assertEqual(len(self.calls),1);self.assertFalse(engine.load(i,t)['assets'])
    def test_local_modes_not_available_without_weights(self):
        with patch.object(config,'LOCAL_PATHS',{'LOCAL_QWEN':'','LOCAL_FLUX':''}):
            for mode in ('LOCAL_QWEN','LOCAL_FLUX'):
                with self.assertRaises(ValueError):self.order(mode=mode)
    def test_local_model_dispatch_offline_mock(self):
        calls=[]
        class Pipe:
            @classmethod
            def from_pretrained(cls,path,**kw):calls.append(('load',cls.__name__,kw));return cls()
            def enable_model_cpu_offload(self):pass
            def __call__(self,**kw):calls.append(('infer',type(self).__name__,kw));return types.SimpleNamespace(images=[Image.new('RGB',(1024,1024),'white')])
        Q=type('QwenImageEditPlusPipeline',(Pipe,),{});F=type('Flux2KleinPipeline',(Pipe,),{})
        class Gen:
            def __init__(self,**kw):pass
            def manual_seed(self,x):return self
        import contextlib
        torch=types.SimpleNamespace(bfloat16='bf16',cuda=types.SimpleNamespace(empty_cache=lambda:None),Generator=Gen,inference_mode=contextlib.nullcontext)
        modules={'torch':torch,'diffusers':types.SimpleNamespace(QwenImageEditPlusPipeline=Q,Flux2KleinPipeline=F)}
        path=Path(self.tmp.name)/'ref.png';path.write_bytes(self.raw);attempts=[]
        with patch.dict(sys.modules,modules),patch.object(config,'local_ready',lambda m:True),patch.object(config,'LOCAL_PATHS',{'LOCAL_QWEN':str(path.parent),'LOCAL_FLUX':str(path.parent)}),patch('providers.requests.post',side_effect=AssertionError('Network not permitted')):
            for mode in ('LOCAL_QWEN','LOCAL_FLUX'):
                prov=providers.LocalProvider(mode,attempts.append);self.assertEqual(len(prov.plan(P)['pages']),9);self.assertTrue(prov.edit([path],'test').startswith(b'\x89PNG'))
        self.assertEqual(attempts,['image','image']);self.assertEqual(calls[0][1],'QwenImageEditPlusPipeline');self.assertEqual(calls[2][1],'Flux2KleinPipeline');self.assertTrue(calls[0][2]['local_files_only']);self.assertTrue(calls[2][2]['local_files_only']);self.assertEqual(calls[1][2]['num_inference_steps'],40);self.assertEqual(calls[3][2]['num_inference_steps'],4)
    def test_explicit_generation_confirmation(self):
        i,t=self.order();engine.upload(i,t,{'fixture':True})
        with self.assertRaises(ValueError):engine.prepare(i,t,{})
        self.assertEqual(engine.load(i,t)['cost_attempts'],{'image':0,'text':0})

if __name__=='__main__':unittest.main()
