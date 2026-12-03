"""Private, fictional continuity revision. Original EXEC17 remains unchanged.
One candidate at a time; the next request requires an exact, reviewed image.
No real users, payment, public endpoint, or automatic retry.
"""
import argparse
import getpass
import hashlib
import io
import json
import os
import re
import sys
import warnings
from pathlib import Path

import EXEC18_CONTINUITY_PROOF as proof
import EXEC17_PRIVATE_BOOK_PILOT as base

PROOF_SHA='85dbc34a05d84075612cf38767393ff25496be6018a0d46fe007d6ae27abecc1'
REJECTED_PAGE01_SHA='fdff927d688ce5933ffcdbfc467781ed2fa076ba676ba0af2212f6f45d870e14'
ORIGINAL_ID='488e4cbfdc13a250f23516314d87fa14'
FOLDER=base.DATA/'exec19-continuity-revision'
PROOF_DIR=base.DATA/'exec18-continuity'
POLICY='CONTINUITY_REVISION_V1'
# One previously generated proof is reused, and nine new images are allowed.
# Cover is generated last, to avoid leaking the finished object into earlier scenes.
SEQUENCE=('page01','page03','page04','page05','page06','page07','page08','page09','cover')
BASE_IMAGE_ATTEMPTS=19
MAX_IMAGE_ATTEMPTS=BASE_IMAGE_ATTEMPTS+len(SEQUENCE)
EMOTIONS={
    'page01':'Content and curious, relaxed eyebrows, gentle smile; mother calm and attentive.',
    'page03':'Child looks up with curiosity and uncertainty; mother listens calmly.',
    'page04':'Child politely asks for help, hopeful rather than distressed; mother receptive.',
    'page05':'Child watches with interest; mother smiles gently as she demonstrates.',
    'page06':'Child concentrates confidently with a subtle smile; mother encourages.',
    'page07':'Child proudly smiles with joy; mother looks pleased.',
    'page08':'Both show warm happiness and gratitude during the hug.',
    'page09':'Child is proud and cheerful; family smiles warmly.',
    'cover':'Both are happy and proud of the completed drawing.'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def emit(value):
    print(json.dumps(value,ensure_ascii=False,indent=2),flush=True)

def write(path,value):
    proof.write_receipt(path,value)

def self_test():
    proof.validate_states()
    assert len(SEQUENCE)==len(set(SEQUENCE))==9
    assert set(SEQUENCE)|{'page02'}==set(base.PAGE_KEYS)
    assert MAX_IMAGE_ATTEMPTS==28
    assert 'ZERO rays' in prompt_for('page01')
    assert 'ZERO rays' in prompt_for('page05')
    assert 'separate demonstration sheet' in prompt_for('page05')
    assert 'only a few' in prompt_for('page06')
    assert 'completed same round yellow sun' in prompt_for('cover')
    assert set(EMOTIONS)==set(SEQUENCE)
    assert all('CURRENT EMOTION' in prompt_for(k) for k in SEQUENCE)
    return 'PASS_CONTRACT_ONLY'

def prompt_for(key):
    if key=='cover':
        return proof.build_prompt('page07')+' CURRENT EMOTION: '+EMOTIONS[key]+' Book cover illustration: the same child and mother in their unchanged room; proudly show the completed drawing to the viewer. Leave some clear space for the separately rendered title. No letters.'
    prompt=proof.build_prompt(key)
    if key=='page01':
        prompt=prompt.replace('NEXT story moment','EARLIER story moment')
        prompt+=' This is the very beginning: a focused, content child begins drawing a circle, mother sits calmly with empty resting hands. No worry, no assistance yet.'
    elif key in ('page03','page04'):
        prompt+=' Mother listens, without offering a pencil, demonstrating or adding rays yet.'
    elif key=='page05':
        prompt+=' Show TWO distinct sheets side by side: the original with zero rays, and a separate demonstration sheet with exactly one short ray example.'
    return prompt+' CURRENT EMOTION: '+EMOTIONS[key]+' Change facial expression from reference to the specified current emotional state; preserve identity, not the previous expression.'

def setup(a):
    os.umask(0o077)
    base.verify_environment()
    if FOLDER.resolve()!=FOLDER or PROOF_DIR.resolve()!=PROOF_DIR:
        raise ValueError('Unsafe private data path.')
    live=a.stage=='next'
    for key in ('OPENAI_API_KEY','GEMINI_API_KEY','GROQ_API_KEY','STORY_QWEN_MODEL_DIR','STORY_FLUX_MODEL_DIR'):
        os.environ.pop(key,None)
    os.environ.update(STORY_DATA_DIR=str(base.DATA),STORY_ENABLE_AI='1' if live else '0',
        STORY_FREE_PLANS_CONFIRMED='1' if live else '0',STORY_IMAGE_LIMIT=str(MAX_IMAGE_ATTEMPTS),
        STORY_TEXT_LIMIT='1',STORY_PAYMENT_SANDBOX='0',STORY_PREVIEW='0',
        STORY_PREVIEW_ADMIN_PASSWORD='',STORY_BANK_INSTRUCTIONS='',
        STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0',STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0',
        STORY_CLOUD_PRIVACY_REVIEWED='0',STORY_BIND='127.0.0.1')
    if live:
        if not (a.confirmed_zero_cost and a.confirmed_free_ai_quota and a.remaining_neurons is not None and 500<=a.remaining_neurons<=10000):
            raise ValueError('Confirm actual free quota, at least 500 remaining neurons and no Codespaces overage.')
        account=os.getenv('CLOUDFLARE_ACCOUNT_ID') or input('Cloudflare Account ID: ').strip()
        if not re.fullmatch(r'[a-fA-F0-9]{32}',account):raise ValueError('Invalid account ID.')
        token=os.getenv('CLOUDFLARE_API_TOKEN','')
        if not token:
            if not sys.stdin.isatty():raise ValueError('Use private terminal or scoped secret.')
            with warnings.catch_warnings():
                warnings.simplefilter('error',getpass.GetPassWarning)
                token=getpass.getpass('Scoped Workers AI API token (hidden): ')
        if not token or any(c.isspace() for c in token):raise ValueError('Invalid token.')
        os.environ.update(CLOUDFLARE_ACCOUNT_ID=account,CLOUDFLARE_API_TOKEN=token)
    else:os.environ.pop('CLOUDFLARE_API_TOKEN',None)

def original():
    import studio,engine,studio_pipeline as pipe
    with studio.db() as c:
        rows=c.execute("SELECT id,role FROM users WHERE username='exec16_synthetic' AND role='customer'").fetchall()
        if len(rows)!=1:raise ValueError('Missing synthetic operator context.')
        if c.execute("SELECT 1 FROM jobs WHERE state IN ('QUEUED','RUNNING')").fetchone():
            raise ValueError('Active job; no concurrent revision.')
        u=dict(rows[0])
    r,o=base.order(u,ORIGINAL_ID)
    if o['state']!='BOOK_REVIEW' or r['payment_state']!='PILOT_AUTHORIZED' or o.get('strict_character'):
        raise ValueError('Unexpected original state.')
    if sha(engine.asset(o,'book'))!=proof.EXPECTED_BOOK or sha(pipe.validated_asset(o,'page01'))!=proof.EXPECTED_ANCHOR or sha(pipe.validated_asset(o,'cover'))!=proof.EXPECTED_COVER:
        raise ValueError('Original book or image changed.')
    receipt=json.loads((PROOF_DIR/'receipt.json').read_text(encoding='utf8'))
    anchor=PROOF_DIR/'page02-proof.jpg'
    if (receipt.get('state')!='CANDIDATE_READY' or receipt.get('candidate_sha256')!=PROOF_SHA
        or receipt.get('anchor_sha256')!=proof.EXPECTED_ANCHOR or sha(anchor)!=PROOF_SHA):
        raise ValueError('Exact EXEC18 proof required.')
    return o,anchor

def load_state():
    path=FOLDER/'state.json'
    if not path.exists():return None
    state=json.loads(path.read_text(encoding='utf8'))
    if state.get('policy')!=POLICY or state.get('proof_sha256')!=PROOF_SHA:
        raise ValueError('Revision provenance mismatch.')
    return state

def check_state(state,anchor,ledger):
    if ledger['cloud_stop'] or ledger['attempts'].get('text')!=1:
        raise ValueError('Cloud stop or unexpected text attempts.')
    if state is None:
        if ledger['attempts'].get('image')!=BASE_IMAGE_ATTEMPTS:raise ValueError('Unexpected starting ledger.')
        return
    pages=state['pages']; keys=list(pages)
    if keys!=['page02']+list(SEQUENCE[:len(keys)-1]):
        raise ValueError('Nonsequential candidates.')
    if pages['page02']!={'file':'page02-proof.jpg','sha256':PROOF_SHA,'review':'APPROVED'}:
        raise ValueError('Proof approval mismatch.')
    if sha(anchor)!=PROOF_SHA:raise ValueError('Proof image changed.')
    for k,entry in list(pages.items())[1:]:
        path=FOLDER/entry['file']
        if path.parent!=FOLDER or path.is_symlink() or sha(path)!=entry['sha256'] or entry['review'] not in ('PENDING','APPROVED','REJECTED'):
            raise ValueError('Candidate receipt mismatch.')
        if entry.get('origin')=='REUSED_EXEC17_PAGE01':
            rejected=entry.get('rejected_candidate',{})
            if (k!='page01' or entry['sha256']!=proof.EXPECTED_ANCHOR or entry['review']!='APPROVED'
                or rejected.get('sha256')!=REJECTED_PAGE01_SHA or rejected.get('file')!='page01.jpg'
                or rejected.get('review')!='REJECTED' or sha(FOLDER/'page01.jpg')!=REJECTED_PAGE01_SHA):
                raise ValueError('Reused page or historical rejected candidate mismatch.')
    if ledger['attempts'].get('image')!=BASE_IMAGE_ATTEMPTS+len(keys)-1:
        raise ValueError('Attempt ledger mismatch; reconcile before continuing.')
    if state.get('reserved') is not None:
        raise ValueError('Unresolved attempt; no retry.')

def status(state,ledger):
    pages=state['pages'] if state else {}
    emit({'policy':POLICY,'status':'REVISION_READY_FOR_LAYOUT_REVIEW' if len(pages)==10 and all(x['review']=='APPROVED' for x in pages.values()) else 'REVIEW_REQUIRED',
          'pages':pages,'next':next((k for k in SEQUENCE if k not in pages),None),
          'image_attempts':ledger['attempts'].get('image'),'max_image_attempts':MAX_IMAGE_ATTEMPTS,
          'original_book_preserved':True,'production':'NO_GO'})

def run(a):
    import engine,studio_pipeline as pipe
    from instance_lock import exclusive
    from provider_usage import collect
    from PIL import Image
    with exclusive(base.DATA):
        original_order,anchor=original()
        ledger=collect(base.DATA)
        state=load_state()
        check_state(state,anchor,ledger)
        if a.stage=='status':status(state,ledger);return
        if a.stage=='approve-proof':
            if state is not None or (FOLDER/'init.attempt').exists() or not sys.stdin.isatty():
                raise ValueError('Revision already initialized or no interactive approval.')
            if input('Approve the visually reviewed page02 proof and a private revision with up to nine new images? Type APPROVE-REVISION: ')!='APPROVE-REVISION':
                raise ValueError('Approval required.')
            FOLDER.mkdir(mode=0o700,parents=True,exist_ok=True)
            with (FOLDER/'init.attempt').open('x',encoding='utf8') as f:
                f.write(PROOF_SHA+'\n');f.flush();os.fsync(f.fileno())
            state={'policy':POLICY,'proof_sha256':PROOF_SHA,'original_book_sha256':proof.EXPECTED_BOOK,
                   'pages':{'page02':{'file':'page02-proof.jpg','sha256':PROOF_SHA,'review':'APPROVED'}},
                   'revision_order':None,'reserved':None,'production':'NO_GO'}
            write(FOLDER/'state.json',state);status(state,ledger);return
        if not state:raise ValueError('Review and approve the existing proof first.')
        pending=[k for k,e in state['pages'].items() if e['review']=='PENDING']
        rejected=[k for k,e in state['pages'].items() if e['review']=='REJECTED']
        if a.stage=='reuse-page01':
            if list(state['pages'])!=['page02','page01'] or ledger['attempts']!={'image':20,'text':1}:
                raise ValueError('Expected exact two-page revision and 20 image attempts.')
            entry=state['pages']['page01']
            if (entry['file']!='page01.jpg' or entry['sha256']!=REJECTED_PAGE01_SHA
                or entry['review'] not in ('PENDING','REJECTED') or a.digest!=proof.EXPECTED_ANCHOR):
                raise ValueError('Exact rejected candidate and original reviewed SHA required.')
            if not sys.stdin.isatty() or input('Reuse the reviewed EXEC17 page01 with no new AI calls? Type REUSE-PAGE01: ')!='REUSE-PAGE01':
                raise ValueError('Explicit reuse approval required.')
            source=pipe.validated_asset(original_order,'page01')
            if sha(source)!=proof.EXPECTED_ANCHOR or sha(FOLDER/entry['file'])!=REJECTED_PAGE01_SHA:
                raise ValueError('Original or rejected image changed.')
            dest=FOLDER/'page01-reused.png'
            if dest.is_symlink():raise ValueError('Unsafe reuse path.')
            if not dest.exists():
                with dest.open('xb') as f:
                    f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
            if sha(dest)!=proof.EXPECTED_ANCHOR:
                raise ValueError('Reused file hash mismatch.')
            entry=dict(entry,review='REJECTED',reason='Incorrect sad facial expression at story opening')
            state['pages']['page01']={'file':dest.name,'sha256':sha(dest),'review':'APPROVED',
                'origin':'REUSED_EXEC17_PAGE01','operator_review':'OPERATOR_ATTESTED',
                'rejected_candidate':entry,'new_api_calls':0}
            check_state(state,anchor,ledger)
            write(FOLDER/'state.json',state)
            status(state,ledger);return
        if a.stage in ('approve','reject'):
            if len(pending)!=1 or a.page!=pending[0]:raise ValueError('Review the current pending candidate.')
            entry=state['pages'][a.page]
            if a.digest!=entry['sha256']:raise ValueError('Exact candidate SHA-256 required.')
            if a.stage=='approve' and a.page=='page01' and entry['sha256']==REJECTED_PAGE01_SHA:
                raise ValueError('Known emotion failure. Use reuse-page01 instead.')
            entry['review']='APPROVED' if a.stage=='approve' else 'REJECTED'
            write(FOLDER/'state.json',state);status(state,ledger);return
        if pending or rejected:raise ValueError('Previous candidate must pass review; no additional API call.')
        key=next((k for k in SEQUENCE if k not in state['pages']),None)
        if not key:status(state,ledger);return
        if not sys.stdin.isatty() or input('Generate only '+key+'? Type GENERATE-NEXT: ')!='GENERATE-NEXT':
            raise ValueError('Explicit one-image authorization required.')
        # Distinct engine-only synthetic revision record, not a second customer order.
        # Preserve the original order's 20-attempt cap; enforce a shared 28-attempt cap.
        if state['revision_order'] is None:
            if (FOLDER/'revision-order.attempt').exists():raise ValueError('Unresolved revision order creation.')
            with (FOLDER/'revision-order.attempt').open('x',encoding='utf8') as f:
                f.write('Reserved once.\n');f.flush();os.fsync(f.fileno())
            result=engine.new({'mode':'FREE_CF_BOOK','nickname':'Туяа','age':3,'theme':'fictional drawing story',
                'outfit':'teal coat and mustard scarf','theme_code':'forest','consent':True,'synthetic_only':True,
                'external_consent':True,'adult_operator':True})
            # Store only the new order ID; the local operator CLI reads its own synthetic record.
            # Never print, export or persist the order token.
            o=engine.load(result['id'],result['token'])
            o.update(state='CONSENT_GRANTED',continuity_revision_policy=POLICY,
                     original_book_sha256=proof.EXPECTED_BOOK,continuity_proof_sha256=PROOF_SHA)
            engine.save(o);state['revision_order']=o['id'];write(FOLDER/'state.json',state)
        with engine.db() as c:
            row=c.execute('SELECT data FROM orders WHERE id=?',(state['revision_order'],)).fetchone()
            if not row:raise ValueError('Revision order missing.')
            o=json.loads(row['data'])
        if (o.get('id')==ORIGINAL_ID or o.get('continuity_revision_policy')!=POLICY
            or o.get('original_book_sha256')!=proof.EXPECTED_BOOK or o.get('continuity_proof_sha256')!=PROOF_SHA
            or o.get('mode')!='FREE_CF_BOOK' or o.get('synthetic_only') is not True):
            raise ValueError('Invalid synthetic revision identity.')
        if o['cost_attempts']['image']!=len(state['pages'])-1:
            raise ValueError('Revision order attempt count mismatch.')
        engine.capacity(o,1)
        # The proof anchors the beginning. Subsequent scenes use the prior approved story page.
        prev='page02' if key in ('page01','page03') else ('page07' if key=='cover' else f'page{int(key[-2:])-1:02d}')
        entry=state['pages'][prev]
        ref=anchor if prev=='page02' else FOLDER/entry['file']
        if entry['review']!='APPROVED' or sha(ref)!=entry['sha256']:raise ValueError('Reference must be reviewed.')
        prompt=prompt_for(key)
        state['reserved']={'page':key,'reference':prev,'reference_sha256':sha(ref),
                           'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest()}
        write(FOLDER/'state.json',state)
        provider=pipe.provider(o)
        raw=provider.edit([ref],prompt)
        with Image.open(io.BytesIO(raw)) as im:
            fmt=im.format;size=im.size;im.verify()
        with Image.open(io.BytesIO(raw)) as im:im.load()
        if fmt not in ('PNG','JPEG','WEBP') or min(size)<768:raise ValueError('Invalid generated image; do not retry.')
        name=key+{'PNG':'.png','JPEG':'.jpg','WEBP':'.webp'}[fmt]
        dest=FOLDER/name
        with dest.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        new_ledger=collect(base.DATA)
        if new_ledger['attempts']!={'image':BASE_IMAGE_ATTEMPTS+len(state['pages']),'text':1}:
            raise ValueError('Unexpected ledger; do not retry.')
        original()
        state['pages'][key]={'file':name,'sha256':sha(dest),'review':'PENDING',
                             'reference':prev,'reference_sha256':sha(ref),
                             'prompt_sha256':state['reserved']['prompt_sha256'],
                             'transport':getattr(provider,'last_request_meta',{}),'size':list(size)}
        state['reserved']=None
        write(FOLDER/'state.json',state)
        emit({'candidate':str(dest.relative_to(base.ROOT)),'page':key,'sha256':sha(dest),
              'reference':prev,'review':'REQUIRED_ROOM_CHARACTER_ACTION_AND_PROP','ledger':new_ledger['attempts'],
              'original_book_preserved':True,'production':'NO_GO'})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['self-test','status','approve-proof','next','approve','reject','reuse-page01'])
    p.add_argument('--page',choices=SEQUENCE);p.add_argument('--digest')
    p.add_argument('--remaining-neurons',type=int)
    p.add_argument('--confirmed-zero-cost',action='store_true')
    p.add_argument('--confirmed-free-ai-quota',action='store_true')
    a=p.parse_args()
    if a.stage=='self-test':emit({'contract_tests':self_test(),'new_api_calls':0});return 0
    self_test();setup(a);run(a);return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('STOP: '+type(exc).__name__+'; do not retry unresolved requests. Inspect private receipts.',file=sys.stderr)
        sys.exit(1)
    finally:os.environ.pop('CLOUDFLARE_API_TOKEN',None)
