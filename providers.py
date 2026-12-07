import base64, io, json, os, hashlib, math, time
from pathlib import Path
import requests
from PIL import Image, ImageDraw
import config

def reference_png(path):
    """Exact existing reference wire transform, also used by offline sheet QA."""
    with Image.open(path) as im:
        im=im.convert('RGB');im.thumbnail((511,511),Image.Resampling.LANCZOS)
        data=io.BytesIO();im.save(data,'PNG');return data.getvalue()

def reference_capability(mode):
    """Adapter capability receipt, never a live inference/quality claim."""
    if mode=='LOCAL_FLUX' and config.comfy_requested():
        ready=config.local_ready(mode)
        return {'model': config.model_identity(mode)[0] if ready else 'UNKNOWN',
                'reference_support': 'DOCUMENTED_AND_ADAPTER_CHECKED' if ready else 'UNKNOWN',
                'max_references': 2 if ready else 0,
                'transport': 'Local ComfyUI API, existing 511px PNG wire transform',
                'reference_max_edge': 511 if ready else None,
                'masked_edit_support': 'NOT_IMPLEMENTED_IN_ADAPTER',
                'live_probe': 'NOT_RUN_LOCAL_GPU',
                'documentation': 'https://github.com/Comfy-Org/ComfyUI/tree/master/script_examples'}
    cloud = mode in config.CLOUD_MODES and config.CF_MODEL == '@cf/black-forest-labs/flux-2-klein-4b'
    return {'model': config.model_identity(mode)[0] if mode in config.MODES else 'UNKNOWN',
            'reference_support': 'DOCUMENTED_AND_ADAPTER_CHECKED' if cloud else 'UNKNOWN',
            'max_references': 4 if cloud else 0, 'transport': 'multipart input_image_0..3' if cloud else 'UNKNOWN',
            'reference_max_edge': 511 if cloud else None,
            'masked_edit_support': 'NOT_IMPLEMENTED_IN_ADAPTER', 'live_probe': 'NOT_RUN_ZERO_CALL_POLICY',
            'documentation': 'https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/' if cloud else None}

# Synthetic, non-AI visual fixture; never presented as child likeness.
def fixture_art(kind, variant=0):
    im=Image.new('RGB',(1024,1024),'#f9eddb'); d=ImageDraw.Draw(im)
    palettes=[('#dceae6','#73998d','#deaf72'),('#e2e4f4','#9287be','#e5b374'),('#e9e9c9','#85aa80','#efbc6f'),('#daeaf0','#6991b0','#e5a17c')]
    sky, hill, accent=palettes[variant%4]
    d.rectangle((0,0,1024,1024),fill=sky)
    d.ellipse((735,80,915,260),fill='#fff1bd')
    if kind!='master':
        d.ellipse((-350,470,880,1380),fill=hill); d.ellipse((420,510,1500,1360),fill='#86ad9f')
        for x,y in [(90,410),(885,385),(770,520)]:
            d.rounded_rectangle((x-12,y,x+15,y+290),radius=10,fill='#9c755b')
            d.ellipse((x-100,y-115,x+110,y+110),fill='#507d70'); d.ellipse((x-80,y-160,x+90,y+20),fill='#73988a')
        for x,y in [(118,850),(820,890),(230,950),(720,760)]:
            d.ellipse((x-15,y-15,x+15,y+15),fill='#f7de9e')
    x=512 if kind=='master' else [460,380,550,500][variant%4]
    y=420 if kind=='master' else 480
    # consistent original character: round cheeks, dark bob, teal coat, golden scarf
    d.rounded_rectangle((x-95,y+160,x-18,y+365),radius=30,fill='#344c65'); d.rounded_rectangle((x+18,y+160,x+95,y+365),radius=30,fill='#344c65')
    d.rounded_rectangle((x-133,y+80,x+133,y+258),radius=50,fill='#287d85')
    d.rounded_rectangle((x-160,y+105,x-105,y+230),radius=26,fill='#287d85'); d.rounded_rectangle((x+105,y+105,x+160,y+230),radius=26,fill='#287d85')
    d.ellipse((x-157,y-180,x+157,y+118),fill='#493a36')
    d.ellipse((x-126,y-125,x+126,y+108),fill='#f1c29e')
    d.pieslice((x-135,y-175,x+135,y+75),180,360,fill='#493a36')
    for a in (-45,45): d.ellipse((x+a-10,y-9,x+a+10,y+11),fill='#45352f')
    for a in (-75,75): d.ellipse((x+a-16,y+25,x+a+16,y+45),fill='#e9a18c')
    d.arc((x-32,y+12,x+32,y+65),5,175,fill='#945748',width=5)
    d.rounded_rectangle((x-105,y+89,x+105,y+130),radius=20,fill='#f1bd50'); d.rounded_rectangle((x+54,y+109,x+96,y+211),radius=14,fill='#f1bd50')
    if kind!='master':
        rx=x+220; ry=y+285
        d.ellipse((rx-45,ry-20,rx+45,ry+75),fill='#fff5e7'); d.ellipse((rx-31,ry-98,rx-6,ry-10),fill='#fff5e7'); d.ellipse((rx+8,ry-98,rx+33,ry-10),fill='#fff5e7'); d.ellipse((rx-10,ry+4,rx+4,ry+18),fill='#493a36')
        d.ellipse((rx-7,ry-120,rx+7,ry-106),fill=accent)
    b=io.BytesIO(); im.save(b,'PNG'); return b.getvalue()

