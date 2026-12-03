"""Bounded synthetic continuity proof; preserve EXEC17 and use at most one extra image call."""
import argparse
import getpass
import hashlib
import json
import os
import re
import sys
import warnings
from pathlib import Path

POLICY = 'SCENE_AND_PROP_CONTINUITY_V1'
ROOM = 'ROOM_01'
EXPECTED_BOOK = 'dfef2de9678a84d5f1fe45d35397993d3f889627747dc16659e84ba5eb55be81'
EXPECTED_ANCHOR = 'c6ca763868faaa0f8089194ecd3f2dd1f014450e6611a88510fcbcc7ad60b63f'
EXPECTED_COVER = 'bb3d2d8779645f7b185fffcaf1d80df8b763206ad46d5e6e78c4c98d9cee0556'

# Explicit scene timeline for the approved, fictional Tuyaa story.
# Page 9's visitors enter the existing room: no location change is stated in the Mongolian text.
STATES = (
    ('page01', ROOM, 'CIRCLE_NO_RAYS', 'NONE', 'Child begins the drawing at the table; mother is beside the child.'),
    ('page02', ROOM, 'CIRCLE_NO_RAYS', 'NONE', 'Child pauses and looks puzzled, holding a crayon above the unfinished circle on the paper; mother remains seated nearby.'),
    ('page03', ROOM, 'CIRCLE_NO_RAYS', 'NONE', 'Child points to the unfinished circle and looks up at the mother.'),
    ('page04', ROOM, 'CIRCLE_NO_RAYS', 'NONE', 'Child politely asks mother for help, looking at her.'),
    ('page05', ROOM, 'CIRCLE_NO_RAYS', 'ONE_RAY_DEMO', 'Mother demonstrates ONE short ray on a separate demonstration sheet. The child watches.'),
    ('page06', ROOM, 'PARTIAL_RAYS', 'DEMO_ASIDE', 'Child adds the first few rays to the original circle independently. Mother encourages nearby.'),
    ('page07', ROOM, 'COMPLETE_RAYS', 'DEMO_ASIDE', 'Child proudly holds up the completed yellow sun drawing.'),
    ('page08', ROOM, 'COMPLETE_RAYS', 'DEMO_ASIDE', 'Child and mother hug beside the table; the finished drawing remains visible.'),
    ('page09', ROOM, 'COMPLETE_RAYS', 'DEMO_ASIDE', 'Family members have joined them in the SAME room. Child shows the same completed paper drawing.'),
)
PROP = {
    'CIRCLE_NO_RAYS': 'The child paper contains one plain round yellow circle, with ZERO rays, ZERO spikes and ZERO radial strokes. It is NOT a completed sun.',
    'PARTIAL_RAYS': 'The child paper contains the same round yellow circle with only a few short yellow rays on one side; leave the other side unfinished.',
    'COMPLETE_RAYS': 'The child paper contains the completed same round yellow sun with rays all around it.',
}
DEMO = {
    'NONE': 'Do not introduce a demonstration sheet or an already finished sun drawing anywhere.',
    'ONE_RAY_DEMO': 'Only the separate demonstration sheet may show one ray example. The original child paper still has no rays.',
    'DEMO_ASIDE': 'The demonstration paper, if visible, remains set aside; never replace the original child drawing with it.',
}

def validate_states(states=STATES):
    if len(states)!=9 or [x[0] for x in states]!=[f'page{i:02d}' for i in range(1,10)]:
        raise ValueError('Expected nine sequential narrative pages.')
    if any(x[1]!=ROOM or x[2] not in PROP or x[3] not in DEMO or not x[4] for x in states):
        raise ValueError('Unrecognized scene state or unauthorized location transition.')
    if [x[2] for x in states]!=['CIRCLE_NO_RAYS']*5+['PARTIAL_RAYS']+['COMPLETE_RAYS']*3:
        raise ValueError('Premature or regressing prop state.')
    if [x[3] for x in states]!=['NONE']*4+['ONE_RAY_DEMO']+['DEMO_ASIDE']*4:
        raise ValueError('Demonstration prop appeared before its story event.')
    return True

