"""Local-only MY STORY AI integration pilot. Synthetic data only; no paid APIs."""
import argparse, contextlib, getpass, hashlib, hmac, json, os, re, secrets, sqlite3, threading, time, shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
import character_qa, config, engine, knowledge, live_drafts, personalization, payments, provider_usage, ratelimit, research_quarantine, studio_pipeline as pipe
import codespace_security
import reader_access
import studio_epub
import pricing_catalog
import character_revision
import cast_policy
import retention_policy
import scene_contract
import offline_visual_qa
import product_quality
import continuity_store
import illustration_store
import story_voice_contract
import private_photo_cast
import private_photo_story
import private_story_media
import sys
from puzzle_library import studio_local_bridge
ROOT=Path(__file__).resolve().parent
PORT=8770
WRITE=threading.RLock()
WAKE=threading.Event(); STOP=threading.Event()

def now():return int(time.time())
def uid():return secrets.token_hex(16)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
@contextlib.contextmanager
def db():
    config.DATA.mkdir(parents=True,exist_ok=True,mode=0o700)
    c=sqlite3.connect(config.DATA/'studio.sqlite3',timeout=20);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA busy_timeout=20000');c.execute('PRAGMA secure_delete=ON')
    try:
        with c:yield c
    finally:c.close()

def init():
    engine.init()
    with db() as c:
        c.executescript((ROOT/'migrations/001_studio.sql').read_text())
        c.executescript((ROOT/'migrations/002_live_drafts.sql').read_text())
        c.executescript((ROOT/'migrations/003_personalization.sql').read_text())
        c.executescript((ROOT/'migrations/004_payments.sql').read_text())
        c.executescript((ROOT/'migrations/005_scene_contract_drafts.sql').read_text())
        c.executescript((ROOT/'migrations/006_offline_visual_qa.sql').read_text())
        c.executescript((ROOT/'migrations/007_product_quality.sql').read_text())
        c.executescript((ROOT/'migrations/008_story_quality_review.sql').read_text())
        c.executescript((ROOT/'migrations/009_visual_continuity.sql').read_text())
        c.executescript((ROOT/'migrations/010_professional_illustration.sql').read_text())
        c.executescript((ROOT/'migrations/011_private_photo_cast.sql').read_text())
        c.executescript((ROOT/'migrations/012_private_photo_story.sql').read_text())
        c.executescript((ROOT/'migrations/013_private_story_media.sql').read_text())
        if c.execute("SELECT 1 FROM live_drafts WHERE state='RUNNING'").fetchone():
            engine.stop_cloud('text','interrupted_unknown_draft_outcome')
            c.execute("UPDATE live_drafts SET state='AMBIGUOUS' WHERE state='RUNNING'")
        c.execute("UPDATE jobs SET state='INTERRUPTED',error='Restart: explicit retry required',updated=? WHERE state='RUNNING'",(now(),))
        c.execute('DELETE FROM sessions WHERE expires<?',(now(),))
        # Reconcile creation/processing outcomes from V4 storage. No provider calls on restart.
        rows=c.execute('SELECT * FROM orders').fetchall()
        for r in rows:
            try:
                o=engine.load(r['id'],r['engine_token'])
                if o['mode'] in config.CLOUD_MODES and any(x.get('status')=='RESERVED_UNKNOWN' for x in o.get('image_receipts',[])):
                    engine.stop_cloud('image','interrupted_unknown_image_outcome')
                c.execute('UPDATE orders SET state=? WHERE id=?',(o['state'],r['id']))
            except PermissionError:c.execute("UPDATE orders SET state='MISSING_ENGINE' WHERE id=?",(r['id'],))

def password_hash(p,salt):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),310000).hex()
def create_user(name,password,role='customer'):
    if not isinstance(name,str) or not re.fullmatch(r'[a-zA-Z0-9_.-]{3,32}',name):raise ValueError('Хэрэглэгчийн нэр 3–32 латин үсэг, тоо байна.')
    if not isinstance(password,str) or not 12<=len(password)<=128:raise ValueError('Нууц үг 12–128 тэмдэгт байна.')
    salt=secrets.token_hex(16); i=uid()
    try:
        with db() as c:c.execute('INSERT INTO users VALUES (?,?,?,?,?)',(i,name.lower(),salt,password_hash(password,salt),role))
    except sqlite3.IntegrityError:raise ValueError('Хэрэглэгчийн нэр бүртгэлтэй байна.') from None
    return i

LOGIN_LIMIT=ratelimit.Limiter(5,900)   # 5 failed logins per username per 15 minutes
SIGNUP_LIMIT=ratelimit.Limiter(20,3600)  # 20 signups per hour for this local instance

def login(name,password):
    if not isinstance(name,str) or not isinstance(password,str) or len(name)>32 or len(password)>128:raise PermissionError('Login failed')
    key=name.lower();LOGIN_LIMIT.check(key)
    with db() as c:
        u=c.execute('SELECT * FROM users WHERE username=?',(key,)).fetchone()
        expected=password_hash(password,u['salt'] if u else '0'*32)
        if not u or not hmac.compare_digest(expected,u['password_hash']):LOGIN_LIMIT.fail(key);raise PermissionError('Login failed')
        LOGIN_LIMIT.clear(key)
        token=secrets.token_urlsafe(32);c.execute('INSERT INTO sessions VALUES (?,?,?)',(sha(token),u['id'],now()+43200));return token

def session(token):
    if not token or len(token)>128:raise PermissionError('Login required')
    with db() as c:u=c.execute('SELECT u.id,u.username,u.role FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token_hash=? AND s.expires>?',(sha(token),now())).fetchone()
    if not u:raise PermissionError('Login required')
    return dict(u)

def audit(c,actor,i,action):c.execute('INSERT INTO audit(actor,order_id,action,created) VALUES (?,?,?,?)',(actor,i,action,now()))

def get_order(u,i):
    if not re.fullmatch(r'[a-f0-9]{32}',i):raise PermissionError('Access denied')
    with db() as c:r=c.execute('SELECT * FROM orders WHERE id=?',(i,)).fetchone()
    if not r or (r['user_id']!=u['id'] and u['role']!='admin'):raise PermissionError('Access denied')
    return dict(r)

def child_add(u,b):
    if u['role']!='customer' or b.get('consent') is not True:raise ValueError('Guardian consent required')
    profile=None
    if 'questionnaire' in b:
        a,profile=personalization.parse(b)
        if 'age' in b and b['age']!=a:raise ValueError('Age mismatch')
    else:
        if b.get('fictional') is not True:raise ValueError('Legacy pilot accepts fictional profiles only')
        a=b.get('age')
    n=engine.safe_str(b.get('nickname'),25);knowledge.topics(a)
    if re.search(r'[^\w -]',n,re.UNICODE):raise ValueError('Use a simple nickname')
    i=uid()
    with WRITE,db() as c:
        c.execute('INSERT INTO children VALUES (?,?,?,?,?)',(i,u['id'],n,a,now()))
        if profile:personalization.record(c,i,profile)
    return child_view(u,i)

def child(u,i):
    with db() as c:r=c.execute('SELECT * FROM children WHERE id=? AND user_id=?',(i,u['id'])).fetchone()
    if not r:raise PermissionError('Access denied')
    return dict(r)

def child_view(u,i):
    ch=child(u,i)
    with db() as c:
        p=personalization.get(c,i);photos=personalization.photos(c,i) if p else []
    return {'id':i,'nickname':ch['nickname'],'age':ch['age'],'topics':knowledge.topics(ch['age']),'questionnaire':p,'photos':photos,'recommendation':personalization.recommend(ch,p)}

def add_photo(u,i,raw,attested):
    if u['role']!='customer':raise PermissionError('Customer only')
    with WRITE,db() as c:
        child(u,i);p=personalization.get(c,i)
        return personalization.upload(c,i,p,raw,attested)

def photo_get(u,i,k):
    if u['role']!='customer':raise PermissionError('Customer only')
    with WRITE,db() as c:
        child(u,i);r=c.execute('SELECT data,sha256 FROM child_photos WHERE child_id=? AND id=?',(i,k)).fetchone()
        if not r:raise PermissionError('Access denied')
        if engine.digest(r['data'])!=r['sha256']:raise ValueError('Reference hash mismatch')
        return r['data']

def photo_delete(u,i,k):
    if u['role']!='customer':raise PermissionError('Customer only')
    with WRITE,db() as c:
        child(u,i)
        if c.execute('SELECT 1 FROM orders WHERE child_id=?',(i,)).fetchone():raise ValueError('Delete child orders first')
        if c.execute('DELETE FROM child_photos WHERE child_id=? AND id=?',(i,k)).rowcount!=1:raise PermissionError('Access denied')
    return {'state':'DELETED'}

def extended_profile_gate(profile):
    if (not config.extended_cloud_ready() or not profile or profile.get('fictional') is not True
            or profile.get('profile_mode')!='description' or not profile['answers'].get('hair_color')
            or cast_policy.from_profile(profile)):
        raise ValueError('13 хуудаст Cloud AI туршилт хаалттай эсвэл зохиомол төрх баталгаажаагүй.')

def draft_view(ch,row,*,interior_pages=9):
    if row['state']!='READY':raise ValueError('Draft '+row['state']+'; no automatic retry. Operator reconciliation required.')
    topic=knowledge.topic_for(ch['age'],row['topic_id']);plans=live_drafts.validate({'ideas':json.loads(row['plans'])},interior_pages=interior_pages)
    return {'draft_id':row['id'],'mode':'FREE_CF_BOOK','state':'READY','review_status':'NOT_REVIEWED','ideas':[{'id':i,'title':p['title'].replace(live_drafts.HERO,ch['nickname']),'summary':p['summary'].replace(live_drafts.HERO,ch['nickname']),'objective':topic['objective'],'source_ids':topic['source_ids']} for i,p in enumerate(plans)]}