class FixtureProvider:
    mode='DEMO_FIXTURE'
    def plan(self,p):
        n=p['nickname']; topic=p['theme']
        texts=[f'{n} нэгэн өглөө цонхоор хараад, шинэ адал явдалд гарахаар шийдлээ.',f'Зам дээр нэг бяцхан туулай гунигтай сууж байв. {n} дэргэд нь очлоо.',f'Туулай гэрэлт чулуугаа гээжээ. {n} найздаа туслахаар шийдэв.',f'Тэд цэцэгтэй нугаар хамтдаа алхаж, жижигхэн гүүрэнд хүрлээ.',f'{n} гүүрийг болгоомжтой ажиглаад аюулгүй зам олов.',f'Модны цаана дулаахан гэрэл гялсхийв. Туулай баярлан дэвхцэв.',f'Тэд чулууг олж, хамтдаа инээмсэглэв. Туслах ямар сайхан юм бэ!',f'Найзууд гэрийн зүг алхаж, өнөөдрийн аяллаа дурслаа.',f'{n} орой нь гэр бүлдээ аяллаа ярьж өглөө. Маргааш бас сайхан өдөр болно.']
        return {'title':f'{n} ба гэрэлт чулуу','cover_scene':f'Friendly magical forest adventure, theme: {topic}','pages':[{'text':t,'scene':f'Gentle original storybook scene {i+1}'} for i,t in enumerate(texts)]}
    def edit(self,refs,prompt):
        kind='master' if 'MASTER PORTRAIT' in prompt else 'scene'
        import hashlib
        variant=int(hashlib.sha256(prompt.encode()).hexdigest()[:4],16)
        return fixture_art(kind,variant)

class ProviderStop(RuntimeError):
    """Stop after remote quota, billing, auth, rejection, or unknown outcome."""

# Fixed public generic themes only. No customer-supplied text, photo, name, age,
# or feedback is sent to the unpaid Gemini service. Personalization is local.
THEMES={'forest':'enchanted forest and kindness','space':'space adventure and friendship','animals':'helping animals','school':'first day of school and courage','mongolia':'Mongolian countryside and cooperation'}
STORY_SCHEMA={'type':'object','properties':{'title':{'type':'string'},'cover_scene':{'type':'string'},'pages':{'type':'array','minItems':9,'maxItems':9,'items':{'type':'object','properties':{'text':{'type':'string'},'scene':{'type':'string'}},'required':['text','scene']}}},'required':['title','cover_scene','pages']}