def build_prompt(key):
    validate_states()
    matches=[x for x in STATES if x[0]==key]
    if len(matches)!=1:raise ValueError('Unknown page')
    _,room,prop,demo,action=matches[0]
    return (
        'Edit the supplied single storybook illustration into the NEXT story moment. '
        'KEEP THE SAME PHYSICAL ROOM AND CAMERA: preserve the reference window, shelves, walls, furniture, '
        'small wooden rectangular table, chairs, room geometry, warm daylight, object locations and perspective. '
        'Preserve the same fictional child with curly brown hair, teal outfit and mustard scarf, '
        'and the same mother with tied-back brown hair, beige sweater and dark trousers. '
        'Keep 3D storybook style, character scale and outfit. '
        'Only change the character gaze, expression, hands and action as needed: '+action+' '
        'CRITICAL CURRENT DRAWING STATE: '+PROP[prop]+' '+DEMO[demo]+' '
        'Correct the drawing even if the reference contains later-stage rays. '
        'Paper must be clearly visible and legible as a drawing, not text. '
        'No room redesign, new furniture, split screen, collage, floating sun, lettering or logo.'
    )

def self_test():
    validate_states()
    for key,_,_,_,_ in STATES:
        p=build_prompt(key)
        if 'SAME PHYSICAL ROOM' not in p or 'CRITICAL CURRENT DRAWING STATE' not in p:
            raise AssertionError('Missing continuity prompt rules')
    if 'ZERO rays' not in build_prompt('page02') or 'only a few' not in build_prompt('page06'):
        raise AssertionError('Prop state prompt mismatch')
    bad=list(STATES); row=list(bad[1]);row[2]='COMPLETE_RAYS';bad[1]=tuple(row)
    try:validate_states(bad)
    except ValueError:pass
    else:raise AssertionError('Premature rays not rejected')
    bad=list(STATES);row=list(bad[1]);row[1]='ROOM_02';bad[1]=tuple(row)
    try:validate_states(bad)
    except ValueError:pass
    else:raise AssertionError('Unplanned room change not rejected')
    return 'PASS_CONTRACT_ONLY_NOT_VISUAL_QA'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def emit(value):
    print(json.dumps(value,ensure_ascii=False,indent=2),flush=True)