def make_draft(u,ch,b):
    if u['role']!='customer':raise PermissionError('Customer only')
    if config.PRIVATE_FLUX_PILOT:raise ValueError('Энэ туршилтад зөвхөн бэлэн зохиолын зураг үүсгэнэ.')
    ch=child(u,ch['id'])
    with db() as c:profile=personalization.get(c,ch['id'])
    cast_policy.gate(cast_policy.from_profile(profile),'FREE_CF_BOOK')
    if profile and not profile['fictional']:
        raise ValueError('Real child data stays local; external draft generation disabled')
    interior_pages=(profile['answers'].get('pages',10) if profile else 10)-1
    if interior_pages==12:extended_profile_gate(profile)
    topic=knowledge.topic_for(ch['age'],b.get('topic_id'));interest=b.get('interest','art')
    if interest not in live_drafts.INTERESTS:raise ValueError('Invalid interest')
    if b.get('external_consent') is not True or b.get('confirm_api_calls') is not True or not config.ready('FREE_CF_BOOK'):raise ValueError('Live provider disabled or explicit adult consent missing')
    with WRITE,db() as c:
        # Re-read under the same lock as profile withdrawal/photo deletion. Do not
        # spend text quota for a photo order with no authorized reference image.
        child(u,ch['id']);profile=personalization.get(c,ch['id'])
        if profile and not profile['fictional']:
            raise ValueError('Real child data stays local; external draft generation disabled')
        current_pages=(profile['answers'].get('pages',10) if profile else 10)-1
        if current_pages!=interior_pages:raise ValueError('Profile page count changed')
        if interior_pages==12:extended_profile_gate(profile)
        if not 3<=ch['age']<=10:raise ValueError('Current book production supports ages 3-10')
        refs=personalization.photos(c,ch['id'],True) if profile else []
        personalization.gate(profile,'FREE_CF_BOOK',refs)
        old=c.execute('SELECT * FROM live_drafts WHERE child_id=? AND topic_id=? AND interest=? AND kb_version=?',(ch['id'],topic['topic_id'],interest,knowledge.KB['version'])).fetchone()
        if old:return draft_view(ch,old,interior_pages=interior_pages)
        engine.check_cloud_stop()
        # Fail before spending on text if image capacity is clearly insufficient.
        engine.capacity({'id':'draft-'+ch['id'],'mode':'FREE_CF_BOOK'},interior_pages+6+int(bool(profile and profile['profile_mode']=='photo')),1)
        d=uid();c.execute('INSERT INTO live_drafts(id,child_id,topic_id,interest,kb_version,state,created) VALUES (?,?,?,?,?,?,?)',(d,ch['id'],topic['topic_id'],interest,knowledge.KB['version'],'RUNNING',now()))
    try:
        def save_receipt(receipt):
            with db() as c:c.execute('UPDATE live_drafts SET receipt=? WHERE id=?',(json.dumps(receipt),d))
        plans,receipt=live_drafts.generate(d,ch['age'],topic['topic_id'],interest,receipt_hook=save_receipt,interior_pages=interior_pages)
        with WRITE,db() as c:
            c.execute("UPDATE live_drafts SET state='READY',plans=?,receipt=? WHERE id=?",(json.dumps(plans,ensure_ascii=False),json.dumps(receipt),d))
            row=c.execute('SELECT * FROM live_drafts WHERE id=?',(d,)).fetchone()
        return draft_view(ch,row,interior_pages=interior_pages)
    except Exception:
        with WRITE,db() as c:c.execute("UPDATE live_drafts SET state='BLOCKED' WHERE id=? AND state='RUNNING'",(d,))
        raise RuntimeError('Live draft blocked; explicit operator reconciliation required. No fallback.') from None

def own_story_plan(b, profile, mode):
    """Keep the manuscript local. A separately approved storyboard may use Cloudflare."""
    cloud = mode == 'FREE_CF_BOOK' and b.get('cloud_illustration_consent') is True
    if (not profile or profile['fictional'] is not True or profile['profile_mode']!='description'
            or profile['answers'].get('pages')!=13 or not profile['answers'].get('hair_color')
            or cast_policy.from_profile(profile) or (mode not in ('DEMO_FIXTURE','LOCAL_QWEN','LOCAL_FLUX') and not cloud)):
        raise ValueError('Өөрийн зохиолд зураггүй зохиомол дүр, хавтас ба 12 өгүүлэмж, тохирох горим шаардлагатай.')
    story=b.get('own_story')
    if (not isinstance(story,dict) or set(story)!={'title','texts','cover_scene','scenes','rights_confirmed'}
            or story['rights_confirmed'] is not True):raise ValueError('Өөрийн зохиол болон ашиглах эрхээ батална уу.')
    if not isinstance(story['texts'],list) or len(story['texts'])!=12:
        raise ValueError('12 өгүүлэмжийг тусад нь оруулна уу.')
    title=engine.safe_str(story['title'],55)
    texts=[engine.safe_str(x,190) for x in story['texts']]
    if any(not re.search('[А-Яа-яЁёӨөҮү]',x) for x in [title,*texts]):raise ValueError('Монгол кирилл зохиол шаардлагатай.')
    scenes=story['scenes'];cover=story['cover_scene']
    if not isinstance(scenes,list) or len(scenes) not in (0,12) or not isinstance(cover,str):raise ValueError('Зургийн тайлбарын тоо буруу.')
    if cloud:
        if len(scenes)!=12 or any(not isinstance(scene,str) or not scene.isascii() or not re.search('[A-Za-z]',scene)
                                  for scene in [cover,*scenes]):
            raise ValueError('Cloudflare-д хавтас болон 12 зургийн тусдаа англи тайлбар шаардлагатай.')
    scenes=[engine.safe_str(x,350) for x in scenes] if scenes else [f'Direct manuscript illustration for page {i+1}' for i in range(12)]
    return engine.validate_plan({'title':title,'cover_scene':engine.safe_str(cover,350) if cover.strip() else 'Direct manuscript cover illustration',
        'pages':[{'text':t,'scene':scene,'emotion':'User review required','location':'As described in scene','props':[]} for t,scene in zip(texts,scenes)]})

def order_add(u,b):
    if u['role']!='customer':raise PermissionError('Customer only')
    pricing_catalog.guard_legacy_order(b)
    ch=child(u,b.get('child_id'));topic=knowledge.topic_for(ch['age'],b.get('topic_id'))
    idea=b.get('idea');mode=b.get('mode','DEMO_FIXTURE')
    own='own_story' in b
    local_comfy=mode=='LOCAL_FLUX' and config.comfy_requested()
    local_key=None
    if local_comfy:
        local_key=studio_local_bridge.current_key(sys.modules[__name__])
        if b.get('external_consent') not in (None,False):raise ValueError('Зөвхөн локал боловсруулалт зөвшөөрнө.')
    if config.PRIVATE_FLUX_PILOT and not own and mode in config.CLOUD_MODES:
        raise ValueError('Энэ туршилтад зөвхөн бэлэн зохиолын зураг үүсгэнэ.')
    with db() as c:profile=personalization.get(c,ch['id'])
    cast_policy.gate(cast_policy.from_profile(profile),mode)
    if profile and not profile['fictional']:
        raise ValueError('Бодит хүний зурагтай хуучин номын урсгал хаалттай. Дүр бүрийн зурагтай шинэ урлан ашиглана уу.')
    if type(idea)!=int or not 0<=idea<3:raise ValueError('Invalid idea')
    count = profile['answers'].get('pages', 10) if profile else 10
    if count == 13 and mode in config.CLOUD_MODES:
        if mode!='FREE_CF_BOOK':raise ValueError('13 хуудаст зөвхөн баталгаажсан AI зохиолын Cloud горим боломжтой.')
        extended_profile_gate(profile)
    plan=None;draft=None
    if own:
        if idea!=0 or b.get('draft_id') is not None:raise ValueError('Өөрийн зохиол AI draft-тай давхардахгүй.')
        plan=own_story_plan(b,profile,mode)
    elif mode=='FREE_CF_BOOK' or local_comfy:
        draft_key=local_key if local_comfy else knowledge.KB['version']
        with db() as c:draft=c.execute("SELECT * FROM live_drafts WHERE id=? AND child_id=? AND topic_id=? AND kb_version=? AND state='READY'",(b.get('draft_id'),ch['id'],topic['topic_id'],draft_key)).fetchone()
        if not draft:raise ValueError('Current owned AI draft required')
        if local_comfy:studio_local_bridge.verify_draft(draft,local_key)
        plans=live_drafts.validate({'ideas':json.loads(draft['plans'])},interior_pages=count-1)
        plan=live_drafts.localize(plans[idea],ch['nickname'])
    else:
        interest=b.get('interest',profile['answers']['interest'] if profile else None)
        if interest is not None and interest not in personalization.INTERESTS:raise ValueError('Invalid interest')
        plan=knowledge.plan(ch['nickname'],ch['age'],topic['topic_id'],idea,interest=interest,interior_pages=count-1)
    idem=b.get('idempotency','')
    if not re.fullmatch(r'[a-zA-Z0-9_-]{16,80}',idem):raise ValueError('Idempotency key required')
    mode=b.get('mode','DEMO_FIXTURE')
    if mode not in ('DEMO_FIXTURE','FREE_CLOUD_TEMPLATE','LOCAL_FLUX','LOCAL_QWEN','FREE_CF_BOOK'):raise ValueError('Provider unsupported in integration')
    if mode!='DEMO_FIXTURE' and ((mode in config.CLOUD_MODES and b.get('external_consent') is not True) or b.get('confirm_api_calls') is not True or not config.ready(mode)):raise ValueError('Live pilot disabled or explicit consent missing')
    with WRITE:
        with db() as c:
            old=c.execute('SELECT id FROM orders WHERE user_id=? AND idempotency=?',(u['id'],idem)).fetchone()
            if old:return order_view(u,old['id'])
            child(u,ch['id']);profile=personalization.get(c,ch['id']);refs=personalization.photos(c,ch['id'],True) if profile else []
        if (profile['answers'].get('pages',10) if profile else 10)!=count:raise ValueError('Profile page count changed')
        if count==13 and mode in config.CLOUD_MODES:extended_profile_gate(profile)
        if local_comfy:
            studio_local_bridge.require_profile(profile,refs,sys.modules[__name__])
            if studio_local_bridge.current_key(sys.modules[__name__])!=local_key:raise ValueError('Локал AI тохиргоо өөрчлөгдсөн.')
            if not own:
                with db() as c:current=c.execute("SELECT * FROM live_drafts WHERE id=? AND child_id=? AND topic_id=? AND kb_version=? AND state='READY'",(draft['id'],ch['id'],topic['topic_id'],local_key)).fetchone()
                if not current:raise ValueError('Үлгэрийн ноорог өөрчлөгдсөн.')
                studio_local_bridge.verify_draft(current,local_key)
                if current['plans']!=draft['plans'] or current['receipt']!=draft['receipt']:raise ValueError('Үлгэрийн ноорог өөрчлөгдсөн.')
        if own:plan=own_story_plan(b,profile,mode)
        personalization.gate(profile,mode,refs)
        companion=cast_policy.from_profile(profile)
        if companion:plan=cast_policy.apply(plan,companion)
        is_photo=bool(profile and profile['profile_mode']=='photo')
        if draft:
            with db() as c:prior=c.execute('SELECT order_id,idea FROM live_order_drafts WHERE draft_id=?',(draft['id'],)).fetchone()
            if prior:
                if prior['idea']!=idea:raise ValueError('This draft already has a selected idea')
                return order_view(u,prior['order_id'])
        if mode!='DEMO_FIXTURE':engine.capacity({'id':'draft-'+ch['id'],'mode':mode},15+int(is_photo)+count-10)
        fields={'mode':mode,'nickname':ch['nickname'],'age':ch['age'],'theme':topic['name'],'outfit':'Preserve original reference outfit' if is_photo else 'Fictional teal outfit','theme_code':'forest','consent':True,'synthetic_only':not profile or profile['fictional'],'external_consent':mode in config.CLOUD_MODES,'adult_operator':True}
        fields.update(personalization.description_order_fields(profile))
        o=engine.new(fields);i,t=o['id'],o['token']
        try:
            if is_photo:
                import base64
                for ref in refs:engine.upload(i,t,{'data':base64.b64encode(ref['data']).decode(),'synthetic_confirmed':bool(profile['fictional'])})
            else:engine.upload(i,t,{'fixture':True})
            rec=engine.load(i,t)
            if profile:
                rec['personalization']={'fictional':profile['fictional'],'mode':profile['profile_mode'],'source_asset_ids':[r['id'] for r in refs],'consent_version':profile['consent_version'],'guardian_consent_at':profile['guardian_consent_at']}
                if is_photo:
                    if rec['source_hashes']!=[r['sha256'] for r in refs]:raise ValueError('Reference snapshot mismatch')
                    rec['strict_character']=True
            if companion:rec['companion']=companion
            rec['plan']=engine.validate_plan(plan);rec['title']=plan['title'];rec['kb_version']=knowledge.KB['version'];rec['topic_id']=topic['topic_id'];rec['topic_snapshot']=topic;rec['source_snapshot']=[knowledge.SOURCES[x] for x in topic['source_ids']];rec['story_origin']='USER_WRITTEN' if own else 'AI_DRAFT' if draft else 'TEMPLATE_NON_AI';rec['draft_receipt']=json.loads(draft['receipt']) if draft else None
            if own and mode=='FREE_CF_BOOK':rec['cloud_illustration_consent']=True
            if mode != 'DEMO_FIXTURE':
                rec['continuity_policy']='W08_LOCKS_V1';rec['illustration_policy']='W09_ILLUSTRATION_V1'
            engine.save(rec)
            with db() as c:
                c.execute('INSERT INTO orders(id,user_id,child_id,engine_token,topic_id,idea,state,idempotency,price_mnt) VALUES (?,?,?,?,?,?,?,?,?)',(i,u['id'],ch['id'],t,topic['topic_id'],b['idea'],rec['state'],idem,payments.get_price(c)));audit(c,u['id'],i,'CREATE')
                if draft:c.execute('INSERT INTO live_order_drafts VALUES (?,?,?)',(draft['id'],i,idea))
        except Exception:
            engine.erase(i,t);raise
    return order_view(u,i)

