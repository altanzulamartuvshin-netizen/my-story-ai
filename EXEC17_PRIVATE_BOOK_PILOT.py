"""Continue the saved EXEC16 synthetic draft; no text regeneration or release."""
import argparse
import getpass
import hashlib
import json
import os
import re
import secrets
import sys
import warnings

from EXEC16_PRIVATE_AI_SMOKE import ROOT, DATA, verify_environment

DRAFT_SHA = '2200886ef5417400cccbb3ccfde6a051ff2761f8581b71a55b7f9219803e1658'
IMAGE_SHA = '2c5512e5f556f21978a4ae2e23385a85823b30d83a46edc4e2fce55a67ed6043'
REVIEW = DATA / 'exec17-review'
STYLE_KEYS = ['styleA','styleB','styleC']
PREVIEW_KEYS = ['master','angle','cover','page01']
PAGE_KEYS = ['cover'] + [f'page{x:02d}' for x in range(1,10)]
MIN_NEURONS = {'styles':2000,'preview':1600,'repair-page':1000,'repair-cover':1600,'build':1600}
BEFORE = {'styles':1,'preview':4,'repair-page':8,'repair-cover':9,'build':10}
AFTER = {'styles':4,'preview':8,'repair-page':9,'repair-cover':10,'build':18}
REPAIRED_PAGE_SHA = 'c6ca763868faaa0f8089194ecd3f2dd1f014450e6611a88510fcbcc7ad60b63f'
REPAIRED_PREVIEW_DIGEST = 'aa8745bf4159c3847bb475eb82bda5dc3c50326a0644258adaa07f78f4de6883'
FAILED_PREVIEW_DIGEST = '94c550395bf5a5f34bc3618de981be3925f053f7e22596087e280e9c2a6b3153'
SCENE_FIX_POLICY = 'EXEC17_SINGLE_MASTER_SCENE_V1'

# This is a separately authored editorial adaptation of saved idea 1, not raw AI output.
# The original READY draft and its receipt are never rewritten.
EDITORIAL_PLAN = {
  "title": "Туяа ба нарны зураг",
  "cover_scene": "A fictional preschool child proudly holds a bright sun drawing at a small table; a kind adult sits beside the child; cozy room, no letters.",
  "pages": [
    {
      "text": "Туяа өнөөдөр нарны зураг зурахаар суулаа.",
      "scene": "A fictional preschool child begins drawing a round bright sun with crayons at a small table; a calm adult sits nearby."
    },
    {
      "text": "Туяа нарыг дугуй зурсан ч цацрагийг нь яаж зурахаа мэдсэнгүй.",
      "scene": "The child pauses, puzzled by a round sun without rays on the paper; the adult waits nearby."
    },
    {
      "text": "Туяа дэргэд нь суусан ээж рүүгээ харлаа.",
      "scene": "The child looks up at the mother and points to the unfinished sun; the mother listens calmly."
    },
    {
      "text": "«Ээж ээ, надад туслаач» гэж Туяа хэллээ.",
      "scene": "The child politely asks the mother for help while pointing at the drawing."
    },
    {
      "text": "Ээж нь «Мэдээж. Хамтдаа зуръя» гээд инээмсэглэв.",
      "scene": "The mother smiles and demonstrates a single ray on a separate sheet of paper."
    },
    {
      "text": "Туяа ээжийнхээ зааснаар нарны цацрагийг зурж эхэллээ.",
      "scene": "The child draws several yellow rays independently while the mother encourages nearby."
    },
    {
      "text": "Удалгүй шар нар цаасан дээр гэрэлтэн мандлаа. Туяа баярлав.",
      "scene": "The child holds up the completed bright sun drawing with a proud smile."
    },
    {
      "text": "«Баярлалаа, ээж ээ!» гээд Туяа ээжийгээ тэвэрлээ.",
      "scene": "The child thanks and hugs the mother warmly beside the drawing table."
    },
    {
      "text": "Туяа зургаа гэрийнхэндээ үзүүлэв. Хэцүү санагдвал тусламж хүсэж болдгийг тэр мэдлээ.",
      "scene": "The child shows the completed sun drawing to smiling family members in a cozy living room."
    }
  ]
}

