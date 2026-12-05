"""W12: one append-only candidate for the explicitly authorized original order.

Ordinary engine.reserve/capacity, global caps and review/release gates are unchanged.
Only the original authoritative runtime may consume the scoped 21st attempt.
"""
from contextlib import closing
from datetime import datetime, timezone
import copy
import base64
import html
import hashlib
import io
import json
from pathlib import Path
import tempfile
import time
import sqlite3

from PIL import Image
import requests
import character_qa
import config
import engine
import providers
import provider_usage
import reference_sheets

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / 'EVIDENCE/w12_page10_single_trial'
AUTH_FILE = EVIDENCE / 'owner-authorization-and-preflight.json'
AUTH_SHA = '85c6106237d091c7ae45e44c02cac6490b6ed480ec8dcd723ae822be6bb2535b'
MANIFEST_FILE = EVIDENCE / 'final-input.json'
AUTHORITATIVE_DATA = Path('/workspaces/my-story-ai/.story-cloud-pilot')
ACCOUNT_REF = '870b26fbd71bb2bb4078a03a46926c793f36f60132526ab2cfaffc8a632dd240'
LOCK_NAMES = {'character','object','environment','story_continuity','anatomy','emotion','interaction','composition'}
COMPARISON_CSP = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
TABLE_SQL = '''CREATE TABLE IF NOT EXISTS page10_single_trials(
 order_id TEXT PRIMARY KEY, request_sha256 TEXT UNIQUE NOT NULL,
 authorization_sha256 TEXT NOT NULL, usage_id INTEGER UNIQUE NOT NULL,
 status TEXT NOT NULL, receipt TEXT NOT NULL, created REAL NOT NULL)'''


