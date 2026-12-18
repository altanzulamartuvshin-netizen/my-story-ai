"""Private photo story integration with fictional drawings and mocked AI responses."""
import copy
import io
import json
import os
import tempfile
import threading
import requests
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from pypdfium2 import PdfDocument
import config
import engine
import private_photo_cast as pc
import private_photo_story as ps
import studio
ORIGINAL_LOCAL_TEXT=ps.local_text


def drawing(n):
    im=Image.new('RGB',(512,512),(230,220,195));d=ImageDraw.Draw(im)
    d.ellipse((80,50,430,380),fill=(180,130,95),outline='black',width=8)
    for x in (165,330):d.ellipse((x,160,x+30,190),fill='black')
    d.arc((185,215,325,300),0,180,fill='black',width=8)
    d.rectangle((120,380,400,510),fill=((20+n*5)%256,70,145))
    b=io.BytesIO();im.save(b,'PNG');return b.getvalue()


TEXTS=[
    'Цэцэг өглөө тоглоомын буландаа очив.',
    'Тэр улаан бөмбөгөөр тоглохыг хүсэв.',
    'Бөмбөг өндөр тавиур дээр байлаа.',
    'Цэцэг чанга дуудахад ээж нь юу хүссэнийг ойлгосонгүй.',
    'Ээж нь “Юу хэрэгтэйгээ хэлбэл би ойлгоно” гэв.',
    'Цэцэг “Ээж ээ, бөмбөг аваад өгөөч” гэж гуйв.',
    'Ээж нь хүссэнийг нь ойлгоод бөмбөгийг авч өгөв.',
    'Дараа нь Цэцэг ус хүсэхдээ үгээр хэлж сураад баярлав.',
    'Цэцэг ээжтэйгээ тоглож, хүссэнээ хэлэхэд ойлголцдогоо мэдэв.',
]
ACTIONS=[
    'Morning light, girl walks toward a toy corner.',
    'Girl notices red ball on a shelf.',
    'Girl reaches toward high shelf safely with feet on floor.',
    'Girl looks upset; mother kneels nearby and listens.',
    'Mother gently shows how to ask with words; girl listens.',
    'Girl faces mother and points to the ball with open hand.',
    'Mother gives ball to girl, both relieved.',
    'Girl points at a glass of water and asks calmly.',
    'Girl and mother roll red ball to each other, warm settled ending.',
]
IDEA='Хүүхэд хүссэн зүйлээ чанга дуудахын оронд үгээр хэлбэл бусад хүн ойлгож, тусалж чадна гэдгийг бүрэн үлгэрээр харуул.'
REQS=['Хүссэн зүйлээ үгээр хэлэхэд яагаад ойлгож байгааг харуулах.','Өөр нөхцөлд өөрөө хэрэглэх, тайван төгсөх.']


def make_plan(cast,hero,companion,*,tokens=True):
    key='token' if tokens else 'id'
    ids={x['id']:x[key] for x in cast}
    return {'title':'Ойлголцлын бөмбөг','cover':{'action':'Girl holds a red ball beside mother.','character_ids':[ids[hero],ids[companion]]},
        'pages':[{'number':i,'beat':beat,'text':t,'action':action,
                  'character_ids':[ids[hero],ids[companion]] if i in (4,5,6,7,9) else [ids[hero]]}
                 for i,(beat,t,action) in enumerate(zip(ps.BEATS[9],TEXTS,ACTIONS),1)]}


def make_audit(plan,spec):
    pages=plan['pages'];ev=lambda *ns:[{'page':n,'quote':pages[n-1]['text']} for n in ns]
    item=lambda *ns:{'pass':True,'reason':'Зохиолд тухайн санаа, үйлдэл тодорхой гарсан.', 'evidence':ev(*ns)}
    index={p['beat']:p['number'] for p in pages};insight=index['insight'];response=index['response'];transfer=index['transfer'];end=index['ending']
    return {'criteria':{k:item(insight,response) if k=='cause_and_effect' else item(end) if k=='complete_ending' else item(1,end) for k in ps.CRITERIA},
            'requirements':{r['id']:item(insight,response) if r['id']=='R1' else item(transfer,end) for r in spec['requirements']}}


class PhotoStoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch.multiple(config,DATA=Path(self.tmp.name)/'data',PRIVATE_PHOTO_STORAGE_CONFIRMED=True,LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED=True,IMAGE_LIMIT=40,TEXT_LIMIT=5,DESCRIPTION_ONLY=True);p.start();self.addCleanup(p.stop)
        p=patch.dict(os.environ,{'STORY_PRIVATE_CAST_LOCAL_CONFIRMED':'1','STORY_PRIVATE_STORY_TEXT_CONFIRMED':'1','STORY_PREVIEW':'0','STORY_CODESPACE_PILOT':'0','CODESPACES':'false','STORY_BIND':'127.0.0.1'});p.start();self.addCleanup(p.stop)
        studio.init();self.u={'id':studio.create_user('story_owner','test-password-owner'),'role':'customer'}
        self.other={'id':studio.create_user('story_other','test-password-other'),'role':'customer'}
        self.pid=self.call(pc.create,self.u,{'label':'QA story','local_consent':True})['id']
        self.render_calls=[];self.text_calls=[]
        p=patch.object(pc,'local_render',side_effect=self.fake_render);p.start();self.addCleanup(p.stop)
        self.hero=self.add('Цэцэг','girl',0);self.mother=self.add('Ээж','mother',1)
        with studio.db() as c:self.cast=ps.current_cast(c,self.u,self.pid)
        self.body={'idea':IDEA,'requirements':REQS,'age':3,'page_count':9,'hero_id':self.hero,
                   'confirm_all_cast':True,'confirm_local_text':True,'replace_revision':None}
        self.plan=make_plan(self.cast,self.hero,self.mother)
        self.audit_override=None;self.repair_response=None
        p=patch.object(ps,'local_text',side_effect=self.fake_text);self.text_mock=p.start();self.addCleanup(p.stop)

    def call(self,fn,*args):
        with studio.db() as c:return fn(c,*args)

    def fake_render(self,pid,images,prompt):
        self.render_calls.append((list(images),prompt));return drawing(10+len(self.render_calls))

    def add(self,label,role,n):
        cid=self.call(pc.add_person,self.u,self.pid,{'label':label,'role':role,'authorized':True,'single_subject':True})['id']
        self.call(pc.upload,self.u,self.pid,cid,drawing(n),True)
        r=self.call(pc.generate_master,self.u,self.pid,cid,{'confirm_local_render':True})
        self.call(pc.approve_master,self.u,self.pid,cid,{'sha256':r['sha256'],'matches_photo':True,'only_this_subject':True,'safe':True})
        return cid

    def fake_text(self,revision,messages,schema):
        self.text_calls.append(messages)
        data=json.loads(messages[-1]['content'])
        if 'ordered_beats' in data:response=copy.deepcopy(self.plan)
        elif 'previous_manuscript' in data:response=copy.deepcopy(self.repair_response)
        else:response=copy.deepcopy(self.audit_override) if self.audit_override is not None else make_audit(data['manuscript'],data['intake'])
        return response,{'model':'mock-local','response_sha256':pc.hash_json(response)}

    def gen(self):return self.call(ps.generate,self.u,self.pid,self.body)
    def binding(self,d):return {'revision':d['revision'],'plan_sha256':d['plan_sha256']}
    def review(self,d):return self.call(ps.review,self.u,self.pid,self.binding(d)|{'confirm_local_text':True})
    def approve(self,d):return self.call(ps.approve,self.u,self.pid,self.binding(d)|{'audit_sha256':d['audit_sha256'],'idea_complete':True,'cause_clear':True,'ending_complete':True,'cast_correct':True,'safe':True})
    def approved(self):return self.approve(self.review(self.gen()))
    def art(self,d,i):
        r=self.call(ps.generate_art,self.u,self.pid,i,self.binding(d)|{'confirm_local_render':True})
        self.call(ps.approve_art,self.u,self.pid,i,self.binding(d)|{'sha256':r['sha256'],'matches_text':True,'all_selected_match':True,'no_extra_people_or_pets':True,'safe':True})
        return r

    def test_full_idea_to_reviewed_illustrated_pdf(self):
        d=self.gen();self.assertEqual(d['intake']['idea'],IDEA);self.assertEqual([x['text'] for x in d['intake']['requirements']],REQS)
        payload=json.loads(self.text_calls[0][-1]['content'])
        self.assertEqual(payload['parent']['idea'],IDEA)
        self.assertEqual(payload['parent']['requirements'],d['intake']['requirements'])
        self.assertEqual(len(d['plan']['pages']),9)
        with self.assertRaises(ValueError):self.art(d,0)
        r=self.review(d);self.assertTrue(r['audit_pass'])
        self.assertEqual(json.loads(self.text_calls[-1][-1]['content'])['manuscript'],d['plan'])
        a=self.approve(r);self.assertTrue(a['approved'])
        for i in range(9):self.art(a,i)
        with self.assertRaises(ValueError):self.call(ps.pdf,self.u,self.pid)
        self.art(a,9)
        v=self.call(ps.view,self.u,self.pid);self.assertTrue(v['book_ready'])
        self.assertEqual(len(v['art']),10)
        # Story-specific exact scene/master mapping (cover + 9 pages).
        self.assertEqual(len(self.render_calls),12)
        with studio.db() as c:
            for i,(images,prompt) in enumerate(self.render_calls[2:]):
                p=ps.page_data(a,i)
                expected=[pc.image(c,self.u,self.pid,'master',cid) for cid in p['character_ids']]
                self.assertEqual(images,expected)
                self.assertIn(p['text'],prompt)
        pdf=self.call(ps.pdf,self.u,self.pid)
        doc=PdfDocument(pdf);self.assertEqual(len(doc),10)
        for i,caption in enumerate([a['plan']['title']]+TEXTS):
            pg=doc[i];tp=pg.get_textpage();txt=' '.join(tp.get_text_range().split());tp.close();pg.close()
            self.assertIn(caption,txt)
        doc.close()
        with self.assertRaises(PermissionError):self.call(ps.pdf,self.other,self.pid)

    def test_13_page_book_and_project_cleanup(self):
        self.body['page_count']=12
        by_beat={p['beat']:p for p in self.plan['pages']}
        hero=next(x['token'] for x in self.cast if x['id']==self.hero)
        new={'feeling':('Цэцэг өөрийнхөө бухимдлыг анзаарав.','Girl pauses and breathes slowly.'),
             'new_challenge':('Тоглож байгаад Цэцэг цангав.','Girl stops and reaches for her cup.'),
             'resolution':('Цэцэг сэтгэл хангалуун инээмсэглэв.','Girl smiles after drinking water.')}
        expanded=[]
        for i,beat in enumerate(ps.BEATS[12],1):
            p=copy.deepcopy(by_beat[beat]) if beat in by_beat else {'text':new[beat][0],'action':new[beat][1],'character_ids':[hero]}
            expanded.append(p|{'number':i,'beat':beat})
        self.plan['pages']=expanded
        d=self.approved()
        for i in range(13):self.art(d,i)
        doc=PdfDocument(self.call(ps.pdf,self.u,self.pid));self.assertEqual(len(doc),13);doc.close()
        self.call(pc.delete_project,self.u,self.pid)
        with studio.db() as c:
            for table in ('photo_stories','photo_story_art'):
                self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0)

    def test_missing_photo_and_whole_book_budget_block_before_model(self):
        with patch.object(config,'IMAGE_LIMIT',9):
            with self.assertRaises(ValueError):self.gen()
        self.call(pc.reset_master,self.u,self.pid,self.mother)
        with self.assertRaises(ValueError):self.gen()
        self.assertFalse(self.text_calls)

    def test_missing_or_bad_plan_blocks_generation_no_art(self):
        original=copy.deepcopy(self.plan)
        for kind in ('truncated','unexpected_actor','wrong_beat','duplicate','missing_companion','unfinished'):
            self.plan=copy.deepcopy(original)
            if kind=='truncated':self.plan['pages'].pop()
            elif kind=='unexpected_actor':self.plan['pages'][3]['character_ids']=['C99']
            elif kind=='wrong_beat':self.plan['pages'][-1]['beat']='attempt'
            elif kind=='duplicate':self.plan['pages'][2]['text']=self.plan['pages'][1]['text']
            elif kind=='missing_companion':self.plan['pages'][-1]['character_ids']=[next(x['token'] for x in self.cast if x['id']==self.hero)]
            elif kind=='unfinished':self.plan['pages'][-1]['text']='Цэцэг тоглоомоо аваад...'
            with self.subTest(kind=kind),self.assertRaises(ValueError):self.gen()
        self.assertEqual(len(self.render_calls),2)
        with studio.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM photo_stories').fetchone()[0],0)

    def test_audit_missing_and_false_content_blocks_release(self):
        d=self.gen();good=make_audit(d['plan'],d['intake'])
        for kind in ('missing_requirement','fabrication','no_causal_result','no_last_page'):
            self.audit_override=copy.deepcopy(good)
            if kind=='missing_requirement':del self.audit_override['requirements']['R2']
            elif kind=='fabrication':self.audit_override['requirements']['R1']['evidence'][0]['quote']='Энэ үг зохиолд байхгүй'
            elif kind=='no_causal_result':self.audit_override['criteria']['cause_and_effect']['evidence'].pop()
            elif kind=='no_last_page':self.audit_override['criteria']['complete_ending']['evidence'][0]={'page':1,'quote':TEXTS[0]}
            with self.subTest(kind=kind),self.assertRaises(ValueError):self.review(d)
        self.audit_override=copy.deepcopy(good);self.audit_override['requirements']['R2']['pass']=False
        r=self.review(d);self.assertFalse(r['audit_pass'])
        with self.assertRaises(ValueError):self.approve(r)
        with self.assertRaises(ValueError):self.art(r,0)
        self.assertEqual(len(self.render_calls),2)

    def test_failed_audit_repair_uses_all_original_intake_and_is_bounded(self):
        d=self.gen()
        self.audit_override=make_audit(d['plan'],d['intake'])
        self.audit_override['requirements']['R2']['pass']=False
        failed=self.review(d);self.assertFalse(failed['audit_pass'])
        self.repair_response=copy.deepcopy(self.plan)
        self.repair_response['pages'][7]['text']='Дараа нь Цэцэг ус хүсэхдээ “Ус өгөөч” гэж өөрөө хэлэв.'
        self.repair_response['pages'][7]['action']='Girl calmly asks for a glass of water using words.'
        corrected=self.call(ps.repair,self.u,self.pid,self.binding(failed)|{'audit_sha256':failed['audit_sha256'],'confirm_local_text':True})
        self.assertEqual(corrected['intake'],d['intake']);self.assertEqual(corrected['cast_sha256'],d['cast_sha256'])
        self.assertNotEqual(corrected['revision'],failed['revision']);self.assertIsNone(corrected['audit'])
        self.assertEqual(corrected['receipt']['repair_count'],1)
        original=json.loads(self.text_calls[-1][1]['content'])
        self.assertEqual(original['parent']['idea'],IDEA);self.assertEqual(original['parent']['requirements'],d['intake']['requirements'])
        feedback=json.loads(self.text_calls[-1][-1]['content'])
        self.assertFalse(feedback['failed_editorial_audit']['requirements']['R2']['pass'])
        self.audit_override=make_audit(corrected['plan'],corrected['intake']);self.audit_override['criteria']['whole_idea']['pass']=False
        again=self.review(corrected);self.assertFalse(again['audit_pass'])
        with self.assertRaises(ValueError):
            self.call(ps.repair,self.u,self.pid,self.binding(again)|{'audit_sha256':again['audit_sha256'],'confirm_local_text':True})
        with self.assertRaises(ValueError):self.approve(again)
        self.assertEqual(len(self.render_calls),2)

    def test_revision_and_photos_invalidate_story_and_book(self):
        d=self.approved();self.art(d,0)
        plan=copy.deepcopy(d['plan']);plan['title']='Шинэ гарчиг'
        edited=self.call(ps.edit,self.u,self.pid,self.binding(d)|{'plan':plan})
        self.assertNotEqual(edited['revision'],d['revision']);self.assertFalse(edited['approved']);self.assertIsNone(edited['audit']);self.assertEqual(edited['art'],[])
        with self.assertRaises(ValueError):self.art(d,0)
        r=self.approve(self.review(edited));self.art(r,0)
        self.call(pc.reset_master,self.u,self.pid,self.mother)
        stale=self.call(ps.view,self.u,self.pid)
        self.assertTrue(stale['stale']);self.assertEqual(stale['intake']['idea'],IDEA);self.assertEqual(stale['art'],[])
        with self.assertRaises(ValueError):self.call(ps.pdf,self.u,self.pid)

    def test_full_cast_and_replace_revision_required(self):
        d=self.gen()
        with self.assertRaises(ValueError):self.gen()
        self.assertEqual(len(self.text_calls),1)
        self.body['replace_revision']=d['revision']
        self.body['idea']+=' Аавтайгаа тоглоно.'
        with self.assertRaises(ValueError):self.gen()
        self.assertEqual(len(self.text_calls),1)
        self.assertEqual(self.call(ps.view,self.u,self.pid)['intake']['idea'],IDEA)

    def test_text_route_offline_only_and_budget(self):
        rev=pc.id_new();messages=[{'role':'user','content':'test idea'}];schema={'type':'object'}
        with patch.object(config,'local_ready',return_value=True),patch.object(ps,'check_text',return_value='a'*64) as probe,patch.object(ps.rt,'ollama_chat',return_value={'ok':True}) as chat:
            with patch.dict(os.environ,{'STORY_PRIVATE_STORY_TEXT_CONFIRMED':'0'}):
                with self.assertRaises(ValueError):ORIGINAL_LOCAL_TEXT(rev,messages,schema)
            chat.assert_not_called()
            data,receipt=ORIGINAL_LOCAL_TEXT(rev,messages,schema)
            self.assertEqual(data,{'ok':True});self.assertEqual(receipt['provider'],'LOCAL_OLLAMA_ONLY')
            self.assertEqual(probe.call_count,2);chat.assert_called_once_with(messages,schema,num_ctx=32768)
            with engine.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM usage WHERE order_id=? AND kind=?',(rev,'text')).fetchone()[0],1)
        with patch.object(config,'local_ready',return_value=True),patch.object(ps,'check_text',side_effect=['a'*64,'b'*64]),patch.object(ps.rt,'ollama_chat',return_value={'ok':True}):
            with self.assertRaises(ValueError):ORIGINAL_LOCAL_TEXT(rev,messages,schema)
        with engine.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM usage WHERE order_id=? AND kind=?',(rev,'text')).fetchone()[0],2)

    def test_actual_http_full_book_and_access(self):
        server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
        with patch.object(studio,'PORT',server.server_address[1]):
            url=f'http://127.0.0.1:{studio.PORT}'
            th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
            try:
                with requests.Session() as session,requests.Session() as other:
                    h={'X-Story-Local':'1'}
                    for s,name in [(session,'owner'),(other,'other')]:
                        r=s.post(url+'/api/login',json={'username':'story_'+name,'password':'test-password-'+name},headers=h,timeout=10);self.assertEqual(r.status_code,200)
                    base=url+'/api/private-photo-cast/'+self.pid+'/story'
                    def post(path,body,expected=200):
                        r=session.post(base+path,json=body,headers=h,timeout=20)
                        self.assertEqual(r.status_code,expected,r.text[:200]);return r.json()
                    self.assertIsNone(session.get(base,timeout=10).json())
                    d=post('/generate',self.body);self.assertEqual(d['intake']['idea'],IDEA)
                    self.assertEqual(session.get(base+'/book.pdf',timeout=10).status_code,400)
                    d=post('/review',self.binding(d)|{'confirm_local_text':True})
                    d=post('/approve',self.binding(d)|{'audit_sha256':d['audit_sha256'],'idea_complete':True,'cause_clear':True,'ending_complete':True,'cast_correct':True,'safe':True})
                    for i in range(10):
                        p=f'/pages/{i}';a=post(p+'/render',self.binding(d)|{'confirm_local_render':True})
                        post(p+'/approve',self.binding(d)|{'sha256':a['sha256'],'matches_text':True,'all_selected_match':True,'no_extra_people_or_pets':True,'safe':True})
                    self.assertTrue(session.get(base,timeout=10).json()['book_ready'])
                    r=session.get(base+'/book.pdf',timeout=20);self.assertEqual(r.status_code,200);self.assertIn('attachment',r.headers['Content-Disposition']);self.assertEqual(r.headers['Cache-Control'],'no-store')
                    doc=PdfDocument(r.content);self.assertEqual(len(doc),10);doc.close()
                    self.assertEqual(other.get(base+'/book.pdf',timeout=10).status_code,403)
                    self.assertEqual(other.get(base+'/pages/1/image',timeout=10).status_code,403)
            finally:
                server.shutdown();server.server_close();th.join(timeout=5)

    def test_explicit_context_and_incomplete_ollama_response(self):
        response={'model':ps.rt.TEXT_MODEL,'done':True,'done_reason':'stop',
                  'prompt_eval_count':500,'eval_count':180,'message':{'role':'assistant','content':'{"ok":true}'}}
        with patch.object(ps.rt,'request') as request,patch.object(ps.rt,'response_json',return_value=response):
            self.assertEqual(ps.rt.ollama_chat([],{},num_ctx=32768),{'ok':True})
            self.assertEqual(request.call_args.kwargs['json']['options']['num_ctx'],32768)
            for invalid in ({'done_reason':'length'},{'prompt_eval_count':32700},{'eval_count':None}):
                with patch.object(ps.rt,'response_json',return_value=response|invalid):
                    with self.assertRaises(ps.rt.LocalBlocked):ps.rt.ollama_chat([],{},num_ctx=32768)

    def test_intake_hash_guard(self):
        d=self.approved()
        with studio.db() as c:c.execute('UPDATE photo_stories SET intake_json=? WHERE project_id=?',(json.dumps({'idea':'changed'}),self.pid))
        with self.assertRaises(ValueError):self.call(ps.view,self.u,self.pid)


    def media_setup(self,d):
        import private_story_media as pm
        parts=[]
        for i,text in enumerate(pm.source(d)):
            role='p_'+self.mother if i==5 else 'p_'+self.hero if i==6 else None
            if role:
                a=text.index('“');b=text.index('”')+1
                parts.append([{'role':'narrator','text':text[:a]},
                              {'role':role,'text':text[a:b]},{'role':'narrator','text':text[b:]}])
            else:parts.append([{'role':'narrator','text':text}])
        voices={'narrator':{'voice_id':'N'*20,'label':'Narrator QA'},
                'p_'+self.hero:{'voice_id':'H'*20,'label':'Hero QA'},
                'p_'+self.mother:{'voice_id':'M'*20,'label':'Mother QA'}}
        return self.binding(d)|{'assignments':parts,'voices':voices,'pronunciations':[{'source':'Ээж ээ','spoken':'Ээжээ'}],
                                 'voice_effects':{},'replace_binding':None}

    def test_private_media_http_full_book_to_audio_and_motion(self):
        import private_story_media as pm
        import story_voice_render as vr
        import math,struct,subprocess
        from studio_media import probe,stream
        d=self.approved()
        for i in range(10):self.art(d,i)
        # Provider is a synthetic *tone*, not human voice or actual ElevenLabs.
        pcm=b''.join(struct.pack('<h',int(2000*math.sin(2*math.pi*440*i/24000))) for i in range(7200))
        mp3=vr._encode(pcm)[1]
        calls=[];motion=[]
        def provider(line,key):
            calls.append(line.copy());return mp3
        def fake_motion(image,prompt,frames,seed,output,settings):
            motion.append((engine.digest(image.read_bytes()),prompt,frames))
            # A changing synthetic test pattern, not AI motion or real photo.
            subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=24',
                            '-frames:v',str(frames),'-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(output)],check=True)
        server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
        with patch.object(studio,'PORT',server.server_address[1]),patch.dict(os.environ,{'STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED':'1','STORY_PRIVATE_ELEVEN_CHAR_CEILING':'100000','ELEVENLABS_API_KEY':'QA-NOT-A-REAL-KEY'}),patch.object(vr,'_provider',side_effect=provider),patch.object(pm,'motion_config',return_value=(None,None,None,'synthetic-qa')),patch.object(pm,'local_motion',side_effect=fake_motion):
            url=f'http://127.0.0.1:{studio.PORT}';th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
            try:
                with requests.Session() as session,requests.Session() as other:
                    h={'X-Story-Local':'1'}
                    for s,name in [(session,'owner'),(other,'other')]:
                        self.assertEqual(s.post(url+'/api/login',json={'username':'story_'+name,'password':'test-password-'+name},headers=h,timeout=10).status_code,200)
                    base=url+'/api/private-photo-cast/'+self.pid+'/story/media'
                    def post(path,body,expected=200):
                        r=session.post(base+path,json=body,headers=h,timeout=60);self.assertEqual(r.status_code,expected,r.text[:250]);return r.json()
                    def get(path,expected=200):
                        r=session.get(base+path,timeout=90);self.assertEqual(r.status_code,expected);return r
                    self.assertEqual(get('').json()['status'],'NOT_CONFIGURED')
                    self.assertEqual(other.get(base,timeout=10).status_code,403)
                    bad=self.media_setup(d);bad['assignments'][1][0]['role']='p_'+self.mother
                    post('/setup',bad,400)
                    bad=self.media_setup(d);bad['assignments'][1][0]['text']='Дутуу бичвэр';post('/setup',bad,400)
                    m=post('/setup',self.media_setup(d))
                    ls=[l for p in m['contract']['pages'] for l in p['lines']]
                    bind={'binding':m['binding']}
                    post('/lines/1/render',bind|{'confirm_existing_credits':True},400)
                    get('/audiobook.mp3',400)
                    post('/approve',bind|{'exact_speakers':True,'text_only_consent':False,'existing_credits':True,'characters':m['characters']},400)
                    m=post('/approve',bind|{'exact_speakers':True,'text_only_consent':True,'existing_credits':True,'characters':m['characters']})
                    first=set(m['audition_lines']);other_line=next(l['id'] for l in ls if l['id'] not in first)
                    post(f'/lines/{other_line}/render',bind|{'confirm_existing_credits':True},400)
                    for i in sorted(first)+[l['id'] for l in ls if l['id'] not in first]:
                        m=post(f'/lines/{i}/render',bind|{'confirm_existing_credits':True})
                        row=next(x for x in m['lines'] if x['line']==i)
                        self.assertTrue(get(f'/lines/{i}/audio').content.startswith(b'RIFF'))
                        post(f'/lines/{i}/review',bind|{'sha256':row['sha256'],'text_match':True,'speaker_match':False},400)
                        m=post(f'/lines/{i}/review',bind|{'sha256':row['sha256'],'text_match':True,'speaker_match':True})
                    self.assertTrue(m['audio_ready'])
                    self.assertEqual(len(calls),len(ls))
                    self.assertEqual({l['id']:l['voice_id'] for l in calls},{l['id']:l['voice_id'] for l in ls})
                    self.assertIn('Ээжээ',next(l['spoken'] for l in calls if l['role']=='p_'+self.hero))
                    self.assertTrue(get('/audiobook.mp3').headers['Content-Type'].startswith('audio/mpeg'))
                    self.assertEqual(other.get(base+'/audiobook.mp3',timeout=10).status_code,403)
                    self.assertFalse(m['movie_ready']);get('/film.mp4',400)
                    self.assertTrue(any(s['kind']=='DIALOGUE' for s in m['shots']))
                    self.assertTrue(any(s['kind']=='VISUAL_ACTION' for s in m['shots']))
                    with studio.db() as c:
                        _,_,book,film,timeline=pm.tracks(c,self.u,self.pid)
                        self.assertEqual(len(book),len(film))
                        for row in timeline:
                            a,b=row['start_sample']*2,row['end_sample']*2
                            self.assertEqual(film[a:b],bytes(b-a) if row['role']=='narrator' else book[a:b])
                    for shot in m['shots']:
                        i=shot['shot']
                        m=post(f'/shots/{i}/render',bind|{'shot_binding':shot['binding'],'confirm_local_motion':True})
                        row=next(x for x in m['shots'] if x['shot']==i)
                        self.assertEqual(motion[-1][0],shot['image_sha256'])
                        self.assertIn(shot['action'],motion[-1][1])
                        if i==1:
                            p=Path(self.tmp.name)/'shot.mp4';p.write_bytes(get(f'/shots/{i}/video').content);self.assertEqual(stream(probe(p),'audio')['codec_name'],'aac')
                        m=post(f'/shots/{i}/review',bind|{'sha256':row['sha256'],'action_match':True,'identity_match':True,'speaker_match':True,'safe':True})
                    self.assertTrue(m['movie_assemble_ready']);self.assertFalse(m['movie_ready'])
                    m=post('/movie/assemble',bind|{'confirm_assemble':True});get('/film.mp4',400)
                    preview=get('/film-preview.mp4').content
                    full_review=bind|{'sha256':m['movie_preview_sha256'],'idea_complete':True,'cause_clear':True,'ending_complete':True,'visual_continuity':True,'voices_correct':True,'safe':True}
                    post('/movie/approve',full_review|{'ending_complete':False},400)
                    m=post('/movie/approve',full_review)
                    self.assertTrue(m['movie_ready'])
                    self.assertEqual(get('/film.mp4').content,preview)
                    video=Path(self.tmp.name)/'film.mp4';video.write_bytes(get('/film.mp4').content)
                    info=probe(video,True);self.assertEqual(int(stream(info,'video')['nb_read_frames']),sum(s['frames'] for s in m['shots']))
                    self.assertLessEqual(abs(float(stream(info,'video')['duration'])-float(stream(info,'audio')['duration'])),0.05)
                    self.assertEqual(other.get(base+'/film.mp4',timeout=10).status_code,403)
                    # Changing the picture invalidates film only; changing source invalidates both.
                    a=d['revision'];row=self.call(ps.view,self.u,self.pid)['art'][0]
                    self.call(ps.reset_art,self.u,self.pid,0,self.binding(d)|{'sha256':row['sha256']})
                    self.assertTrue(get('').json()['audio_ready']);get('/film.mp4',400)
                    self.call(pc.reset_master,self.u,self.pid,self.hero);get('/audiobook.mp3',400)
            finally:
                server.shutdown();server.server_close();th.join(timeout=5)

    def test_private_media_failed_charge_and_source_invalidation(self):
        import private_story_media as pm
        import story_voice_render as vr
        d=self.approved();m=self.call(pm.setup,self.u,self.pid,self.media_setup(d));b={'binding':m['binding']}
        m=self.call(pm.approve,self.u,self.pid,b|{'exact_speakers':True,'text_only_consent':True,'existing_credits':True,'characters':m['characters']})
        with patch.dict(os.environ,{'STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED':'1','STORY_PRIVATE_ELEVEN_CHAR_CEILING':'100000','ELEVENLABS_API_KEY':'QA-NOT-A-REAL-KEY'}),patch.object(vr,'_provider',side_effect=TimeoutError) as provider:
            with patch.dict(os.environ,{'STORY_PRIVATE_ELEVEN_CHAR_CEILING':'1'}):
                with self.assertRaises(ValueError):self.call(pm.render_line,self.u,self.pid,1,b|{'confirm_existing_credits':True})
                self.assertEqual(provider.call_count,0)
            with self.assertRaises(ValueError):self.call(pm.render_line,self.u,self.pid,1,b|{'confirm_existing_credits':True})
            with self.assertRaises(ValueError):self.call(pm.render_line,self.u,self.pid,1,b|{'confirm_existing_credits':True})
            self.assertEqual(provider.call_count,1)
            self.assertEqual(self.call(pm.view,self.u,self.pid)['lines'][0]['state'],'RESERVED')
        reset=self.media_setup(d);reset['replace_binding']=m['binding'];reset['voices']['narrator']['voice_id']='X'*20
        with self.assertRaises(ValueError):self.call(pm.setup,self.u,self.pid,reset)
        self.call(pc.delete_project,self.u,self.pid)
        with studio.db() as c:
            for table in ('photo_story_media','photo_story_voice_lines','photo_story_film_shots','photo_story_voice_attempts','photo_story_movie'):
                self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
            self.assertGreater(c.execute('SELECT attempted_chars FROM photo_story_voice_meter WHERE id=1').fetchone()[0],0)

    def test_fictional_animal_registered_without_guessing_real_person(self):
        rabbit=self.call(pc.add_fictional_animal,self.u,self.pid,{'label':'Туулай','species':'rabbit','appearance':'Саарал үстэй найрсаг туулай','confirm_fictional':True})
        cid=rabbit['id']
        with self.assertRaises(ValueError):self.call(pc.upload,self.u,self.pid,cid,drawing(3),True)
        with self.assertRaises(ValueError):self.call(pc.add_fictional_animal,self.u,self.pid,{'label':'Хүн','species':'person','appearance':'Actual human','confirm_fictional':True})
        r=self.call(pc.generate_master,self.u,self.pid,cid,{'confirm_local_render':True})
        self.assertEqual(self.render_calls[-1][0],[pc.seed_animal()])
        self.assertIn('fictional talking rabbit',self.render_calls[-1][1])
        self.call(pc.approve_master,self.u,self.pid,cid,{'sha256':r['sha256'],'matches_photo':True,'only_this_subject':True,'safe':True})
        with studio.db() as c:
            cast=ps.current_cast(c,self.u,self.pid)
            animal=next(x for x in cast if x['id']==cid)
            self.assertEqual(animal['fictional_animal']['species'],'rabbit')
            rows,_,_=pc.scene_inputs(c,self.u,self.pid,[self.hero,cid])
            pc.require_mentioned_cast(c,self.pid,rows,'Туулай найз нь инээлээ.')
            with self.assertRaises(ValueError):pc.require_mentioned_cast(c,self.pid,rows,'Аав нь инээлээ.')
            with self.assertRaises(ValueError):pc.require_mentioned_cast(c,self.pid,rows,'Туулай найз ба өөр найз тэнд байна.')


    def test_motion_frozen_clip_rejected(self):
        import private_story_media as pm
        import subprocess
        out=Path(self.tmp.name)/'frozen.mp4'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','color=c=red:size=160x90:rate=24',
                        '-frames:v','10','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(out)],check=True)
        with self.assertRaises(ValueError):pm.moving_clip(out)

if __name__=='__main__':unittest.main()