def order_view(u,i):
    r=get_order(u,i);o=engine.load(i,r['engine_token']);p=engine.public(o)
    with db() as c:
        j=c.execute('SELECT id,action,state,error FROM jobs WHERE order_id=? ORDER BY rowid DESC LIMIT 1',(i,)).fetchone()
        retention=retention_policy.view(c,i,o['state'],r['payment_state'],now=now())
        scene_draft=scene_contract.view(c,o,engine.story_digest(o),character_qa.review_digest(o) if o.get('review_digest') else None) if u['role']=='admin' else None
        visual_qa=offline_visual_qa.view(c,o,scene_draft) if u['role']=='admin' else None
    result = {'id':i,'title':o['plan']['title'],'state':o['state'],'style':o.get('style_lock',{}).get('id'),'mode':o['mode'],'payment_state':r['payment_state'],'price_mnt':r['price_mnt'],'review_state':r['review_state'],'assets':p['assets'],'progress':p['progress'],'revision':p['revision'],'quality':o.get('quality'),'review_digest':o.get('review_digest'),'job':dict(j) if j else None,'guide':pipe.guide(i,r['engine_token'],r['topic_id']),'release_class':p['release_class'],'plan':o['plan'],'story_sha256':engine.story_digest(o),'story_ready':engine.story_ready(o),'book_preview_ready':engine.book_preview_ready(o),'preview_sha256':o['assets'].get('preview',{}).get('sha256'),'story_origin':o.get('story_origin','TEMPLATE_NON_AI'),'image_receipts':o.get('image_receipts',[]),'draft_receipt':o.get('draft_receipt'),'preview_phase':o.get('preview_phase'),'strict_character':bool(o.get('strict_character')),'detailed_character_review_required':character_qa.requires_detailed_review(o),'character_lock':o.get('character_lock'),'character_bible_ready':bool(o.get('character_bible')),'personalization_mode':o.get('personalization',{}).get('mode'),'print_preflight':o.get('assets',{}).get('print',{}).get('preflight'),'character_revision':character_revision.view(o,r),'preview_cover_repair_available':o.get('state')=='BOOK_PREVIEW_READY' and not o.get('preview_cover_repair') and o.get('mode')=='FREE_CF_BOOK' and o.get('synthetic_only') is True and o['plan']['cover_scene']=='A fictional young child holding a handmade paper bird with blue wings beside a sunny window, warm picture book art.','angle_repair':{'available':pipe.angle_repair_available(o),'status':o.get('angle_repair',{}).get('status'),'master_sha256':o.get('assets',{}).get('master',{}).get('sha256'),'angle_sha256':o.get('assets',{}).get('angle',{}).get('sha256')},'companion':o.get('companion'),'budget':cast_policy.budget(o,revision_available=character_revision.available(o,r)),'retention':retention,'scene_contract':scene_draft}


    if u['role']=='customer' and u['id']==r['user_id']:
        result['story_voice']=story_voice_contract.order_view(o)
    if u['role']=='admin':result['offline_visual_qa']=visual_qa
    else:result.pop('scene_contract',None)
    return result

def orders(u):
    with db() as c:
        ids=[r['id'] for r in c.execute('SELECT id FROM orders'+('' if u['role']=='admin' else ' WHERE user_id=?'),() if u['role']=='admin' else (u['id'],)).fetchall()]
    return [order_view(u,i) for i in ids]

def queue(u,i,action,b):
    with WRITE:return _queue(u,i,action,b)

def _queue(u,i,action,b):
    r=get_order(u,i);o=engine.load(i,r['engine_token']);state=o['state'];t=r['engine_token']
    if u['role']!='customer' or r['user_id']!=u['id']:raise PermissionError('Customer only')
    engine.generation_guard(o)
    cast_policy.gate(o.get('companion'),o['mode'])
    if o['mode']!='DEMO_FIXTURE' and b.get('confirm_api_calls') is not True:raise ValueError('Explicit live generation confirmation required')
    if action=='styles' and (state not in ('PHOTO_UPLOADED','PREVIEW_FAILED') or o.get('preview_phase')=='select'):raise ValueError('Preview not available')
    if action.startswith('style:') and (action[-1] not in pipe.STYLES or not (state=='STYLE_PREVIEW' or (state in ('PREVIEW_FAILED','CHARACTER_REVISION_PENDING') and o.get('preview_phase')=='select' and o.get('style_lock',{}).get('id')==action[-1]))):raise ValueError('Choose one available style')
    if action.startswith('style:') and len(o['plan']['pages'])==12 and o.get('strict_character') and not o.get('character_bible'):
        raise ValueError('Эхлээд дүрийн дэлгэрэнгүй мэдээллийг батална уу.')
    if action=='repair_preview_cover' and (state!='BOOK_PREVIEW_READY' or o.get('preview_approval_sha256') or o.get('preview_cover_repair') or o.get('mode')!='FREE_CF_BOOK' or o.get('synthetic_only') is not True):raise ValueError('Preview cover repair unavailable')
    if action=='repair_angle' and (not pipe.angle_repair_available(o) or b.get('revision')!=o['revision'] or b.get('master_sha256')!=o['assets']['master']['sha256'] or b.get('angle_sha256')!=o['assets']['angle']['sha256']):raise ValueError('Angle repair unavailable or character changed')
    if action in ('build','preview_book') and state not in ('APPROVED','BUILD_FAILED'):
        raise ValueError('Эхлээд дүрээ батална уу.')
    if action=='build' and r['payment_state'] not in payments.BUILD_OK:
        raise ValueError('Төлбөр эсвэл туршилтын зөвшөөрөл баталгаажаагүй.')
    if action=='preview_book' and r['payment_state']=='REFUNDED':
        raise ValueError('Төлбөр буцаагдсан захиалга.')
    if action in ('build','preview_book') and not engine.story_ready(o):raise ValueError('Эхлээд үлгэрийн эхийг батална уу.')
    if action=='preview_book' and (len(o['plan']['pages']) != 12 or engine.book_preview_ready(o)):
        raise ValueError('Урьдчилсан хувилбар үүсгэх боломжгүй.')
    if action=='build' and not engine.book_preview_ready(o):raise ValueError('Эхлээд урьдчилсан номыг батална уу.')
    if action not in ('styles','style:A','style:B','style:C','preview_book','build','repair_angle','repair_preview_cover'):raise ValueError('Unknown job')
    with WRITE,db() as c:
        try:
            j=uid();c.execute('INSERT INTO jobs(id,order_id,action,state,created,updated) VALUES (?,?,?,?,?,?)',(j,i,action,'QUEUED',now(),now()));audit(c,u['id'],i,'QUEUE:'+action)
        except sqlite3.IntegrityError:raise ValueError('Job already active') from None
    WAKE.set();return {'job_id':j,'state':'QUEUED'}