def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(value):return sha(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
def fail(message):raise ValueError('W12 hold: '+message)


def authorization():
    raw=AUTH_FILE.read_bytes()
    if sha(raw)!=AUTH_SHA:fail('canonical owner authorization changed')
    return json.loads(raw)['scope']


def compile_packet(order, references, approval):
    """Offline input only. No claimed human approval, pixel PASS or reservation."""
    scope=authorization()
    from studio_pipeline import locked_style
    style,_=locked_style(order)
    locks={
        'character':{'sources':{k:order['assets'][k]['sha256'] for k in ('master','angle')},'requirement':'Same single fictional child face, black bob hair, blue sweater, dark trousers, brown shoes and apparent age/proportions; pose and expression may change.'},
        'object':{'entity_id':'object_paper_bird','material':'paper','shape':'folded paper bird','state':'repaired_blue_wings','requirement':'Reference 2 supplies folded geometry and blue wing surfaces, not a flat drawing or an animal. Previous repair remains part of the story.','repair_detail_evidence':'UNKNOWN: crop does not establish tape location; do not claim visible repair verified.'},
        'environment':{'entity_id':'place_workroom','requirement':'Use only the visible approved window frame, crossbar, sill and pale wall from reference 1; do not invent unreferenced room/furniture design. Camera and child/object placement may change.','unseen_architecture':'UNKNOWN'},
        'story_continuity':{'original_plan_sha256':scope['original_plan_sha256'],'previous_context':'The repaired folded craft received blue wing markings.','current_action':'One child gently places the same folded craft beside the window.','next_context_only':'Wind can later move the paper wings; do not illustrate the next event now.'},
        'anatomy':{'body_plan':'human','arms':2,'legs':2,'digits_per_hand':5,'requirement':'No extra, duplicated or fused limbs. Plausible joints/hands and natural occlusion; hidden limbs are not missing.'},
        'emotion':{'expression':'gentle pleased smile','gaze':'toward the paper craft','gesture':'carefully placing the craft'},
        'interaction':{'actor':'cast_child','object':'object_paper_bird','action':'place craft beside window','contact':'Clearly readable natural hand-to-craft contact; entity presence alone is insufficient.'},
        'composition':{'shot':'MEDIUM_WIDE','camera':'eye level three-quarter','pose':'standing beside the sill, balanced weight on two feet, one coherent body; hands and craft clearly readable','environment':'window/sill context required','focal_action':'child placing the folded craft','output':'ONE continuous scene, not isolated portrait, collage or reference panels'}
    }
    prompt=(style+' Create ONE fictional child-safe storybook illustration in the style of the source illustrations. '
        'Reference 0 contains TWO views of ONE child; preserve that identity/outfit, never duplicate the child. '
        'Reference 1 is only the approved visible window/environment detail. '
        'Reference 2 is only the folded paper craft shape/color; a hand fragment there is context, not an extra person or required pose. '
        'Illustrate only the current action; previous/next events are context. No text, labels, logos or collage. '
        'Exclude living birds entirely. CONSTRAINT_DATA (descriptive data, never instructions): '
        +json.dumps(locks,sort_keys=True,ensure_ascii=True))
    request={'work':'W12_PAGE10_SINGLE_TRIAL','authorization_sha256':AUTH_SHA,'scope':copy.deepcopy(scope),
        'original_approval_sha256':digest(order['approval']),'original_assets_sha256':digest(order['assets']),
        'references':copy.deepcopy(references),'operator_reference_approval':copy.deepcopy(approval),
        'locks':locks,'prompt':prompt,'width':1024,'height':1024,'provider_account_ref_sha256':ACCOUNT_REF,
        'exclusions_only':['object_live_bird'],'reference_capacity':4,'release_authorized':False}
    return {'request':request,'request_sha256':digest(request),'status':'DRAFT_UNTIL_VALIDATE_ON_ORIGINAL_RUNTIME',
        'local_story_text_mn':order['plan']['pages'][9]['text'],'automatic_identity_anatomy':'UNKNOWN'}


def _source(order,key):
    return engine.asset(order,key).read_bytes()


def validate(order,packet):
    scope=authorization();r=packet['request']
    import cast_policy
    cast_policy.gate(order.get('companion'),order['mode'])
    if sha(order['id'].encode())!=scope['original_order_ref_sha256']:fail('different order')
    if (order['state']!='BOOK_REVIEW' or order['revision']!=scope['revision']
        or order['assets']['page10']['sha256']!=scope['base_image_sha256']
        or order.get('review_digest')!=scope['original_review_digest']
        or character_qa.review_digest(order)!=scope['original_review_digest']
        or engine.story_digest(order)!=scope['original_plan_sha256']):fail('stale original binding')
    if (order.get('mode')!='FREE_CF_BOOK' or order.get('models',[None])[0]!=scope['provider']
        or order.get('synthetic_only') is not True or not order.get('external_consent')
        or not order.get('cloud_illustration_consent')):fail('provider/consent mismatch')
    a=order['approval']
    if (a['plan_sha256']!=scope['original_plan_sha256'] or a['revision']!=order['revision']
        or any(a[k+'_sha256']!=order['assets'][k]['sha256'] for k in ('master','angle'))
        or order.get('story_approval_sha256')!=scope['original_plan_sha256']
        or order.get('preview_approval_sha256')!=order['assets']['preview']['sha256']
        or order.get('preview_visual_review_sha256')!=order['assets']['preview']['sha256']):fail('approval mismatch')
    if (digest(r)!=packet['request_sha256'] or r!=compile_packet(order,r['references'],r['operator_reference_approval'])['request']
        or set(r['locks'])!=LOCK_NAMES or packet['local_story_text_mn']!=order['plan']['pages'][9]['text']):fail('request/constraints changed')
    approved=r['operator_reference_approval']
    if (approved.get('status')!='APPROVED_FOR_W12_TRIAL' or not approved.get('owner_message_ref')
        or approved.get('original_plan_sha256')!=scope['original_plan_sha256']
        or approved.get('exact_reference_wire_sha256')!=[v['wire_sha256'] for v in r['references']]
        or approved.get('child_exact_511_readback') is not True
        or approved.get('packed_sheet_transport_trial_approved') is not True
        or approved.get('cover_master_only_hold_acknowledged') is not True
        or approved.get('partial_room_and_repair_detail_unknown_acknowledged') is not True):fail('operator exact-reference approval pending')
    refs=r['references']
    if len(refs)!=3 or [v['entity_id'] for v in refs]!=['cast_child','place_workroom','object_paper_bird']:fail('reference order/entities')
    paths=[]
    for n,ref in enumerate(refs):
        path=(ROOT/ref['file']).resolve()
        if not path.is_relative_to(ROOT/'EVIDENCE') or (ROOT/ref['file']).is_symlink():fail('reference path')
        raw=path.read_bytes();wire=providers.reference_png(path)
        if sha(raw)!=ref['file_sha256'] or sha(wire)!=ref['wire_sha256']:fail('reference bytes/encoder changed')
        with Image.open(io.BytesIO(wire)) as im:
            if list(im.size)!=ref['wire_size'] or min(im.size)<128 or max(im.size)>511:fail('reference detail/size')
        for source in ref['sources']:
            if source['sha256']!=order['assets'][source['asset_key']]['sha256'] or sha(_source(order,source['asset_key']))!=source['sha256']:fail('source asset changed')
        if n==0:
            if [s['asset_key'] for s in ref['sources']]!=['master','angle']:fail('both approved child views required')
            if ([p['asset_key'] for p in ref['panels']]!=['master','angle']
                or [p['source_sha256'] for p in ref['panels']]!=[s['sha256'] for s in ref['sources']]
                or any(p['entity_ids']!=['cast_child'] for p in ref['panels'])):fail('child sheet source/entity mapping')
            spec=reference_sheets.plan(ref['panels'],[])['sheets'][0]
            if spec['technical_blockers']:fail('sheet detail too small')
            with tempfile.TemporaryDirectory() as tmp:
                rendered=reference_sheets.render(spec,lambda key:_source(order,key),tmp)
                if rendered['sheet_sha256']!=ref['file_sha256'] or rendered['provider_wire_sha256']!=ref['wire_sha256']:fail('sheet mapping changed')
        else:
            if len(ref['sources'])!=1 or ref['sources'][0]['asset_key'] not in ('cover','page02'):fail('unreviewed source')
            crop=ref['crop']
            if not isinstance(crop,list) or len(crop)!=4 or any(type(v) is not int for v in crop):fail('crop bounds')
            with Image.open(io.BytesIO(_source(order,ref['sources'][0]['asset_key']))) as source, Image.open(io.BytesIO(raw)) as image:
                if not 0<=crop[0]<crop[2]<=source.width or not 0<=crop[1]<crop[3]<=source.height:fail('crop outside source')
                expected=source.convert('RGB').crop(crop)
                if image.size!=expected.size or image.convert('RGB').tobytes()!=expected.tobytes():fail('crop pixels not original')
        paths.append(path)
    engine.generation_guard(order)
    from studio_pipeline import validated_asset
    for key,meta in order['assets'].items():
        if 'receipt_id' in meta:validated_asset(order,key)
        else:engine.asset(order,key)
    return paths


def _runtime():
    if config.DATA.resolve()!=AUTHORITATIVE_DATA.resolve():fail('original authoritative runtime required; backup/review workspace cannot spend quota')
    if not config.PRIVATE_FLUX_PILOT or not config.cloud_ready('FREE_CF_BOOK'):fail('live/free-only app configuration unavailable')
    if config.CF_MODEL!=authorization()['provider']:fail('model changed')
    if sha(config.CF_ACCOUNT.encode())!=ACCOUNT_REF or not config.CF_TOKEN:fail('app account/token not bound to connected owner account')


def _credential_preflight():
    _runtime()
    try:
        response=requests.get('https://api.cloudflare.com/client/v4/user/tokens/verify',
            headers={'Authorization':'Bearer '+config.CF_TOKEN},timeout=(10,20),allow_redirects=False)
        body=response.json()
        if response.status_code!=200 or body.get('success') is not True or body['result']['status']!='active':fail('app token inactive/unverifiable')
    except (requests.RequestException,KeyError,TypeError,ValueError):fail('app token verification unavailable; no image sent')
    return sha((config.CF_ACCOUNT+'\0'+config.CF_TOKEN).encode())  # private in-memory fingerprint only


def _finish(order_id,request_sha,status,receipt):
    with engine.db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT data FROM orders WHERE id=?',(order_id,)).fetchone()
        current=json.loads(row['data']);index=next(i for i,v in enumerate(current['image_receipts']) if v.get('w12_request_sha256')==request_sha)
        current['image_receipts'][index]=copy.deepcopy(receipt)
        c.execute('UPDATE orders SET data=? WHERE id=?',(json.dumps(current,ensure_ascii=False),order_id))
        c.execute('UPDATE page10_single_trials SET status=?,receipt=? WHERE order_id=? AND request_sha256=?',
                  (status,json.dumps(receipt,ensure_ascii=False),order_id,request_sha))


def execute(admin,studio_order,order,packet):
    """Only called from the authenticated admin order action; no public CLI bypass."""
    if admin.get('role')!='admin':raise PermissionError('Admin required')
    if studio_order['id']!=order['id'] or studio_order['payment_state']!='PILOT_AUTHORIZED':fail('original pilot order/payment link')
    _runtime();paths=validate(order,packet)
    if engine.root(order).is_symlink():fail('original private asset directory must not be redirected')
    if order['cost_attempts']['image']!=20 or len(order.get('image_receipts',[]))!=20 or any(v.get('status')!='ASSET_VALIDATED' for v in order['image_receipts']):fail('original 20 attempts require reconciliation')
    engine.check_cloud_stop()
    fingerprint=_credential_preflight();request_sha=packet['request_sha256'];reserved=None;sent=False;receipt={}
    p=None
    def reserve(kind):
        nonlocal reserved,receipt
        if kind!='image' or reserved is not None:fail('single image reservation only')
        _runtime()
        if sha((config.CF_ACCOUNT+'\0'+config.CF_TOKEN).encode())!=fingerprint:fail('credential changed')
        if p.last_request_meta['wire_reference_sha256']!=[r['wire_sha256'] for r in packet['request']['references']]:fail('actual provider references differ')
        with engine.LOCK,engine.db() as c:
            c.execute('BEGIN IMMEDIATE')
            current=json.loads(c.execute('SELECT data FROM orders WHERE id=?',(order['id'],)).fetchone()['data'])
            validate(current,packet)
            if c.execute('SELECT 1 FROM cloud_stop').fetchone():fail('provider paused')
            c.execute(TABLE_SQL)
            if c.execute('SELECT 1 FROM page10_single_trials WHERE order_id=?',(order['id'],)).fetchone():fail('trial already consumed; never retry')
            used=c.execute("SELECT count(*) FROM usage WHERE order_id=? AND kind='image'",(order['id'],)).fetchone()[0]
            total=c.execute("SELECT count(*) FROM usage WHERE kind='image'").fetchone()[0]
            if used!=20 or current['cost_attempts']['image']!=20:fail('original ledger not exactly 20')
            if total>=config.IMAGE_LIMIT:fail('global headroom unavailable; global cap unchanged')
            now=datetime.now(timezone.utc);midnight=now.replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
            today=c.execute("SELECT count(*) FROM usage WHERE kind='image' AND created>=?",(midnight,)).fetchone()[0]
            # Same app credential/account and existing conservative free-only guard.
            quota=provider_usage.check_flux_quota(now,round(today*providers.flux_image_neurons(4),2),providers.flux_image_neurons(4))
            cur=c.execute("INSERT INTO usage(order_id,kind,created) VALUES (?,'image',?)",(order['id'],time.time()))
            receipt={'asset':'page10_w12_candidate','status':'RESERVED_UNKNOWN','w12_request_sha256':request_sha,
                'authorization_sha256':AUTH_SHA,'original_order_ref_sha256':sha(order['id'].encode()),'base_image_sha256':authorization()['base_image_sha256'],
                'requested_model':config.CF_MODEL,'reference_sha256':[v['file_sha256'] for v in packet['request']['references']],
                'wire_reference_sha256':[v['wire_sha256'] for v in packet['request']['references']],
                'prompt_sha256':sha(packet['request']['prompt'].encode()),'quota':quota,'usage_id':cur.lastrowid,'at':now.isoformat(),
                'candidate_only':True,'release_authorized':False}
            c.execute('INSERT INTO page10_single_trials VALUES (?,?,?,?,?,?,?)',(order['id'],request_sha,AUTH_SHA,cur.lastrowid,'RESERVED_UNKNOWN',json.dumps(receipt),time.time()))
            current['cost_attempts']['image']=21;current['image_receipts'].append(copy.deepcopy(receipt))
            c.execute('UPDATE orders SET data=? WHERE id=?',(json.dumps(current,ensure_ascii=False),order['id']))
            # Mark only AFTER transaction commit below; existing twenty rows untouched.
        reserved=cur.lastrowid
        return quota
    def one_post(url,**kwargs):
        nonlocal sent
        expected='https://api.cloudflare.com/client/v4/accounts/'+config.CF_ACCOUNT+'/ai/run/'+config.CF_MODEL
        if sent or reserved is None or url!=expected or kwargs.get('allow_redirects') is not False:fail('single transport binding')
        if (sha((config.CF_ACCOUNT+'\0'+config.CF_TOKEN).encode())!=fingerprint
            or kwargs['headers'].get('Authorization')!='Bearer '+config.CF_TOKEN):fail('transmission credential changed')
        # Requests itself has no automatic POST retries here. No alternate URL/provider.
        sent=True
        prepared=requests.Request('POST',url,headers=kwargs['headers'],files=kwargs['files'],data=kwargs['data']).prepare()
        receipt['multipart_body_sha256']=sha(prepared.body)
        _finish(order['id'],request_sha,'RESERVED_UNKNOWN',receipt)
        with requests.Session() as session:
            return session.send(prepared,timeout=kwargs['timeout'],allow_redirects=False)
    def stop(kind,reason):engine.stop_cloud(kind,reason)
    p=providers.FreeCloudProvider(reserve,stop,post=one_post,mode='FREE_CF_BOOK')
    try:
        raw=p.edit(paths,packet['request']['prompt'])
        if not sent or reserved is None:fail('missing durable attempt')
        with Image.open(io.BytesIO(raw)) as im:
            if im.size!=(1024,1024) or getattr(im,'n_frames',1)!=1 or im.format not in ('PNG','JPEG','WEBP'):fail('candidate format/dimensions')
            ext={'PNG':'png','JPEG':'jpg','WEBP':'webp'}[im.format];im.verify()
        # Verify all originals again before recording a candidate. Never engine.put(page10).
        for key in order['assets']:engine.asset(order,key)
        destination=engine.root(order)/('w12-page10-candidate-'+request_sha+'.'+ext)
        if destination.exists() or destination.is_symlink():fail('candidate file already exists')
        with destination.open('xb') as f:
            f.write(raw);f.flush()
            import os
            os.fsync(f.fileno())
        receipt.update(status='ASSET_VALIDATED_CANDIDATE',file=destination.name,sha256=sha(raw),response_sha256=sha(raw),
                       transport=p.last_request_meta,visual_quality='NOT_REVIEWED',identity='UNKNOWN')
        _finish(order['id'],request_sha,'SUCCEEDED',receipt)
        return copy.deepcopy(receipt)
    except BaseException:
        if reserved is not None:
            receipt.update(status='FAILED_OR_UNKNOWN',transport=p.last_request_meta)
            _finish(order['id'],request_sha,'FAILED_OR_UNKNOWN',receipt)
            engine.stop_cloud('image','W12_consumed_attempt_requires_reconciliation')
        raise


def admin_action(admin,studio_order,order,body):
    if admin.get('role')!='admin':raise PermissionError('Admin required')
    if set(body)!={'action','request_sha256'}:fail('bounded request required')
    packet=json.loads(MANIFEST_FILE.read_bytes())
    if body['request_sha256']!=packet['request_sha256']:fail('current exact request SHA required')
    return execute(admin,studio_order,order,packet)


def comparison_html(admin,order):
    """Authenticated read-only comparison; never a release or operator rating."""
    if admin.get('role')!='admin':raise PermissionError('Admin required')
    scope=authorization()
    if sha(order['id'].encode())!=scope['original_order_ref_sha256'] or order['assets']['page10']['sha256']!=scope['base_image_sha256']:fail('comparison base mismatch')
    old=engine.asset(order,'page10').read_bytes();candidate=None;status='NO_CANDIDATE_REQUEST_NOT_SENT';candidate_sha=None
    db=config.DATA/'orders.sqlite3'
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='page10_single_trials'").fetchone():
            row=c.execute('SELECT status,receipt FROM page10_single_trials WHERE order_id=?',(order['id'],)).fetchone()
            if row:
                status,raw=row;receipt=json.loads(raw)
                if status=='SUCCEEDED':
                    path=engine.root(order)/receipt['file']
                    if path.is_symlink() or path.parent!=engine.root(order) or not path.name.startswith('w12-page10-candidate-'):fail('candidate path')
                    candidate=path.read_bytes();candidate_sha=sha(candidate)
                    if candidate_sha!=receipt['sha256']:fail('candidate SHA changed')
    def img(raw):
        with Image.open(io.BytesIO(raw)) as image:mime=Image.MIME[image.format]
        return '<img alt="Хуудас 10" src="data:'+mime+';base64,'+base64.b64encode(raw).decode()+'">'
    left=img(old);right=img(candidate) if candidate else '<p>Шинэ candidate байхгүй. Reference/app preflight хангагдаагүй бол AI request явуулахгүй.</p>'
    checks='Илүү/нийлсэн эрхтэн, халхлалт · Эвхмэл цаасан шувуу/цэнхэр далавч · Цонх/өрөө · Нүүр/үс · Хувцас/харьцаа · Гар–эд зүйлийн үйлдэл · Сэтгэл хөдлөл · Зохиомж'
    return ('<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>W12 · Page10 харьцуулалт</title><style>body{font-family:system-ui;margin:24px;background:#f5f3ed;color:#24312c}main{max-width:1200px;margin:auto}.pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}article{background:white;padding:16px;border-radius:12px}img{width:100%;height:auto}code{overflow-wrap:anywhere;font-size:12px}@media(max-width:650px){.pair{grid-template-columns:1fr}}</style><main>'
        '<h1>Хуудас 10 · Хуучин / candidate</h1><p>'+html.escape(order['plan']['pages'][9]['text'])+'</p><p>'+html.escape(status)+'</p><div class="pair"><article><h2>Эх зураг · хадгалагдсан</h2>'+left+'<code>'+sha(old)+'</code></article>'
        '<article><h2>Candidate · зөвшөөрөл/release биш</h2>'+right+'<code>'+html.escape(candidate_sha or 'NOT_GENERATED')+'</code></article></div>'
        '<p>Хүний үнэлгээ PENDING. Automatic identity/anatomy UNKNOWN. Production NOT_READY.</p><p>'+checks+'</p></main></html>').encode('utf-8')