def write_receipt(path,value):
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf8') as f:
        json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    tmp.replace(path)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['self-test','inspect','proof','proof-status'])
    p.add_argument('--remaining-neurons',type=int)
    p.add_argument('--confirmed-zero-cost',action='store_true')
    p.add_argument('--confirmed-free-ai-quota',action='store_true')
    a=p.parse_args()
    validate_states()
    if a.stage=='self-test':
        emit({'contract_tests':self_test(),'new_api_calls':0});return 0
    import EXEC17_PRIVATE_BOOK_PILOT as base
    from instance_lock import exclusive
    os.umask(0o077)
    base.verify_environment()
    data=base.DATA
    folder=data/'exec18-continuity'
    if folder.resolve()!=folder or not all((data/k).is_file() for k in ('receipt.json','orders.sqlite3','studio.sqlite3')):
        raise ValueError('Original private EXEC17 data required.')
    live=a.stage=='proof'
    for key in ('OPENAI_API_KEY','GEMINI_API_KEY','GROQ_API_KEY','STORY_QWEN_MODEL_DIR','STORY_FLUX_MODEL_DIR'):
        os.environ.pop(key,None)
    os.environ.update(STORY_DATA_DIR=str(data),STORY_ENABLE_AI='1' if live else '0',
        STORY_FREE_PLANS_CONFIRMED='1' if live else '0',STORY_IMAGE_LIMIT='19',STORY_TEXT_LIMIT='1',
        STORY_PAYMENT_SANDBOX='0',STORY_PREVIEW='0',STORY_PREVIEW_ADMIN_PASSWORD='',STORY_BANK_INSTRUCTIONS='',
        STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0',STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0',
        STORY_CLOUD_PRIVACY_REVIEWED='0',STORY_BIND='127.0.0.1')
    if live:
        if not (a.confirmed_zero_cost and a.confirmed_free_ai_quota and a.remaining_neurons is not None and 500<=a.remaining_neurons<=10000):
            raise ValueError('Verify actual Workers Free and Codespaces free quota before the single proof.')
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
        del token
    else:os.environ.pop('CLOUDFLARE_API_TOKEN',None)
    import engine, studio_pipeline as pipe, studio
    from provider_usage import collect
    with exclusive(data):
        ledger=collect(data)
        if a.stage=='proof-status':
            receipt=folder/'receipt.json'
            if not receipt.is_file():raise ValueError('No completed proof receipt; do not repeat a reserved call.')
            result=json.loads(receipt.read_text(encoding='utf8'))
            if result.get('state')=='CANDIDATE_READY':
                candidate=folder/result['filename']
                if candidate.parent!=folder or sha(candidate)!=result['candidate_sha256']:
                    raise ValueError('Candidate digest mismatch.')
            emit({'receipt':result,'ledger':ledger['attempts'],'production':'NO_GO'});return 0
        u,ch,d,plans,link,original_ledger=base.saved()
        if not link or original_ledger['attempts']!={'image':18,'text':1}:
            raise ValueError('Exact EXEC17 18-image, 1-text baseline required.')
        r,o=base.order(u,link['order_id'])
        if o['state']!='BOOK_REVIEW' or r['payment_state']!='PILOT_AUTHORIZED' or o.get('strict_character'):
            raise ValueError('Expected existing synthetic nonpayment book under review.')
        book=engine.asset(o,'book');anchor=pipe.validated_asset(o,'page01');cover=pipe.validated_asset(o,'cover')
        if sha(book)!=EXPECTED_BOOK or sha(anchor)!=EXPECTED_ANCHOR or sha(cover)!=EXPECTED_COVER:
            raise ValueError('Known EXEC17 evidence changed.')
        page02=pipe.validated_asset(o,'page02')
        report={'policy':POLICY,'contract_tests':self_test(),'previous_book_status':'CONTINUITY_FAIL_OWNER_REVIEW',
            'room_state':ROOM,'states':[{'page':k,'room':loc,'drawing':prop,'demo':demo,'action':action} for k,loc,prop,demo,action in STATES],
            'proof_target':'page02','reference':'existing page01 as room + character anchor',
            'anchor_sha256':sha(anchor),'original_page02_sha256':sha(page02),'ledger':ledger['attempts'],
            'new_api_calls':0,'production':'NO_GO'}
        if a.stage=='inspect':
            emit(report);return 0
        if (folder/'attempt.json').exists() or ledger['cloud_stop']:
            raise ValueError('Prior attempt or cloud stop; do not retry.')
        engine.capacity(o,1)
        if not sys.stdin.isatty() or input('Generate ONE proof image only? Type APPROVE-CONTINUITY-PROOF: ')!='APPROVE-CONTINUITY-PROOF':
            raise ValueError('Explicit single-proof approval required.')
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        prompt=build_prompt('page02')
        report['prompt_sha256']=hashlib.sha256(prompt.encode()).hexdigest()
        receipt={'policy':POLICY,'state':'RESERVED_UNKNOWN','anchor_sha256':sha(anchor),
            'original_page02_sha256':sha(page02),'original_book_sha256':sha(book),
            'prompt_sha256':report['prompt_sha256'],'production':'NO_GO'}
        with (folder/'attempt.json').open('x',encoding='utf8') as f:
            json.dump(receipt,f);f.flush();os.fsync(f.fileno())
        write_receipt(folder/'receipt.json',receipt)
        try:
            from PIL import Image
            import io
            provider=pipe.provider(o)
            raw=provider.edit([anchor],prompt)
            with Image.open(io.BytesIO(raw)) as im:
                fmt=im.format;size=im.size;im.verify()
            with Image.open(io.BytesIO(raw)) as im:im.load()
            if fmt not in ('JPEG','PNG','WEBP') or min(size)<768:
                raise ValueError('Invalid proof image.')
            filename={'JPEG':'page02-proof.jpg','PNG':'page02-proof.png','WEBP':'page02-proof.webp'}[fmt]
            candidate=folder/filename
            with candidate.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            if sha(book)!=EXPECTED_BOOK or sha(anchor)!=EXPECTED_ANCHOR or sha(page02)!=report['original_page02_sha256']:
                raise ValueError('Prior assets changed unexpectedly.')
            new_ledger=collect(data)
            if new_ledger['attempts']!={'image':19,'text':1}:
                raise ValueError('Unexpected usage ledger; no retry.')
            receipt.update(state='CANDIDATE_READY',filename=filename,candidate_sha256=sha(candidate),
                size=list(size),transport=getattr(provider,'last_request_meta',{}),
                visual_review='REQUIRED_ROOM_AND_ZERO_RAYS',new_api_calls=1)
            write_receipt(folder/'receipt.json',receipt)
            emit({'receipt':receipt,'candidate_path':str(candidate.relative_to(base.ROOT)),
                  'ledger':new_ledger['attempts'],'original_book_preserved':True,'production':'NO_GO'})
        except Exception:
            receipt['state']='STOPPED_NO_RETRY'
            write_receipt(folder/'receipt.json',receipt)
            raise
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('STOP: '+type(exc).__name__+'; no automatic retry. Use proof-status to reconcile.',file=sys.stderr)
        sys.exit(1)
    finally:os.environ.pop('CLOUDFLARE_API_TOKEN',None)