def editorial_plan():
    import engine
    return engine.validate_plan(EDITORIAL_PLAN)

def editorial_digest():
    import live_drafts
    return live_drafts.digest(editorial_plan())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def emit(value):
    print(json.dumps(value,ensure_ascii=False,indent=2),flush=True)

def preflight(a):
    os.umask(0o077)
    verify_environment()
    if not all((DATA/x).is_file() for x in ('receipt.json','orders.sqlite3','studio.sqlite3','generated-image.bin')):
        raise ValueError('Original EXEC16 data missing. Do not create a new pilot.')
    if REVIEW.resolve()!=REVIEW:
        raise ValueError('Unsafe review directory.')
    live=a.stage in MIN_NEURONS
    for key in ('GEMINI_API_KEY','GROQ_API_KEY','OPENAI_API_KEY','STORY_QWEN_MODEL_DIR','STORY_FLUX_MODEL_DIR'):
        os.environ.pop(key,None)
    os.environ.update(STORY_DATA_DIR=str(DATA),STORY_ENABLE_AI='1' if live else '0',
        STORY_FREE_PLANS_CONFIRMED='1' if live else '0',STORY_IMAGE_LIMIT='18',STORY_TEXT_LIMIT='1',
        STORY_PAYMENT_SANDBOX='0',STORY_PREVIEW='0',STORY_PREVIEW_ADMIN_PASSWORD='',STORY_BANK_INSTRUCTIONS='',
        STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0',STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0',
        STORY_CLOUD_PRIVACY_REVIEWED='0',STORY_BIND='127.0.0.1')
    if not live:
        os.environ.pop('CLOUDFLARE_API_TOKEN',None)
        return
    if not (a.confirmed_zero_cost and a.confirmed_free_ai_quota):
        raise ValueError('Confirm Workers Free, Codespaces included quota and no overage.')
    if a.remaining_neurons is None or not MIN_NEURONS[a.stage]<=a.remaining_neurons<=10000:
        raise ValueError('Actual dashboard remaining neurons required; insufficient quota.')
    account=os.getenv('CLOUDFLARE_ACCOUNT_ID') or input('Cloudflare Account ID: ').strip()
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account):
        raise ValueError('Invalid account ID.')
    token=os.getenv('CLOUDFLARE_API_TOKEN','')
    if not token:
        if not sys.stdin.isatty(): raise ValueError('Use a terminal or a scoped secret.')
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            token=getpass.getpass('Scoped Workers AI API token (hidden): ')
    if not token or any(c.isspace() for c in token):
        raise ValueError('Missing or invalid API token.')
    os.environ.update(CLOUDFLARE_ACCOUNT_ID=account,CLOUDFLARE_API_TOKEN=token)