def work_one():
    with WRITE,db() as c:
        j=c.execute("SELECT * FROM jobs WHERE state='QUEUED' ORDER BY rowid LIMIT 1").fetchone()
        if not j:return False
        c.execute("UPDATE jobs SET state='RUNNING',updated=? WHERE id=?",(now(),j['id']));r=c.execute('SELECT * FROM orders WHERE id=?',(j['order_id'],)).fetchone()
    i,t,action=r['id'],r['engine_token'],j['action']
    try:
        engine.generation_guard(engine.load(i,t))
        if action=='styles':pipe.prepare_styles(i,t)
        elif action.startswith('style:'):pipe.select_style(i,t,action[-1])
        elif action=='repair_preview_cover':pipe.repair_book_preview_cover(i,t)
        elif action=='repair_angle':
            current=engine.load(i,t);pipe.repair_angle(i,t,current['revision'],current['assets']['master']['sha256'],current['assets']['angle']['sha256'])
        elif action in ('build','preview_book'):pipe.build_book(i,t,preview=action=='preview_book')
        else:raise ValueError('Unknown job')
        status,error='DONE',''
    except Exception as e:status,error='FAILED',str(e)[:150] if isinstance(e,(ValueError,RuntimeError)) else 'Job failed; explicit retry required'
    with WRITE,db() as c:
        o=engine.load(i,t);c.execute('UPDATE orders SET state=?,style=? WHERE id=?',(o['state'],o.get('style_lock',{}).get('id'),i));c.execute('UPDATE jobs SET state=?,error=?,updated=? WHERE id=?',(status,error,now(),j['id']))
    return True

def worker():
    while not STOP.is_set():
        if not work_one():WAKE.wait(1);WAKE.clear()

def action(u,i,b):
    with WRITE:return _action(u,i,b)

def _action(u,i,b):
    r=get_order(u,i);o=engine.load(i,r['engine_token']);a=b.get('action');t=r['engine_token']
    with WRITE:
        with db() as c:
            busy=c.execute("SELECT 1 FROM jobs WHERE order_id=? AND state IN ('QUEUED','RUNNING')",(i,)).fetchone()
        if busy:raise ValueError('Job active')
        if a=='execute_page10_single_trial':
            require_admin(u)
            import page10_trial
            return page10_trial.admin_action(u,r,o,b)
        elif a=='approve':
            if u['id']!=r['user_id']:raise PermissionError('Owner only')
            if b.get('approve') is not True:raise ValueError('Explicit approval required')
            character_revision.approval_guard(o,b)
            if o['mode']!='DEMO_FIXTURE':
                preview = ('cover','page01') if len(o['plan']['pages']) == 9 else ()
                for k in ('styleA','styleB','styleC','master','angle') + preview + (('sheet',) if o.get('strict_character') else ()):pipe.validated_asset(o,k)
            engine.approve(i,t,{'revision':b.get('revision'),'approve':True,'preview_review':b.get('preview_review'),'sheet_review':b.get('sheet_review')})
        elif a in ('request_character_revision','restore_character_original'):
            if u['role']!='customer' or u['id']!=r['user_id']:raise PermissionError('Owner only')
            if a=='request_character_revision':
                engine.generation_guard(o)
                character_revision.stage(o,r,b,pipe.validated_asset)
            else:character_revision.restore(o,b,pipe.validated_asset)
        elif a=='approve_character_bible':
            if u['id']!=r['user_id']:raise PermissionError('Owner only')
            if o['state']!='STYLE_PREVIEW' or not o.get('strict_character') or len(o['plan']['pages'])!=12 or o.get('character_bible'):
                raise ValueError('Энэ шатанд дүрийн мэдээллийг батлах боломжгүй.')
            fields = {'hair':140,'eyes':100,'mark':100,'outfit':200}
            submitted = b.get('details')
            if not isinstance(submitted,dict) or set(submitted)!=set(fields):
                raise ValueError('Дүрийн бүх мэдээллийг бөглөнө үү.')
            bible = {key:engine.safe_str(submitted[key],limit) for key,limit in fields.items()}
            bible.update(name=o['profile']['nickname'],age=o['profile']['age'])
            o['character_bible']=bible
            engine.save(o)
        elif a=='edit_story_text':
            if u['id']!=r['user_id']:raise PermissionError('Owner only')
            if len(o['plan']['pages'])!=12 or o['state']!='APPROVED' or any(k in o['assets'] for k in ('cover','page01','preview')):
                raise ValueError('Урьдчилсан зураг үүсэхээс өмнө зөвхөн өгүүлбэрийн найруулгыг засна.')
            if b.get('story_sha256')!=engine.story_digest(o):
                raise ValueError('Үлгэрийн шинэ төлөвийг дахин нээнэ үү.')
            texts=b.get('texts')
            if not isinstance(texts,list) or len(texts)!=12:
                raise ValueError('12 өгүүлэмж шаардлагатай.')
            old=json.loads(json.dumps(o['plan'],ensure_ascii=False))
            proposed=json.loads(json.dumps(old,ensure_ascii=False))
            for page,value in zip(proposed['pages'],texts):
                page['text']=engine.safe_str(value,190)
            proposed=engine.validate_plan(proposed)
            if proposed!=old:
                history=o.setdefault('story_text_history',[])
                if len(history)>=10:raise ValueError('Найруулгын хувилбарын дээд хэмжээ хүрсэн.')
                history.append({'plan':old,'sha256':engine.story_digest(o),'approved_sha256':o.get('story_approval_sha256'),'at':now()})
                o['plan']=proposed
                o.pop('story_approval_sha256',None)
                if isinstance(o.get('story_voice'),dict):
                    o['story_voice']['approved_binding']=None
                    o['story_voice']['provider_text_consent_binding']=None
                o['approval']['plan_sha256']=engine.story_digest(o)
                engine.save(o)
        elif a=='approve_story':
            if u['id']!=r['user_id']:raise PermissionError('Owner only')
            if o['state']!='APPROVED' or b.get('story_sha256')!=engine.story_digest(o):
                raise ValueError('Үлгэрийн одоогийн эхийг батална уу.')
            if len(o['plan']['pages'])==12 and o['mode'] in config.CLOUD_MODES:
                engine.generation_guard(o)
            o['story_approval_sha256']=b['story_sha256']
            engine.save(o)
        elif a=='stage_voice_contract':
            if u['role']!='customer' or u['id']!=r['user_id']:raise PermissionError('Owner only')
            if b.get('story_sha256')!=engine.story_digest(o) or o.get('story_approval_sha256')!=engine.story_digest(o):
                raise ValueError('Баталсан одоогийн зохиол шаардлагатай.')
            prior=o.get('story_voice') or {}
            revision=prior.get('revision',0)+1
            contract=story_voice_contract.compile_contract(o['plan']['title'],[p['text'] for p in o['plan']['pages']],
                b.get('assignments'),b.get('cast'),revision,b.get('pronunciations'),b.get('voice_effects'))
            plan_sha=story_voice_contract.current_for_order(o,contract)
            o['story_voice']={'revision':revision,'plan_sha256':plan_sha,'contract':contract,
                'approved_binding':None,'provider_text_consent_binding':None}
            engine.save(o)
        elif a=='approve_voice_contract':
            if u['role']!='customer' or u['id']!=r['user_id']:raise PermissionError('Owner only')
            info=story_voice_contract.order_view(o)
            if (info['status'] not in ('AWAITING_APPROVAL','APPROVED_FOR_PRIVATE_AUDITION') or
                b.get('binding_sha256')!=info['contract']['binding_sha256'] or
                b.get('confirm_cast') is not True or b.get('confirm_elevenlabs_text_only') is not True):
                raise ValueError('Одоогийн эх, дүрийн хоолой болон ElevenLabs-д зөвхөн текст илгээхийг тусад нь батална уу.')
            o['story_voice']['approved_binding']=b['binding_sha256']
            o['story_voice']['provider_text_consent_binding']=b['binding_sha256']
            engine.save(o)
        elif a=='approve_book_preview':
            if u['id']!=r['user_id']:raise PermissionError('Owner only')
            if o['state']!='BOOK_PREVIEW_READY' or not engine.story_ready(o):
                raise ValueError('Урьдчилсан ном бэлэн болоогүй.')
            preview = engine.asset(o,'preview')
            if b.get('preview_sha256') != engine.digest(preview.read_bytes()):
                raise ValueError('Урьдчилсан номын одоогийн хувилбарыг батална уу.')
            if o['mode']=='FREE_CF_BOOK':
                if b.get('visual_review') is not True:
                    raise ValueError('Урьдчилсан гурван зургийн харааны шалгалтыг батална уу.')
                for key in ('cover','page01','page02'):pipe.validated_asset(o,key)
                o['preview_visual_review_sha256']=b['preview_sha256']
            o['preview_approval_sha256']=b['preview_sha256']
            o['state']='APPROVED'
            engine.save(o)
        elif a=='authorize_pilot':
            if u['role']!='admin':raise PermissionError('Admin only')
            if o['state']!='APPROVED' or b.get('confirm_test_only') is not True:raise ValueError('Approve master first; no payment transaction')
            if r['payment_state'] in ('PAID','SANDBOX_PAID','REFUNDED'):raise ValueError('Order already has a payment record')
            with db() as c:c.execute("UPDATE orders SET payment_state='PILOT_AUTHORIZED' WHERE id=?",(i,));payments.cancel_open_for_order(c,i);audit(c,u['id'],i,'PILOT_AUTHORIZED_NO_PAYMENT')
        elif a=='finish_fixture':
            if u['role']!='admin':raise PermissionError('Admin only')
            if o['mode']!='DEMO_FIXTURE' or b.get('confirm_fixture_only') is not True:raise ValueError('Live quality review not accepted by this pilot')
            if not o.get('quality',{}).get('technical_pass'):raise ValueError('Technical QA failed')
            engine.finish(i,t,{'approve_book':True})
            with db() as c:c.execute("UPDATE orders SET review_state='FIXTURE_TECHNICAL_ONLY' WHERE id=?",(i,))
        elif a in ('create_scene_contract', 'save_scene_contract', 'draft_scene_repair', 'run_offline_visual_qa', 'save_offline_visual_review'):
            if u['role']!='admin':raise PermissionError('Admin only')
            with engine.LOCK,db() as c:
                # Review metadata only: never use the active regeneration path.
                o=engine.load(i,t)
                if o['state']!='BOOK_REVIEW':raise ValueError('Номын одоогийн үнэлгээ шаардлагатай.')
                c.execute('BEGIN IMMEDIATE')
                if a=='create_scene_contract':
                    if scene_contract.get(c,i):raise ValueError('Үзэгдлийн гэрээ аль хэдийн байна.')
                    seeded=scene_contract.seed(o,engine.story_digest(o))
                    scene_contract.save_draft(c,o,b|{'contract':seeded},engine.story_digest(o),u['id'],now())
                elif a=='save_scene_contract':
                    scene_contract.save_draft(c,o,b,engine.story_digest(o),u['id'],now())
                elif a in ('run_offline_visual_qa','save_offline_visual_review'):
                    offline_visual_qa.save(c,o,b,engine.asset,u['id'],now(),review=a=='save_offline_visual_review')
                else:
                    scene_contract.save_repair(c,o,b,engine.story_digest(o),character_qa.review_digest(o),u['id'],now())
        elif a=='repair':
            if u['role']!='admin':raise PermissionError('Admin only')
            pipe.repair(i,t,b)
        elif a=='finish_live':
            if u['role']!='admin':raise PermissionError('Admin only')
            illustration_store.require_quality_for_release(o)
            if o['mode']=='DEMO_FIXTURE' or b.get('confirm_pilot_only') is not True:raise ValueError('Explicit synthetic pilot review required')
            for k in ('flipbook','guide'):engine.asset(o,k)
            for k in character_qa.page_keys(len(o['plan']['pages'])):pipe.validated_asset(o,k)
            engine.finish(i,t,{'approve_book':True,'review_digest':b.get('review_digest'),'review':b.get('review'),'character_review':b.get('character_review')})
            with db() as c:c.execute("UPDATE orders SET review_state='OPERATOR_PILOT_REVIEW_ONLY' WHERE id=?",(i,))
        elif a=='delete':
            if u['id']!=r['user_id']:raise PermissionError('Owner only')
            engine.erase(i,t)
            with db() as c:payments.cancel_open_for_order(c,i);c.execute('DELETE FROM orders WHERE id=?',(i,));audit(c,u['id'],i,'DELETE_ORDER')
            return {'state':'DELETED'}
        else:raise ValueError('Unknown action')
        with db() as c:c.execute('UPDATE orders SET state=? WHERE id=?',(engine.load(i,t)['state'],i));audit(c,u['id'],i,a)
    return order_view(u,i)