def call_remote(post,url,headers,kind,reserve,stop,receipt=None,**kwargs):
    quota=reserve(kind)
    if receipt is not None and quota is not None:
        receipt['quota']=quota
    started=time.monotonic()
    try:
        r=post(url,headers=headers,timeout=(15,180),allow_redirects=False,**kwargs)
        if receipt is not None:
            h=getattr(r,'headers',{}) or {};rid=h.get('x-request-id') or h.get('cf-ray')
            receipt.update(http_status=r.status_code,request_id=str(rid)[:128] if rid else None,elapsed_ms=round((time.monotonic()-started)*1000))
        if r.status_code!=200:
            stop(kind, f'HTTP {r.status_code}')
            raise ProviderStop(f'{kind} HTTP {r.status_code}: stopped; no retry or paid fallback.')
        data=r.json()
        if not isinstance(data,dict):raise ValueError('Invalid JSON')
        return data
    except (requests.RequestException,ValueError):
        stop(kind,'transport_or_response_unknown')
        raise ProviderStop(f'{kind}: unknown outcome; stopped; no automatic retry.') from None
    finally:
        if receipt is not None:
            receipt['elapsed_ms']=round((time.monotonic()-started)*1000)

def flux_image_neurons(reference_count):
    # Four output tiles at 1024×1024 and at most one tile per resized reference.
    return round(4 * 26.05 + reference_count * 5.37, 2)


class FreeCloudProvider:
    mode='FREE_CLOUD'
    def __init__(self,reserve,stop,post=None,mode='FREE_CLOUD'):
        self.mode=mode
        if not config.cloud_ready(mode):raise ValueError('Free plan confirmation and both API keys required')
        self.reserve,self.stop,self.post=reserve,stop,post or requests.post
    def plan(self,profile):
        if self.mode=='FREE_CLOUD_TEMPLATE':return template_plan(profile)
        if self.mode=='FREE_CF_BOOK':raise ValueError('Use the evidence-linked draft workflow')
        theme=THEMES.get(profile.get('theme_code'),'forest')
        prompt=('Write an original fictional picture book in Mongolian Cyrillic for ages 4-7, theme: '+theme+'. Use the literal Mongolian placeholder БААТАР as the hero name in the title and all hero mentions. No real people, no personal details. Exactly 9 narrative pages plus a cover. Title <= 45 chars, page text <= 160 chars, 1-3 short sentences. English scene descriptions <= 300 chars, no written words in images, warm child-safe original watercolor art, beginning, problem, kind resolution, happy ending. Return the requested JSON structure.')
        data=call_remote(self.post,'https://generativelanguage.googleapis.com/v1beta/models/'+config.GEMINI_MODEL+':generateContent',{'x-goog-api-key':config.GEMINI_KEY,'Content-Type':'application/json'},'text',self.reserve,self.stop,json={'contents':[{'role':'user','parts':[{'text':prompt}]}],'generationConfig':{'responseMimeType':'application/json','responseJsonSchema':STORY_SCHEMA,'maxOutputTokens':3500}})
        try:
            c=data['candidates'][0]
            if c.get('finishReason')!='STOP':raise ValueError('Incomplete or blocked')
            p=json.loads(''.join(x['text'] for x in c['content']['parts'] if 'text' in x and not x.get('thought')))
            if not isinstance(p,dict) or len(p['pages'])!=9:raise ValueError('Bad story')
            # Replace placeholder only in visible narrative, never in scene prompts.
            nick=profile['nickname'];p['title']=p['title'].replace('БААТАР',nick)
            for page in p['pages']:page['text']=page['text'].replace('БААТАР',nick)
            return p
        except (KeyError,IndexError,TypeError,ValueError,AttributeError):
            self.stop('text','invalid_or_blocked_story');raise ProviderStop('Gemini story invalid or blocked; stopped.') from None
    def generate(self,prompt):
        """Generate an original image without injecting a fixture as identity."""
        return self._image([],prompt)

    def edit(self,references,prompt):
        if not 1<=len(references)<=4:raise ValueError('Reference image count')
        return self._image(references,prompt)

    def _image(self,references,prompt):
        self.last_request_meta=None
        files={}
        for i,p in enumerate(references):
            files[f'input_image_{i}']=(f'ref{i}.png',reference_png(p),'image/png')
        self.last_request_meta={'wire_reference_sha256':[hashlib.sha256(f[1]).hexdigest() for f in files.values()],'width':1024,'height':1024,'http_status':None,'request_id':None,'elapsed_ms':None,'usage':None,
                                'estimated_neurons':flux_image_neurons(len(references))}
        fields={'prompt':prompt,'width':'1024','height':'1024'}
        # requests uses URL encoding when no files are attached. FLUX requires
        # multipart even for an original image without a reference.
        payload={'files':files,'data':fields} if files else {'files':{key:(None,value) for key,value in fields.items()}}
        data=call_remote(self.post,'https://api.cloudflare.com/client/v4/accounts/'+config.CF_ACCOUNT+'/ai/run/'+config.CF_MODEL,{'Authorization':'Bearer '+config.CF_TOKEN},'image',self.reserve,self.stop,receipt=self.last_request_meta,**payload)
        try:
            result=data.get('result')
            usage=result.get('usage') if isinstance(result,dict) else None
            neurons=usage.get('neurons') if isinstance(usage,dict) else None
            if type(neurons) in (int,float) and 0<=neurons<=1e9 and math.isfinite(neurons):
                self.last_request_meta['usage']={'neurons':neurons}
            if data.get('success') is not True:raise ValueError('Failed')
            raw=base64.b64decode(result['image'],validate=True)
            if not 0<len(raw)<=25*1024*1024:raise ValueError('Invalid size')
            return raw
        except (KeyError,TypeError,ValueError):
            self.stop('image','invalid_or_blocked_image');raise ProviderStop('Cloudflare image invalid or blocked; stopped.') from None