def saved():
    import studio,live_drafts,config
    from provider_usage import collect
    receipt=json.loads((DATA/'receipt.json').read_text(encoding='utf8'))
    if (receipt.get('status')!='PROVIDER_SMOKE_PASS_ONLY' or receipt.get('synthetic_only') is not True
        or receipt.get('image_sha256')!=IMAGE_SHA or sha(DATA/'generated-image.bin')!=IMAGE_SHA):
        raise ValueError('EXEC16 receipt or image hash mismatch.')
    with studio.db() as c:
        users=c.execute("SELECT id,role FROM users WHERE username='exec16_synthetic' AND role='customer'").fetchall()
        if len(users)!=1: raise ValueError('Expected one original synthetic customer.')
        u=dict(users[0])
        children=c.execute('SELECT * FROM children WHERE user_id=?',(u['id'],)).fetchall()
        if len(children)!=1: raise ValueError('Unexpected child profiles.')
        ch=dict(children[0])
        if ch['nickname']!='Туршилт' or ch['age']!=3: raise ValueError('Unexpected synthetic profile.')
        if c.execute('SELECT 1 FROM child_questionnaires WHERE child_id=?',(ch['id'],)).fetchone():
            raise ValueError('Unexpected personalized profile; synthetic-only pilot.')
        rows=c.execute("SELECT * FROM live_drafts WHERE child_id=? AND state='READY' AND topic_id='RECON-HELP' AND interest='art'",(ch['id'],)).fetchall()
        if len(rows)!=1: raise ValueError('Expected one saved READY draft.')
        d=dict(rows[0]); plans=json.loads(d['plans']); dr=json.loads(d['receipt'])
        if (dr.get('status')!='RESPONSE_VALIDATED' or dr.get('actual_model')!=config.CF_TEXT_MODEL
            or dr.get('response_sha256')!=DRAFT_SHA or live_drafts.digest(plans)!=DRAFT_SHA):
            raise ValueError('Original draft provenance mismatch.')
        live_drafts.validate({'ideas':plans})
        link=c.execute('SELECT order_id,idea FROM live_order_drafts WHERE draft_id=?',(d['id'],)).fetchone()
        if c.execute('SELECT count(*) FROM orders WHERE user_id=?',(u['id'],)).fetchone()[0]!=int(link is not None):
            raise ValueError('Unexpected orders.')
        if c.execute("SELECT 1 FROM jobs WHERE state IN ('QUEUED','RUNNING')").fetchone():
            raise ValueError('Active or interrupted job; reconcile first.')
    ledger=collect(DATA)
    if ledger['attempts'].get('text')!=1 or not 1<=ledger['attempts'].get('image',0)<=18:
        raise ValueError('Provider ledger mismatch.')
    return u,ch,d,plans,dict(link) if link else None,ledger

def order(u,oid):
    import studio,engine
    r=studio.get_order(u,oid); o=engine.load(oid,r['engine_token'])
    if o['mode']!='FREE_CF_BOOK' or o.get('synthetic_only') is not True or o.get('strict_character'):
        raise ValueError('Expected a fictional description-only book.')
    if r['payment_state'] not in ('UNPAID','PILOT_AUTHORIZED'):
        raise ValueError('Unexpected payment state.')
    if (o.get('story_origin')!='AI_DRAFT_EDITED' or o.get('editorial_review',{}).get('original_draft_sha256')!=DRAFT_SHA
        or o.get('editorial_review',{}).get('edited_plan_sha256')!=editorial_digest() or o.get('plan')!=editorial_plan()):
        raise ValueError('Approved editorial adaptation missing or changed; no generation.')
    return r,o