def withdraw_consent(u,i):
    """Guardian withdraws consent: erase every order file/row, photo, draft, questionnaire and the child profile.
    Settled invoices stay as financial records (order id, amount, reference; no child data). Safe to retry after a failure."""
    if u['role']!='customer':raise PermissionError('Customer only')
    child(u,i)
    with WRITE:
        with db() as c:
            if c.execute("SELECT 1 FROM live_drafts WHERE child_id=? AND state='RUNNING'",(i,)).fetchone():raise ValueError('Draft in progress')
            if c.execute("SELECT 1 FROM jobs j JOIN orders o ON o.id=j.order_id WHERE o.child_id=? AND j.state IN ('QUEUED','RUNNING')",(i,)).fetchone():raise ValueError('Job active; wait for it to finish')
            rows=c.execute('SELECT id,engine_token FROM orders WHERE child_id=?',(i,)).fetchall()
        for r in rows:
            engine.erase(r['id'],r['engine_token'])
            with db() as c:payments.cancel_open_for_order(c,r['id']);c.execute('DELETE FROM orders WHERE id=?',(r['id'],));audit(c,u['id'],r['id'],'CONSENT_WITHDRAWN_ORDER_ERASED')
        with db() as c:c.execute('DELETE FROM children WHERE id=?',(i,))
    return {'state':'CONSENT_WITHDRAWN_ERASED','orders_erased':len(rows)}

def pay_invoice(u,order_id,provider):
    with WRITE,db() as c:
        o=get_order(u,order_id);return payments.create_invoice(c,u,o,provider)

def delete_child(u,i):
    child(u,i)
    with WRITE,db() as c:
        if c.execute('SELECT 1 FROM orders WHERE child_id=?',(i,)).fetchone():raise ValueError('Delete child orders first')
        if c.execute("SELECT 1 FROM live_drafts WHERE child_id=? AND state='RUNNING'",(i,)).fetchone():raise ValueError('Draft in progress')
        c.execute('DELETE FROM children WHERE id=?',(i,))
    return {'state':'DELETED'}

STATIC={'/quality.js':('quality.js','application/javascript; charset=utf-8'),'/':('site.html','text/html; charset=utf-8'),'/site.js':('site.js','application/javascript; charset=utf-8'),'/site.css':('site.css','text/css; charset=utf-8'),'/studio':('studio.html','text/html; charset=utf-8'),'/studio.js':('studio.js','application/javascript; charset=utf-8'),'/studio.css':('studio.css','text/css; charset=utf-8'),'/mark.svg':('mark.svg','image/svg+xml')}
STATIC['/continuity.js']=('continuity.js','application/javascript; charset=utf-8')
STATIC['/illustration.js']=('illustration.js','application/javascript; charset=utf-8')
STATIC['/photo-characters']=('photo-characters.html','text/html; charset=utf-8')
STATIC['/photo-characters.css']=('photo-characters.css','text/css; charset=utf-8')
STATIC['/photo-characters.js']=('photo-characters.js','application/javascript; charset=utf-8')
STATIC['/private-photo-cast']=('private-photo-cast.html','text/html; charset=utf-8')
STATIC['/private-photo-cast.js']=('private-photo-cast.js','application/javascript; charset=utf-8')
STATIC['/colab-cast-review.js']=('colab-cast-review.js','application/javascript; charset=utf-8')
PHOTO_CHARACTER_CSP="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
MEDIA={'/media/style-a.png':'samples/integrated_fixture/STYLE_A_NON_AI.png','/media/style-b.png':'samples/integrated_fixture/STYLE_B_NON_AI.png','/media/style-c.png':'samples/integrated_fixture/STYLE_C_NON_AI.png'}
FLIP_CSP="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

def _frame_policy():
    # Default stays clickjacking-closed. STORY_PREVIEW only relaxes framing so the operator console can show this local app.
    if os.getenv('STORY_PREVIEW')=='1':
        return None,"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors *; base-uri 'none'; form-action 'self'"
    return 'DENY',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"

def require_admin(u):
    if u['role']!='admin':raise PermissionError('Admin only')

def admin_users(u):
    require_admin(u)
    with db() as c:return [{'id':r['id'],'username':r['username'],'role':r['role']} for r in c.execute('SELECT id,username,role FROM users ORDER BY username')]

def admin_audit(u):
    require_admin(u)
    with db() as c:return [{'actor':r['actor'],'order_id':r['order_id'],'action':r['action'],'created':r['created']} for r in c.execute('SELECT actor,order_id,action,created FROM audit ORDER BY id DESC LIMIT 80')]