# Offline local pipelines. Model files must be installed by the owner before use.
# No remote model fetch, no hosted API fallback, no auto-install.
def template_plan(profile):
    # Explicit template story mode; not AI text. Use real scene descriptions.
    p=FixtureProvider().plan(profile)
    p['cover_scene']='A child and a white rabbit in a sunny woodland, warm hopeful book cover composition'
    scenes=['Child by the window in morning sunlight, ready for adventure','Child discovers a sad small white rabbit on a forest path','Child kneels by rabbit, listening and deciding to help find a glowing stone','Child and rabbit walk through a flower meadow to a little wooden bridge','Child examines the bridge from a safe dry path and finds a safe way across','Child and rabbit see a golden glow behind a tree','Child and rabbit celebrate finding a golden glowing pebble','Child and rabbit walk home along a sunset meadow path','Child tells family about the adventure in a cozy living room, happy ending']
    for page,scene in zip(p['pages'],scenes):page['scene']=scene
    return p

_LOCAL_CACHE={}
class LocalProvider:
    def __init__(self,mode,reserve):
        if mode not in config.LOCAL_PATHS or not config.local_ready(mode):raise ValueError('Local CUDA/BF16 runtime and preinstalled model required')
        self.mode,self.reserve=mode,reserve
    def plan(self,profile):return template_plan(profile)
    def edit(self,references,prompt):
        if not 1<=len(references)<=4:raise ValueError('Reference image count')
        self.reserve('image')
        try:
            os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
            import torch
            import diffusers
            path=str(Path(config.LOCAL_PATHS[self.mode]).resolve())
            key=(self.mode,path)
            if key not in _LOCAL_CACHE:
                # Release any other model; do not keep both large models resident.
                _LOCAL_CACHE.clear();torch.cuda.empty_cache()
                cls=diffusers.QwenImageEditPlusPipeline if self.mode=='LOCAL_QWEN' else diffusers.Flux2KleinPipeline
                pipe=cls.from_pretrained(path,torch_dtype=torch.bfloat16,local_files_only=True,use_safetensors=True)
                pipe.enable_model_cpu_offload();_LOCAL_CACHE[key]=pipe
            pipe=_LOCAL_CACHE[key];images=[]
            for p in references:
                with Image.open(p) as im:
                    image=im.convert('RGB');image.thumbnail((1024,1024));images.append(image)
            seed=int(hashlib.sha256(prompt.encode()).hexdigest()[:8],16)
            kwargs={'image':images,'prompt':prompt,'generator':torch.Generator(device='cuda').manual_seed(seed),'num_images_per_prompt':1,'width':1024,'height':1024}
            if self.mode=='LOCAL_QWEN':kwargs.update(num_inference_steps=40,true_cfg_scale=4.0,guidance_scale=1.0,negative_prompt=' ')
            else:kwargs.update(num_inference_steps=4,guidance_scale=1.0)
            with torch.inference_mode():im=pipe(**kwargs).images[0]
            b=io.BytesIO();im.save(b,'PNG');return b.getvalue()
        except Exception:
            raise RuntimeError('Local inference failed; check model version, CUDA memory and installed dependencies. No network fallback.') from None