def sheet(o,keys,name):
    from PIL import Image,ImageDraw
    import studio_pipeline as pipe
    REVIEW.mkdir(mode=0o700,parents=True,exist_ok=True)
    canvas=Image.new('RGB',(900,((len(keys)+2)//3)*340),'white')
    draw=ImageDraw.Draw(canvas)
    for i,key in enumerate(keys):
        x,y=(i%3)*300,(i//3)*340
        with Image.open(pipe.validated_asset(o,key)) as raw:
            im=raw.convert('RGB'); im.thumbnail((288,306))
            canvas.paste(im,(x+(300-im.width)//2,y+10))
        draw.text((x+12,y+320),key,fill='black')
    dest=REVIEW/name; canvas.save(dest,'JPEG',quality=92)
    return str(dest.relative_to(ROOT))

def preview_digest(o):
    import studio_pipeline as pipe
    v={k:sha(pipe.validated_asset(o,k)) for k in PREVIEW_KEYS}
    v['plan']=o['plan']
    return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def scene_prompt(o, scene):
    """Identity is locked, but pose, framing, environment and action must change."""
    import studio_pipeline as pipe
    desc,_=pipe.locked_style(o)
    return (
        "Create ONE NEW complete storybook illustration, not a portrait or a reference sheet. "
        "SCENE AND ACTION FIRST: "+scene+" "
        "Show a small table, a child sitting at it and actually drawing a round yellow sun on paper with crayons, "
        "with a kind adult seated nearby. The drawing is on the paper, not floating in the background. "
        "Use the single supplied master image ONLY as the fictional child's identity and clothing reference: "
        "same curly brown hair, rounded face, apparent age, teal/green coat, mustard scarf, trousers and shoes. "
        "Change pose, facial expression, camera, composition and environment to match the action. "
        "Do not copy the standing pose, plain background, floating sun, framing or layout of the reference. "
        "One continuous cozy indoor scene, no split screen, collage, diptych, duplicate child, text, labels or logos. "
        +desc
    )

def repair_page(u,r,o):
    import engine,studio,studio_pipeline as pipe
    if (not o or o['state']!='PREVIEW_READY' or o.get('style_lock',{}).get('id')!='C'
        or o.get('scene_repair') or o.get('approval') is not None or o['revision']!=1
        or r['payment_state']!='UNPAID' or preview_digest(o)!=FAILED_PREVIEW_DIGEST):
        raise ValueError('Expected exact unapproved rejected EXEC17 preview; no request sent.')
    for key in STYLE_KEYS+PREVIEW_KEYS:pipe.validated_asset(o,key)
    engine.capacity(o,1)
    master=pipe.validated_asset(o,'master')
    previous=pipe.validated_asset(o,'page01')
    old=dict(o['assets']['page01'])
    prompt=scene_prompt(o,o['plan']['pages'][0]['scene'])
    reserve_stage('repair-page')
    # Keep original bytes and all previous receipts; revision 2 writes a new filename.
    o['scene_repair']={'policy':SCENE_FIX_POLICY,'status':'RESERVED_UNKNOWN',
        'failed_preview_digest':FAILED_PREVIEW_DIGEST,'prior_page01':old,
        'master_sha256':sha(master),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
        'reference_strategy':'single_master','cover_still_rejected':True,'visual_review':'REQUIRED'}
    o['assets'].pop('page01');o['revision']=2;o['state']='PREPARING'
    engine.save(o)
    try:
        provider=pipe.provider(o)
        new=pipe.produce(o,'page01',provider,[master],prompt)
        if sha(previous)!=old['sha256'] or sha(master)!=o['scene_repair']['master_sha256']:
            raise ValueError('Preserved source changed.')
        if sha(new)==old['sha256']:
            raise ValueError('Repair produced identical bytes; no retry.')
        o['scene_repair'].update(status='CANDIDATE_READY',new_page01_sha256=sha(new),
            transport=getattr(provider,'last_request_meta',{}))
        o['state']='PREVIEW_READY';engine.save(o)
    except Exception:
        o['scene_repair']['status']='STOPPED_NO_RETRY';o['state']='PREVIEW_FAILED';engine.save(o)
        raise
    finally:
        with studio.db() as c:
            c.execute('UPDATE orders SET state=? WHERE id=?',(o['state'],r['id']))
    return o

def repair_cover(u,r,o):
    import engine,studio,studio_pipeline as pipe
    if (not o or o['state']!='PREVIEW_READY' or o.get('style_lock',{}).get('id')!='C'
        or o.get('scene_repair',{}).get('status')!='CANDIDATE_READY'
        or o.get('cover_repair') or o.get('approval') is not None or o['revision']!=2
        or r['payment_state']!='UNPAID' or preview_digest(o)!=REPAIRED_PREVIEW_DIGEST):
        raise ValueError('Exact repaired page preview required; no request sent.')
    for key in STYLE_KEYS+PREVIEW_KEYS:pipe.validated_asset(o,key)
    if sha(pipe.validated_asset(o,'page01'))!=REPAIRED_PAGE_SHA:
        raise ValueError('Reviewed page hash mismatch.')
    if not sys.stdin.isatty() or input('After visually reviewing the repaired page, type APPROVE-PAGE01: ')!='APPROVE-PAGE01':
        raise ValueError('Explicit page review required.')
    engine.capacity(o,9)
    master=pipe.validated_asset(o,'master')
    previous=pipe.validated_asset(o,'cover')
    old=dict(o['assets']['cover'])
    prompt=pipe.single_master_prompt(o,o['plan']['cover_scene'],cover=True)
    reserve_stage('repair-cover')
    o['cover_repair']={'policy':SCENE_FIX_POLICY,'status':'RESERVED_UNKNOWN','prior_cover':old,
        'reviewed_page01_sha256':REPAIRED_PAGE_SHA,'page01_review':'OPERATOR_ATTESTED',
        'master_sha256':sha(master),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
        'visual_review':'REQUIRED'}
    o['assets'].pop('cover');o['revision']=3;o['state']='PREPARING';engine.save(o)
    try:
        provider=pipe.provider(o)
        new=pipe.produce(o,'cover',provider,[master],prompt)
        if sha(previous)!=old['sha256'] or sha(new)==old['sha256'] or sha(master)!=o['cover_repair']['master_sha256']:
            raise ValueError('Repair image mismatch or preserved source changed.')
        o['cover_repair'].update(status='CANDIDATE_READY',new_cover_sha256=sha(new),
            transport=getattr(provider,'last_request_meta',{}))
        o['scene_reference_policy']=SCENE_FIX_POLICY
        o['scene_repair']['cover_still_rejected']=False
        o['state']='PREVIEW_READY';engine.save(o)
    except Exception:
        o['cover_repair']['status']='STOPPED_NO_RETRY';o['state']='PREVIEW_FAILED';engine.save(o)
        raise
    finally:
        with studio.db() as c:c.execute('UPDATE orders SET state=? WHERE id=?',(o['state'],r['id']))
    return o

def reserve_stage(stage):
    REVIEW.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (REVIEW/(stage+'.attempt')).open('x',encoding='utf8') as f:
        f.write('Stage reserved once. Reconcile before retry.\n'); f.flush(); os.fsync(f.fileno())

def job(u,i,action):
    import studio
    studio.queue(u,i,action,{'confirm_api_calls':True})
    if not studio.work_one(): raise RuntimeError('No queued job processed.')
    v=studio.order_view(u,i)
    if not v.get('job') or v['job']['action']!=action or v['job']['state']!='DONE':
        raise RuntimeError('Job failed; reconcile before retry.')
    return v

def result(o,ledger):
    import engine
    v={'stage':'EXEC17','state':o['state'] if o else 'NOT_CREATED','ledger':ledger['attempts'],
       'cloud_stop':ledger['cloud_stop'],'production':'NO_GO'}
    if o:
        v.update(title=o['plan']['title'],style=o.get('style_lock',{}).get('id'),assets=sorted(o['assets']),
                 story_origin=o['story_origin'],editorial_review=o['editorial_review'])
        if o.get('scene_repair'):
            v['scene_repair']=o['scene_repair']
            if o['scene_repair']['status']=='CANDIDATE_READY':
                v['corrected_page']=str(engine.asset(o,'page01').relative_to(ROOT))
                old_path=engine.root(o)/o['scene_repair']['prior_page01']['file']
                if sha(old_path)!=o['scene_repair']['prior_page01']['sha256']:
                    raise ValueError('Original failed image no longer matches.')
                v['original_page']=str(old_path.relative_to(ROOT))
                v['build_gate']='BLOCKED_PENDING_SCENE_REVIEW_AND_COVER_REPAIR'
        if o.get('cover_repair'):
            v['cover_repair']=o['cover_repair']
            if o['cover_repair']['status']=='CANDIDATE_READY':
                v['corrected_cover']=str(engine.asset(o,'cover').relative_to(ROOT))
                v['build_gate']='COVER_AND_PREVIEW_OPERATOR_REVIEW_REQUIRED' if o['state']=='PREVIEW_READY' else 'BOOK_VISUAL_REVIEW_REQUIRED'
        if o['state']=='STYLE_PREVIEW':
            v['style_sheet']=sheet(o,STYLE_KEYS,'styles.jpg')
        elif o['state']=='PREVIEW_READY':
            v['preview_sheet']=sheet(o,PREVIEW_KEYS,'preview.jpg');v['preview_digest']=preview_digest(o)
        elif o['state']=='BOOK_REVIEW':
            from pypdf import PdfReader
            pages=len(PdfReader(str(engine.asset(o,'book'))).pages)
            v.update(book_pages=pages,technical_pass=pages==10 and o['quality']['technical_pass'],
                print_preflight=o['assets']['print'].get('preflight'),
                book_sheet=sheet(o,PAGE_KEYS,'book-review.jpg'),visual_review='REQUIRED',
                files={k:{'path':str(engine.asset(o,k).relative_to(ROOT)),'sha256':sha(engine.asset(o,k))}
                       for k in ('book','print','flipbook','guide')})
    emit(v)

def run(a):
    import studio,engine,config,live_drafts
    from instance_lock import exclusive
    from provider_usage import collect
    from PIL import Image
    with exclusive(DATA):
        u,ch,d,plans,link,ledger=saved()
        r,o=order(u,link['order_id']) if link else (None,None)
        if a.stage=='review-story':
            if link: raise ValueError('An order already exists; inspect status.')
            emit({'stage':'EDITORIAL_REVIEW_REQUIRED','original_ai_quality':'FAIL_LANGUAGE_AND_PLOT_DIVERSITY',
                'source_idea':1,'original_draft_sha256':DRAFT_SHA,'story_origin':'AI_DRAFT_EDITED',
                'fictional_alias':'Туяа','edited_plan_sha256':editorial_digest(),'plan':editorial_plan(),
                'ledger':ledger['attempts'],'new_api_calls':0,'production':'NO_GO'})
            return
        if a.stage=='inspect':
            REVIEW.mkdir(mode=0o700,parents=True,exist_ok=True)
            with Image.open(DATA/'generated-image.bin') as im:
                im.convert('RGB').save(REVIEW/'exec16-generated.jpg','JPEG',quality=95)
            emit({'stage':'EXEC17_INSPECT','draft_count':len(plans),
                'ideas':[{'idea':i+1,'summary':p['summary'].replace(live_drafts.HERO,ch['nickname']),
                          **live_drafts.localize(p,ch['nickname'])} for i,p in enumerate(plans)],
                'smoke_image':str((REVIEW/'exec16-generated.jpg').relative_to(ROOT)),
                'ledger':ledger['attempts'],'book_state':o['state'] if o else 'NOT_CREATED','production':'NO_GO'})
            return
        if a.stage=='status':
            result(o,ledger);return
        if a.stage=='build':
            import studio_pipeline as pipe
            if not o or not pipe.single_master_scene(o):
                raise ValueError('Repaired cover and single-master policy required before building.')
        if not config.ready('FREE_CF_BOOK') or ledger['cloud_stop']:
            raise ValueError('Live provider unavailable or stopped.')
        engine.check_cloud_stop()
        if ledger['attempts'].get('image')!=BEFORE[a.stage]:
            raise ValueError('Unexpected image attempts; inspect status and do not reset the ledger.')
        if a.stage=='styles':
            if link or a.idea!=1 or a.editorial_digest!=editorial_digest():
                raise ValueError('Original AI language review failed. Review edited idea 1 and supply its exact digest.')
            if not sys.stdin.isatty() or input('After reading the corrected story, type APPROVE-STORY: ')!='APPROVE-STORY':
                raise ValueError('Explicit editorial approval required.')
            reserve_stage('styles')
            v=studio.order_add(u,{'child_id':ch['id'],'topic_id':d['topic_id'],'interest':d['interest'],
                'draft_id':d['id'],'idea':a.idea-1,'mode':'FREE_CF_BOOK','idempotency':'exec17-synthetic-book-v1',
                'external_consent':True,'confirm_api_calls':True})
            i=v['id']
            sr=studio.get_order(u,i); rec=engine.load(i,sr['engine_token'])
            if rec['state']!='PHOTO_UPLOADED' or rec.get('assets') or rec['mode']!='FREE_CF_BOOK' or rec.get('synthetic_only') is not True:
                raise ValueError('Unexpected order state; no generation.')
            original_plan_sha=live_drafts.digest(rec['plan'])
            rec['plan']=editorial_plan();rec['title']=rec['plan']['title'];rec['story_origin']='AI_DRAFT_EDITED'
            rec['editorial_review']={'source_idea':1,'original_draft_sha256':DRAFT_SHA,'original_localized_plan_sha256':original_plan_sha,
                'edited_plan_sha256':editorial_digest(),'approval':'OPERATOR_ATTESTED','editorial_source':'assistant-authored adaptation; not Cloudflare raw output',
                'fictional_alias':'Туяа'}
            engine.save(rec)
            order(u,i)
            job(u,i,'styles');expect='STYLE_PREVIEW'
        elif a.stage=='preview':
            if not o or o['state']!='STYLE_PREVIEW' or a.style not in ('A','B','C'):
                raise ValueError('Review the style sheet and choose A/B/C first.')
            reserve_stage('preview')
            i=r['id'];job(u,i,'style:'+a.style);expect='PREVIEW_READY'
        elif a.stage=='repair-page':
            if not o or not r:raise ValueError('Existing pilot order missing.')
            i=r['id'];repair_page(u,r,o);expect='PREVIEW_READY'
        elif a.stage=='repair-cover':
            if not o or not r:raise ValueError('Existing pilot order missing.')
            i=r['id'];repair_cover(u,r,o);expect='PREVIEW_READY'
        else:
            if not o or o['state']!='PREVIEW_READY' or a.preview_digest!=preview_digest(o):
                raise ValueError('Review current preview and supply exact preview digest.')
            if not sys.stdin.isatty() or input('After reviewing source match, character consistency, safety and story sample, type APPROVE-PREVIEW: ')!='APPROVE-PREVIEW':
                raise ValueError('Human approval required.')
            reserve_stage('build')
            i=r['id']
            studio.action(u,i,{'action':'approve','approve':True,'revision':o['revision'],
                'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}})
            admin={'id':studio.create_user('exec17_synthetic_admin',secrets.token_urlsafe(24),'admin'),'role':'admin'}
            studio.action(admin,i,{'action':'authorize_pilot','confirm_test_only':True})
            job(u,i,'build');expect='BOOK_REVIEW'
        r,o=order(u,i);ledger=collect(DATA)
        if o['state']!=expect or ledger['attempts']!={'image':AFTER[a.stage],'text':1}:
            raise RuntimeError('Unexpected stage state or ledger. Reconcile before continuing.')
        result(o,ledger)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['inspect','review-story','status','styles','preview','repair-page','repair-cover','build'])
    p.add_argument('--idea',type=int,choices=[1,2,3]);p.add_argument('--style',choices=['A','B','C'])
    p.add_argument('--editorial-digest');p.add_argument('--preview-digest');p.add_argument('--confirmed-zero-cost',action='store_true')
    p.add_argument('--confirmed-free-ai-quota',action='store_true');p.add_argument('--remaining-neurons',type=int)
    a=p.parse_args()
    try:
        preflight(a);run(a);return 0
    except (ValueError,RuntimeError,PermissionError) as exc:
        print('STOP: '+str(exc)+'; no automatic retry.',file=sys.stderr);return 1
    except Exception as exc:
        print('STOP: '+type(exc).__name__+'; use status and reconcile.',file=sys.stderr);return 1
    finally:
        os.environ.pop('CLOUDFLARE_API_TOKEN',None)

if __name__=='__main__':
    sys.exit(main())