def admin_overview(u):
    """Operator totals only. No nicknames, no questionnaires, no reference photos."""
    require_admin(u)
    with db() as c:
        users={r['role']:r['n'] for r in c.execute('SELECT role,COUNT(*) n FROM users GROUP BY role')}
        orders=[{'state':r['state'],'payment_state':r['payment_state'],'n':r['n']} for r in c.execute('SELECT state,payment_state,COUNT(*) n FROM orders GROUP BY state,payment_state')]
        invoices=[{'state':r['state'],'amount_mnt':r['amt'],'n':r['n']} for r in c.execute('SELECT state,COALESCE(SUM(amount_mnt),0) amt,COUNT(*) n FROM invoices GROUP BY state')]
        jobs={r['state']:r['n'] for r in c.execute('SELECT state,COUNT(*) n FROM jobs GROUP BY state')}
        retention=retention_policy.summary(c,now=now())
    usage={'attempts':{},'cloud_stop':False,'draft_states':[],'image_receipt_count':0}
    try:
        raw=provider_usage.collect(config.DATA)
        usage={'attempts':raw.get('attempts') or {},'cloud_stop':bool(raw.get('cloud_stop')),'draft_states':[d.get('state') for d in raw.get('drafts') or []],'image_receipt_count':len(raw.get('images') or [])}
    except Exception:pass
    return {'users':users,'orders':orders,'invoices':invoices,'jobs':jobs,'usage':usage,'retention':retention,'kb':{'version':knowledge.KB['version'],'topics':len(knowledge.TOPICS),'sources':len(knowledge.SOURCES),'claims':len(knowledge.CLAIMS),'review':'NOT_REVIEWED'},'research_quarantine':{'status':research_quarantine.public()['status'],'promotion_allowed':False,'human_review':'NOT_REVIEWED'},'print_commercial_ready':False,'print_spec':{'trim_mm':210,'bleed_mm':3,'safe_mm':10,'target_dpi':300},'live_ready':config.live_ready(),'qpay':'LIVE_PAYMENT_BLOCKED','audio':'BLOCKED','messenger':'NOT_STARTED','pages_20_30':'NOT_SUPPORTED','postgres':'NOT_MIGRATED','tls':'NOT_STARTED','production':'NO-GO','admin_source_photo_access':False}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,status,body,ct='application/json; charset=utf-8',cookie=None,attachment=None,csp=None):
        frame,default=_frame_policy();policy=csp or default
        self.send_response(status);self.send_header('Content-Type',ct);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
        if frame:self.send_header('X-Frame-Options',frame)
        self.send_header('Content-Security-Policy',policy)
        if cookie:self.send_header('Set-Cookie',cookie+('; Secure' if codespace_security.active() else ''))
        if attachment:self.send_header('Content-Disposition',f'attachment; filename="{attachment}"')
        elif attachment is None and ct.startswith('application/pdf'):self.send_header('Content-Disposition','inline')
        self.end_headers();self.wfile.write(body)
    def j(self,status,data,**kw):self.respond(status,json.dumps(data,ensure_ascii=False).encode(),**kw)
    def guard(self):
        host=(self.headers.get('Host') or '').strip().lower()
        if codespace_security.active():
            return codespace_security.guard(host,self.headers.get('Origin'),self.command,self.client_address[0],self.headers.get('X-Story-Local'),PORT,self.headers.get('Sec-Fetch-Site'),self.headers.get('Sec-Fetch-Mode'),self.headers.get('Sec-Fetch-Dest'))
        local={f'127.0.0.1:{PORT}',f'localhost:{PORT}','127.0.0.1','localhost',f'[::1]:{PORT}','::1'}
        preview=os.getenv('STORY_PREVIEW')=='1'
        loopback=self.client_address[0] in ('127.0.0.1','::1')
        if host not in local and not (preview and loopback):raise PermissionError('Localhost only')
        origin=self.headers.get('Origin')
        allowed=(f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}')
        if origin and origin not in allowed:
            if not (preview and loopback and re.fullmatch(r'https?://[A-Za-z0-9._:-]+',origin)):raise PermissionError('Origin denied')
        if self.command=='POST' and self.headers.get('X-Story-Local')!='1':raise PermissionError('Local request header required')
    def body(self):
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=65536 or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('Invalid body')
        b=json.loads(self.rfile.read(n));
        if not isinstance(b,dict):raise ValueError('Object required')
        return b
    def token(self):
        c=SimpleCookie();c.load(self.headers.get('Cookie',''));return c['story_session'].value if 'story_session' in c else ''
    def route(self):
        self.guard();p=urlsplit(self.path).path;method=self.command
        if method=='GET' and p in STATIC:
            f,ct=STATIC[p];return self.respond(200,(ROOT/'static'/f).read_bytes(),ct,csp=PHOTO_CHARACTER_CSP if p=='/photo-characters' else None)
        if method=='GET' and p in MEDIA:
            rel=MEDIA[p];return self.respond(200,(ROOT/rel).read_bytes(),'image/png')
        if method=='GET' and p=='/api/health':return self.j(200,{'status':'ok','release':'EXEC05_PERSONALIZATION_PILOT','site_release':'EXEC07','live_ready':config.ready('FREE_CF_BOOK'),'live_mode':'FREE_CF_BOOK','extended_cloud_ready':config.extended_cloud_ready(),'cloud_image_only_pilot':config.PRIVATE_FLUX_PILOT,'kb_version':knowledge.KB['version'],'sources':len(knowledge.SOURCES),'topics':len(knowledge.TOPICS),'external_paid_calls':False,'scene3d_preview_enabled':os.getenv('STORY_SCENE3D_PILOT_PREVIEW')=='1' and private_photo_cast.local_context(),'description_only':config.DESCRIPTION_ONLY,'real_photo_storage_ready':not config.DESCRIPTION_ONLY and config.PRIVATE_PHOTO_STORAGE_CONFIRMED,'real_local_ready':config.real_local_ready(),'local_qwen_ready':config.local_ready('LOCAL_QWEN'),'local_flux_ready':config.local_ready('LOCAL_FLUX'),'local_comfy_requested':config.comfy_requested(),'local_comfy_configured':config.comfy_requested() and config.local_ready('LOCAL_FLUX'),'local_comfy_live_probe':'NOT_RUN','print_commercial_ready':False,'payment_sandbox':config.PAYMENT_SANDBOX,'bank_configured':bool(config.BANK_INSTRUCTIONS),'demo_admin':({'username':'studio_admin','password':os.getenv('STORY_PREVIEW_ADMIN_PASSWORD',''),'scope':'LOCAL_PREVIEW_ONLY_NOT_PRODUCTION'} if os.getenv('STORY_PREVIEW')=='1' and os.getenv('STORY_PREVIEW_ADMIN_PASSWORD') else None)})
        if method=='GET' and p=='/api/packages':return self.j(200,pricing_catalog.public_catalog())
        if method=='POST' and p=='/api/signup':
            b=self.body();SIGNUP_LIMIT.check('signup');create_user(b.get('username'),b.get('password'));SIGNUP_LIMIT.fail('signup');return self.j(201,{'status':'created'})
        if method=='POST' and p=='/api/login':
            b=self.body();t=login(b.get('username'),b.get('password'));return self.j(200,session(t),cookie=f'story_session={t}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200')
        u=session(self.token())
        if method=='POST' and p=='/api/logout':
            self.body()
            with db() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(sha(self.token()),))
            return self.j(200,{'status':'logged_out'},cookie='story_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0')
        if method=='GET' and p=='/api/me':return self.j(200,u)
        if p=='/api/private-photo-cast' or p.startswith('/api/private-photo-cast/'):
            # No public proxy, preview, or cloud session may use this private workflow.
            if (self.client_address[0] not in ('127.0.0.1','::1')
                    or self.headers.get('Forwarded') or self.headers.get('X-Forwarded-For')
                    or self.headers.get('X-Forwarded-Host')):
                raise PermissionError('Local private cast only')
            return self.private_cast_route(u,p,method)
        colab_match=re.fullmatch(r'/api/admin/colab-pilot/([a-f0-9]{32})(?:/(reference\.png|scene\.png|motion\.mp4|report\.json))?',p)
        if method=='GET' and colab_match:
            require_admin(u)
            if (os.getenv('STORY_COLAB_PILOT_PREVIEW')!='1' or not private_photo_cast.local_context()
                or self.client_address[0] not in ('127.0.0.1','::1')
                or any(self.headers.get(h) for h in ('Forwarded','X-Forwarded-For','X-Forwarded-Host'))):
                raise PermissionError('Local fictional GPU preview only')
            import colab_pilot_import as ci
            pid,name=colab_match.groups();store=config.DATA/'colab-pilots'
            if store.is_symlink():raise ValueError('Invalid pilot store')
            root=store/pid
            if name=='report.json':return self.j(200,ci.preview_report(root))
            if name:return self.respond(200,ci.preview_asset(root,name),'video/mp4' if name=='motion.mp4' else 'image/png')
            return self.respond(200,ci.comparison_html(root),'text/html; charset=utf-8',
                csp="default-src 'none'; style-src 'self'; img-src 'self'; media-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        cast_pilot=re.fullmatch(r'/api/admin/colab-cast-pilot/([a-f0-9]{32})/(image-preview|video-preview)(?:/(rabbit\.png|fox\.png|before\.png|after\.png|motion\.mp4|report\.json|review))?',p)
        if cast_pilot:
            require_admin(u)
            if (os.getenv('STORY_COLAB_PILOT_PREVIEW')!='1' or not private_photo_cast.local_context()
                or self.client_address[0] not in ('127.0.0.1','::1')
                or any(self.headers.get(h) for h in ('Forwarded','X-Forwarded-For','X-Forwarded-Host'))):
                raise PermissionError('Local fictional GPU research only')
            import colab_cast_import as ci
            pid,stage,name=cast_pilot.groups();store=config.DATA/'colab-cast-pilots'
            if store.is_symlink():raise ValueError('Invalid pilot store')
            root=store/pid
            if method=='POST' and name=='review':
                body=self.body()
                if body.get('stage')!=stage:raise ValueError('Review stage mismatch')
                with WRITE:return self.j(200,ci.record_review(root,body))
            if method!='GET' or name=='review':raise ValueError('Invalid research request')
            if name=='report.json':return self.j(200,ci.report_view(root,stage))
            if name:return self.respond(200,ci.asset(root,stage,name),'video/mp4' if name=='motion.mp4' else 'image/png')
            return self.respond(200,ci.comparison_html(root,stage),'text/html; charset=utf-8',
                csp="default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self'; media-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        scene3d=re.fullmatch(r'/api/admin/scene3d-pilot/([a-f0-9]{32})/preview(?:/(start\.png|handoff\.png|end\.png|motion\.mp4|report\.json|review))?',p)
        if scene3d or p=='/api/admin/scene3d-pilot':
            require_admin(u)
            if (os.getenv('STORY_SCENE3D_PILOT_PREVIEW')!='1' or not private_photo_cast.local_context()
                or self.client_address[0] not in ('127.0.0.1','::1')
                or any(self.headers.get(h) for h in ('Forwarded','X-Forwarded-For','X-Forwarded-Host'))):
                raise PermissionError('Local fictional 3D research only')
            import scene3d_pilot as sp
            store=config.DATA/'scene3d-pilots'
            if store.is_symlink():raise ValueError('Invalid pilot store')
            if not scene3d:
                if method!='GET':raise ValueError('Invalid research request')
                return self.j(200,{'jobs':sp.list_jobs(store),'release_allowed':False})
            pid,name=scene3d.groups()
            root=store/pid
            if method=='POST' and name=='review':
                body=self.body()
                with WRITE:return self.j(200,sp.record_review(root,body))
            if method!='GET' or name=='review':raise ValueError('Invalid research request')
            if name=='report.json':return self.j(200,sp.report_view(root))
            if name:return self.respond(200,sp.asset(root,name),'video/mp4' if name=='motion.mp4' else 'image/png')
            return self.respond(200,sp.comparison_html(root),'text/html; charset=utf-8',
                csp="default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self'; media-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        lip=re.fullmatch(r'/api/admin/lipsync-pilot/([a-f0-9]{32})(?:/(motion\.mp4|receipt\.json))?',p)
        if method=='GET' and lip:
            require_admin(u)
            if (os.getenv('STORY_LIPSYNC_PILOT_PREVIEW')!='1' or not private_photo_cast.local_context()
                or self.client_address[0] not in ('127.0.0.1','::1')
                or any(self.headers.get(h) for h in ('Forwarded','X-Forwarded-For','X-Forwarded-Host'))):
                raise PermissionError('Local fictional lip-sync preview only')
            import studio_lipsync_pilot as lp
            pid,name=lip.groups()
            store=config.DATA/'lipsync-pilots'
            if store.is_symlink():raise ValueError('Invalid preview store')
            report,video=lp.preview(store/pid)
            if name=='motion.mp4':return self.respond(200,video,'video/mp4')
            if name=='receipt.json':return self.j(200,report)
            return self.respond(200,lp.comparison_html(report,'/api/admin/lipsync-pilot/'+pid),
                'text/html; charset=utf-8',csp="default-src 'none'; style-src 'self'; media-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        film3d=re.fullmatch(r'/api/admin/film3d-preview/([a-f0-9]{32})/(motion\.mp4|report\.json)',p)
        if film3d:
            require_admin(u)
            if (method!='GET' or os.getenv('STORY_FILM3D_PREVIEW')!='1' or not private_photo_cast.local_context()
                or self.client_address[0] not in ('127.0.0.1','::1')
                or any(self.headers.get(h) for h in ('Forwarded','X-Forwarded-For','X-Forwarded-Host'))):
                raise PermissionError('Local private previsualization only')
            import film3d_preview as fp
            store=config.DATA/'film3d-previews'
            if store.is_symlink():raise ValueError('Invalid preview store')
            pid,name=film3d.groups()
            report,video=fp.preview(store/pid)
            if name=='report.json':return self.j(200,report)
            return self.respond(200,video,'video/mp4')
        trial_match=re.fullmatch(r'/api/admin/page10-trial/([a-f0-9]{32})',p)
        if method=='GET' and trial_match:
            require_admin(u)
            import page10_trial
            record=get_order(u,trial_match.group(1))
            original=engine.load(record['id'],record['engine_token'])
            return self.respond(200,page10_trial.comparison_html(u,original),'text/html; charset=utf-8',csp=page10_trial.COMPARISON_CSP)
        if p.startswith('/api/admin/illustration/'):
            require_admin(u);parts=p.removeprefix('/api/admin/illustration/').split('/')
            if method=='GET' and len(parts)==3 and parts[1]=='sheet':
                with db() as c:return self.respond(200,illustration_store.sheet_bytes(c,u,parts[0],parts[2],wire=parse_qs(urlsplit(self.path).query).get('wire',['1'])==['1']),'image/png')
            if len(parts)!=1:raise ValueError('Invalid illustration path')
            if method=='GET':
                with db() as c:return self.j(200,illustration_store.view(c,u,parts[0]))
            if method=='POST':
                body=self.body()
                with WRITE,engine.LOCK,db() as c:return self.j(200,illustration_store.update(c,u,parts[0],body,now()))
            raise ValueError('Unknown illustration method')
        if p.startswith('/api/admin/continuity/'):
            require_admin(u)
            key=p.removeprefix('/api/admin/continuity/')
            if method=='GET':
                with db() as c:return self.j(200,continuity_store.view(c,u,key))
            if method=='POST':
                body=self.body()
                with WRITE,engine.LOCK,db() as c:return self.j(200,continuity_store.update(c,u,key,body,now()))
            raise ValueError('Unknown continuity method')
        if p=='/api/admin/quality' or p.startswith('/api/admin/quality/'):
            require_admin(u)
            if method=='GET' and p=='/api/admin/quality':
                with db() as c:return self.j(200,product_quality.view(c,u))
            if method=='GET' and p.startswith('/api/admin/quality/image/'):
                key=p.removeprefix('/api/admin/quality/image/')
                return self.respond(200,product_quality.image_bytes(key),'image/png')
            if method=='POST':
                body=self.body()
                with WRITE,db() as c:
                    if p=='/api/admin/quality/import':result=product_quality.import_reviews(c,u,now())
                    elif p=='/api/admin/quality/review':result=product_quality.save_review(c,u,body,now())
                    elif p=='/api/admin/quality/story-review':result=product_quality.story_review.save(c,u,body,now())
                    elif p=='/api/admin/quality/draft':result=product_quality.draft(c,u,body,now())
                    elif p=='/api/admin/quality/plan':result=product_quality.draft(c,u,body,now(),plan=True)
                    else:raise ValueError('Unknown quality action')
                return self.j(200,result)
            raise ValueError('Unknown quality action')
        if method=='GET' and p=='/api/topics':return self.j(200,{'topics':knowledge.topics(int(parse_qs(urlsplit(self.path).query).get('age',['3'])[0])),'sources':list(knowledge.SOURCES.values())})
        if method=='GET' and p=='/api/research/quarantine':return self.j(200,research_quarantine.public())
        if method=='GET' and p=='/api/children':
            with db() as c:ids=[x['id'] for x in c.execute('SELECT id FROM children WHERE user_id=?',(u['id'],))]
            return self.j(200,[child_view(u,i) for i in ids])
        if method=='POST' and p=='/api/children':return self.j(201,child_add(u,self.body()))
        if method=='GET' and p=='/api/orders':return self.j(200,orders(u))
        if method=='POST' and p=='/api/orders':return self.j(201,order_add(u,self.body()))
        if method=='GET' and p=='/api/payments/providers':return self.j(200,{'providers':payments.provider_status()})
        if method=='GET' and p=='/api/price':
            with db() as c:return self.j(200,{'price_mnt':payments.get_price(c)})
        if p=='/api/admin/price':
            if u['role']!='admin':raise PermissionError('Admin only')
            if method=='POST':
                b=self.body()
                with WRITE,db() as c:payments.set_price(c,u,b.get('price_mnt'));audit(c,u['id'],'-','PRICE_SET')
            with db() as c:return self.j(200,{'price_mnt':payments.get_price(c)})
        if method=='GET' and p=='/api/admin/invoices':
            if u['role']!='admin':raise PermissionError('Admin only')
            with db() as c:return self.j(200,payments.list_all(c))
        if method=='GET' and p=='/api/admin/users':return self.j(200,{'users':admin_users(u)})
        if method=='GET' and p=='/api/admin/audit':return self.j(200,{'audit':admin_audit(u)})
        if method=='GET' and p=='/api/admin/overview':return self.j(200,admin_overview(u))
        if method=='GET' and p=='/api/admin/evidence-review':
            require_admin(u)
            import evidence_exec09
            q=parse_qs(urlsplit(self.path).query,keep_blank_values=True)
            if set(q)-{'age_months','reading_stage'} or any(len(v)!=1 for v in q.values()):raise ValueError('Invalid review query')
            m=int(q['age_months'][0]) if 'age_months' in q else None
            if m is None and 'reading_stage' in q:raise ValueError('Age required for reading stage')
            return self.j(200,evidence_exec09.review_response(m,q.get('reading_stage',[None])[0]))
        m=re.fullmatch(r'/api/orders/([a-f0-9]{32})/invoice',p)
        if m:
            i=m.group(1)
            if method=='GET':
                with db() as c:return self.j(200,payments.for_order(c,u,get_order(u,i)))
            if method=='POST':b=self.body();return self.j(201,pay_invoice(u,i,b.get('provider')))
        m=re.fullmatch(r'/api/invoices/([a-f0-9]{32})/(cancel|refund|confirm-bank|confirm-sandbox|refund-decision)',p)
        if m and method=='POST':
            k,a=m.groups();b=self.body()
            with WRITE,db() as c:
                if a=='cancel':return self.j(200,payments.cancel_invoice(c,u,k))
                if a=='refund':return self.j(200,payments.request_refund(c,u,k,b.get('reason')))
                if a=='confirm-bank':return self.j(200,payments.confirm_bank(c,u,k,b.get('bank_txn'),b.get('amount_mnt')))
                if a=='confirm-sandbox':return self.j(200,payments.confirm_sandbox(c,u,k))
                return self.j(200,payments.decide_refund(c,u,k,b.get('approve'),b.get('note','')))
        m=re.fullmatch(r'/api/children/([a-f0-9]{32})/(ideas|live-ideas|local-ideas|delete|photos|withdraw-consent)',p)
        if m and method=='POST':
            i,a=m.groups();ch=child(u,i)
            if a=='photos':
                n=int(self.headers.get('Content-Length','0'));ct=self.headers.get('Content-Type','').split(';')[0]
                if not 0<n<=config.MAX_UPLOAD or ct not in ('image/jpeg','image/png','image/webp'):raise ValueError('Still image, max 5 MiB required')
                return self.j(201,add_photo(u,i,self.rfile.read(n),self.headers.get('X-Photo-Single-Child')=='1'))
            b=self.body()
            if a=='delete':return self.j(200,delete_child(u,i))
            if a=='withdraw-consent':return self.j(200,withdraw_consent(u,i))
            if a=='live-ideas':return self.j(200,make_draft(u,ch,b))
            if a=='local-ideas':return self.j(200,studio_local_bridge.make_local_draft(u,ch,b,sys.modules[__name__]))
            with db() as c:profile=personalization.get(c,i)
            interest=b.get('interest',profile['answers']['interest'] if profile else None)
            if interest is not None and interest not in personalization.INTERESTS:raise ValueError('Invalid interest')
            return self.j(200,knowledge.ideas(ch['nickname'],ch['age'],b.get('topic_id'),interest=interest))
        m=re.fullmatch(r'/api/children/([a-f0-9]{32})/photos/([a-f0-9]{32})(/delete)?',p)
        if m:
            i,k,delete=m.groups()
            if method=='GET' and not delete:return self.respond(200,photo_get(u,i,k),'image/png')
            if method=='POST' and delete:self.body();return self.j(200,photo_delete(u,i,k))
        m=re.fullmatch(r'/api/orders/([a-f0-9]{32})(?:/(job|action|asset)/?([a-zA-Z0-9]*))?',p)
        if m:
            i,a,key=m.groups();r=get_order(u,i);t=r['engine_token'];o=engine.load(i,t)
            if method=='GET' and not a:return self.j(200,order_view(u,i))
            if method=='POST' and a=='job':
                b=self.body();return self.j(202,queue(u,i,b.get('action',''),b))
            if method=='POST' and a=='action':return self.j(200,action(u,i,self.body()))
            if method=='GET' and a=='asset':
                if key=='epub':
                    if not studio_epub.available(o,r):raise PermissionError('EPUB release or payment pending')
                    source=engine.asset(o,'flipbook').read_bytes()
                    return self.respond(200,studio_epub.export(source,o,r),'application/epub+zip',attachment='story.epub')
                archived=re.fullmatch(r'(original|revised)(master|angle)',key)
                if archived:
                    if r['payment_state']=='REFUNDED' and u['role']!='admin':raise PermissionError('Refunded order')
                    variant,asset_key=archived.groups();snapshot=character_revision.archived_order(o,variant)
                    path=pipe.validated_asset(snapshot,asset_key)
                    return self.respond(200,path.read_bytes(),snapshot['assets'][asset_key].get('content_type','image/png'))
                if not re.fullmatch(r'style[ABC]|master|angle|sheet|cover|page(?:0[1-9]|1[0-2])|book|print|printproof|flipbook|guide|preview',key):raise PermissionError('Invalid asset')
                technical_print = key=='printproof'
                if technical_print:
                    if not reader_access.print_proof_available(o,r):raise PermissionError('Technical print proof unavailable')
                    key='print'
                final_asset=key in ('book','print','flipbook','guide') or (o['state']=='READY' and (key=='cover' or key.startswith('page')))
                if final_asset and u['role']!='admin' and not retention_policy.book_available(o['state'],r['payment_state']):raise PermissionError('Book review or payment pending')
                if key=='print' and not technical_print and len(o['plan']['pages'])==12 and u['role']!='admin':
                    proof = o['assets'].get('print',{}).get('preflight',{})
                    if not (proof.get('preflight_pass') and proof.get('printer_validated')):
                        raise PermissionError('Хэвлэлийн баталгаажуулалт хүлээгдэж байна.')
                if r['payment_state']=='REFUNDED' and u['role']!='admin':raise PermissionError('Refunded order')
                preview_image=(o['state']=='BOOK_PREVIEW_READY' and len(o['plan']['pages'])==12
                               and key in ('cover','page01','page02'))
                if key.startswith('page') and key!='page01' and not preview_image and o['state'] not in ('BOOK_REVIEW','READY'):
                    raise PermissionError('Page not ready')
                if (key=='cover' or key.startswith('page')) and len(o['plan']['pages'])==12 and o['state']!='READY' and u['role']!='admin' and not preview_image:
                    raise PermissionError('Урьдчилсан PDF-ийг үзнэ үү.')
                path=pipe.validated_asset(o,key) if preview_image else engine.asset(o,key)
                raw=path.read_bytes()
                ct='application/pdf' if key in ('book','print','guide','preview') else 'text/html; charset=utf-8' if key=='flipbook' else o['assets'][key].get('content_type','image/png')
                inline=parse_qs(urlsplit(self.path).query).get('inline',[''])[0]=='1' and key in ('book','print','flipbook','guide','preview')
                # Offline reader includes script. Default is download. Inline reader is our own generated HTML, not customer HTML.
                name={'flipbook':'story.html','book':'story.pdf','print':'story-print.pdf','preview':'story-preview.pdf','guide':'parent-guide.pdf'}.get(key)
                if key=='flipbook' and inline and o['state']=='READY' and r['payment_state']!='REFUNDED':
                    raw=reader_access.online_controls(raw,i,o,r)
                if technical_print:
                    name='story-print-technical-proof.pdf';inline=False
                return self.respond(200,raw,ct,attachment=None if inline else name,csp=FLIP_CSP if key=='flipbook' and inline else None)
        return self.j(404,{'error':'Not found'})
    def private_cast_route(self,u,p,method):
        prefix='/api/private-photo-cast'
        if p==prefix+'/status' and method=='GET':
            private_photo_cast.check_customer(u,destructive=True)
            return self.j(200,private_photo_cast.status()|{'story_text_enabled':private_photo_story.text_enabled(),'story_text_model':'qwen3:4b (offline only)'}|private_story_media.status())
        if p==prefix:
            with WRITE,db() as c:
                if method=='GET':return self.j(200,private_photo_cast.list_projects(c,u))
                if method=='POST':return self.j(201,private_photo_cast.create(c,u,self.body()))
        m=re.fullmatch(prefix+r'/([a-f0-9]{32})(?:/(.*))?',p)
        if not m:raise ValueError('Invalid private cast path')
        pid,rest=m.groups()
        with WRITE,db() as c:
            if method=='GET' and rest is None:return self.j(200,private_photo_cast.view(c,u,pid))
            if rest=='story' and method=='GET':
                private_photo_cast.project(c,u,pid)
                row=c.execute('SELECT 1 FROM photo_stories WHERE project_id=?',(pid,)).fetchone()
                return self.j(200,private_photo_story.view(c,u,pid) if row else None)
            if rest in ('story/generate','story/edit','story/review','story/repair','story/approve') and method=='POST':
                action=rest.split('/')[-1];b=self.body()
                return self.j(200,getattr(private_photo_story,action)(c,u,pid,b))
            if rest=='story/media' and method=='GET':
                return self.j(200,private_story_media.view(c,u,pid))
            if rest in ('story/media/suggest','story/media/setup','story/media/approve') and method=='POST':
                fn={'suggest':private_story_media.suggest,'setup':private_story_media.setup,'approve':private_story_media.approve}[rest.split('/')[-1]]
                return self.j(200,fn(c,u,pid,self.body()))
            if rest=='story/media/audiobook.mp3' and method=='GET':
                return self.respond(200,private_story_media.audiobook(c,u,pid),'audio/mpeg',attachment='my-story.mp3')
            if rest in ('story/media/movie/assemble','story/media/movie/approve') and method=='POST':
                fn=private_story_media.assemble_movie if rest.endswith('/assemble') else private_story_media.approve_movie
                return self.j(200,fn(c,u,pid,self.body()))
            if rest=='story/media/film-preview.mp4' and method=='GET':
                return self.respond(200,private_story_media.movie(c,u,pid,preview=True),'video/mp4')
            if rest=='story/media/film.mp4' and method=='GET':
                return self.respond(200,private_story_media.movie(c,u,pid),'video/mp4',attachment='my-story-film.mp4')
            media_line=re.fullmatch(r'story/media/(lines|shots)/([0-9]{1,4})/(render|review|reset|audio|video)',rest or '')
            if media_line:
                kind,num,action=media_line.groups();num=int(num)
                if action=='audio' and method=='GET' and kind=='lines':
                    return self.respond(200,private_story_media.line_audio(c,u,pid,num),'audio/wav')
                if action=='video' and method=='GET' and kind=='shots':
                    return self.respond(200,private_story_media.shot_video(c,u,pid,num),'video/mp4')
                if action=='reset' and kind=='shots' and method=='POST':
                    return self.j(200,private_story_media.reset_shot(c,u,pid,num,self.body()))
                if action in ('render','review') and method=='POST':
                    fn={('lines','render'):private_story_media.render_line,('lines','review'):private_story_media.review_line,
                        ('shots','render'):private_story_media.render_shot,('shots','review'):private_story_media.review_shot}[kind,action]
                    return self.j(200,fn(c,u,pid,num,self.body()))
            if rest=='story/book.pdf' and method=='GET':
                return self.respond(200,private_photo_story.pdf(c,u,pid),'application/pdf',attachment='my-story.pdf')
            story_art=re.fullmatch(r'story/pages/([0-9]{1,2})/(render|approve|reset|image)',rest or '')
            if story_art:
                page,action=story_art.groups();page=int(page)
                if method=='GET' and action=='image':
                    return self.respond(200,private_photo_story.image(c,u,pid,page),'image/png')
                if method=='POST' and action in ('render','approve','reset'):
                    fn={'render':private_photo_story.generate_art,'approve':private_photo_story.approve_art,'reset':private_photo_story.reset_art}[action]
                    return self.j(200,fn(c,u,pid,page,self.body()))

            if method=='POST' and rest=='delete':
                self.body();return self.j(200,private_photo_cast.delete_project(c,u,pid))
            if method=='POST' and rest=='fictional-animal':
                return self.j(201,private_photo_cast.add_fictional_animal(c,u,pid,self.body()))
            if method=='POST' and rest=='people':
                return self.j(201,private_photo_cast.add_person(c,u,pid,self.body()))
            if method=='POST' and rest=='scenes':
                return self.j(201,private_photo_cast.generate_scene(c,u,pid,self.body()))
            sub=re.fullmatch(r'people/([a-f0-9]{32})/(refs|render|approve|reset|delete|master)(?:/([a-f0-9]{32})(/delete)?)?',rest or '')
            if sub:
                cid,action,rid,delete=sub.groups()
                if action=='refs' and method=='POST' and not rid:
                    private_photo_cast.person(c,u,pid,cid)
                    n=int(self.headers.get('Content-Length','0'));ct=self.headers.get('Content-Type','').split(';')[0]
                    if not 0<n<=config.MAX_UPLOAD or ct not in ('image/jpeg','image/png','image/webp'):
                        raise ValueError('Still image, max 5 MiB required')
                    raw=self.rfile.read(n)
                    return self.j(201,private_photo_cast.upload(c,u,pid,cid,raw,self.headers.get('X-Photo-Single-Subject')=='1'))
                if action=='refs' and method=='GET' and rid and not delete:
                    return self.respond(200,private_photo_cast.image(c,u,pid,'ref',cid,rid),'image/png')
                if action=='refs' and method=='POST' and rid and delete:
                    self.body();return self.j(200,private_photo_cast.remove_ref(c,u,pid,cid,rid))
                if method=='GET' and action=='master' and not rid:
                    download=parse_qs(urlsplit(self.path).query).get('download')==['1']
                    return self.respond(200,private_photo_cast.image(c,u,pid,'master',cid,download=download),'image/png',attachment='character.png' if download else None)
                if method=='POST' and not rid and action in ('render','approve','reset','delete'):
                    b=self.body()
                    if action=='render':result=private_photo_cast.generate_master(c,u,pid,cid,b)
                    elif action=='approve':result=private_photo_cast.approve_master(c,u,pid,cid,b)
                    elif action=='reset':result=private_photo_cast.reset_master(c,u,pid,cid)
                    else:result=private_photo_cast.delete_person(c,u,pid,cid)
                    return self.j(200,result)
            sub=re.fullmatch(r'scenes/([a-f0-9]{32})/(image|approve|delete)',rest or '')
            if sub:
                sid,action=sub.groups()
                if method=='GET' and action=='image':
                    download=parse_qs(urlsplit(self.path).query).get('download')==['1']
                    return self.respond(200,private_photo_cast.image(c,u,pid,'scene',sid,download=download),'image/png',attachment='scene.png' if download else None)
                if method=='POST' and action=='approve':
                    return self.j(200,private_photo_cast.approve_scene(c,u,pid,sid,self.body()))
                if method=='POST' and action=='delete':
                    self.body();return self.j(200,private_photo_cast.delete_scene(c,u,pid,sid))
        return self.j(404,{'error':'Not found'})

    def handle_request(self):
        try:self.route()
        except (BrokenPipeError,ConnectionResetError):return
        except ratelimit.RateLimited:self.j(429,{'error':'Too many attempts / түр хүлээгээд дахин оролдоно уу'})
        except PermissionError:self.j(403,{'error':'Access denied / нэвтрэх шаардлагатай'})
        except (ValueError,KeyError,TypeError) as e:self.j(400,{'error':str(e)[:180]})
        except RuntimeError as e:self.j(409,{'error':str(e)[:180]})
        except Exception:self.j(500,{'error':'Internal error; check local operator logs'})
    do_GET=do_POST=handle_request

def _main():
    global PORT
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8770);p.add_argument('--bind',default=os.getenv('STORY_BIND','127.0.0.1'));p.add_argument('--init-admin');p.add_argument('--open-browser',action='store_true');a=p.parse_args();PORT=a.port
    if a.bind not in ('127.0.0.1','0.0.0.0','::1'):raise SystemExit('Refusing bind address')
    codespace_security.startup(a.bind,PORT)
    if os.getenv('STORY_PRIVATE_CAST_LOCAL_CONFIRMED')=='1' and (a.bind not in ('127.0.0.1','::1') or not private_photo_cast.local_context()):
        raise SystemExit('Private photo cast requires direct protected loopback; no cloud or preview.')
    init()
    private_photo_cast.cleanup_interrupted_renders()
    if a.init_admin:
        pw=getpass.getpass('Admin password (12+ characters): ');create_user(a.init_admin,pw,'admin');print('Admin created.');return
    with ThreadingHTTPServer((a.bind,PORT),Handler) as server:
        threading.Thread(target=worker,daemon=True).start();print(f'MY STORY AI LOCAL PILOT http://{a.bind}:{PORT} | no public deployment',flush=True)
        if a.open_browser:
            import webbrowser
            threading.Timer(.3,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}/')).start()
        try:server.serve_forever()
        finally:STOP.set();WAKE.set()
def main():
    if os.name!='nt':os.umask(0o077)
    from instance_lock import exclusive
    with exclusive(config.DATA):_main()
if __name__=='__main__':main()
