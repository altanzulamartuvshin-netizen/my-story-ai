"""One bounded, pre-approval revision for description-only fictional characters.
Archives are metadata snapshots of immutable revision-specific files. No generation here.
"""
import copy
import json
import time
import config
import engine
from personalization import VISUAL_CHOICES

KEYS=('master','angle')
FIELDS={'hair_color':'hair_color','hair_style':'hair_style','eye_color':'eye_color',
        'skin_tone':'skin_tone','face_shape':'features','outfit_style':'outfit'}
STATES=('CHARACTER_REVISION_PENDING','PREVIEW_FAILED','PREVIEW_READY')

def untouched(o):
    return (not o.get('approval') and not o.get('story_approval_sha256')
            and not o.get('preview_approval_sha256')
            and not any(k in o['assets'] for k in ('cover','preview','book','print','flipbook'))
            and not any(k.startswith('page') for k in o['assets']))

def available(o,row):
    return (o.get('state')=='PREVIEW_READY' and o.get('revision')==1
            and config.MAX_REVISION>=2 and o.get('synthetic_only') is True
            and o.get('reference_kind')=='description' and not o.get('strict_character')
            and len(o['plan']['pages'])==12 and not o.get('character_revision')
            and row.get('payment_state')=='UNPAID' and untouched(o)
            and all(k in o['assets'] for k in KEYS))

def snapshot(o):
    return {'profile':copy.deepcopy(o['profile']),
            'assets':{k:copy.deepcopy(o['assets'][k]) for k in KEYS if k in o['assets']}}

def archived_order(o,variant):
    snap=o.get('character_revision',{}).get(variant)
    if not snap:raise ValueError('Character version not available')
    return {**o,'profile':snap['profile'],'assets':snap['assets']}

def stage(o,row,body,validate):
    if not available(o,row):raise ValueError('Дүрийн засвар зөвхөн батлаагүй 13 хуудаст зохиомол номд нэг удаа боломжтой.')
    if type(body.get('revision')) is not int or body['revision']!=o['revision'] or body.get('master_sha256')!=o['assets']['master']['sha256']:
        raise ValueError('Дүрийн одоогийн хувилбарыг дахин нээнэ үү.')
    submitted=body.get('changes')
    if not isinstance(submitted,dict) or not submitted or not set(submitted)<=FIELDS.keys():
        raise ValueError('Засах төрхийн сонголтыг оруулна уу.')
    changes={}
    profile=copy.deepcopy(o['profile'])
    for k,v in submitted.items():
        if not isinstance(v,str) or v not in VISUAL_CHOICES[k]:raise ValueError('Төрхийн сонголт буруу.')
        target=FIELDS[k]; english=VISUAL_CHOICES[k][v]
        dest=profile if k=='outfit_style' else profile['appearance']
        if dest.get(target)!=english:
            dest[target]=english;changes[k]=english
    if not changes:raise ValueError('Одоогийн дүрээс өөр сонголт хийнэ үү.')
    for k in KEYS:validate(o,k)
    if o['mode']!='DEMO_FIXTURE':
        if not config.ready(o['mode']) or body.get('confirm_api_calls') is not True:
            raise ValueError('Үнэгүй AI горим болон тусдаа зөвшөөрөл шаардлагатай.')
        if o['mode'] in config.CLOUD_MODES:engine.check_cloud_stop()
    # Reserve sufficient capacity for two candidate images and the entire book.
    engine.capacity(o,2+len(o['plan']['pages'])+1)
    o['character_revision']={'original':snapshot(o),'active':'revised','changes':changes,'at':time.time()}
    o['profile']=profile
    for k in KEYS:o['assets'].pop(k)
    o['revision']+=1
    o['state']='CHARACTER_REVISION_PENDING';o['preview_phase']='select';o['progress']=0;o['error']=''
    engine.save(o)

def restore(o,body,validate):
    rev=o.get('character_revision') or {}
    if rev.get('active')!='revised' or o['state'] not in STATES or not untouched(o):
        raise ValueError('Өмнөх дүрийг энэ шатанд сэргээх боломжгүй.')
    if type(body.get('revision')) is not int or body['revision']!=o['revision'] or body.get('restore') is not True:
        raise ValueError('Өмнөх дүрээ сонгохыг батална уу.')
    original=archived_order(o,'original')
    for k in KEYS:validate(original,k)
    # Preserve even a partially produced replacement. Never erase previous files.
    rev['revised']=snapshot(o);rev['active']='original';rev['restored_at']=time.time()
    o['profile']=copy.deepcopy(original['profile'])
    for k in KEYS:o['assets'][k]=copy.deepcopy(original['assets'][k])
    o['state']='PREVIEW_READY';o['progress']=2;o['error']=''
    # The attempt remains consumed and revision remains monotonic.
    engine.save(o)

def prompt(o,style):
    rev=o['character_revision']
    return ('MASTER PORTRAIT. Edit the attached original fictional child illustration. Preserve age, identity, '
            'body proportions and every appearance detail not explicitly changed. Apply only these allowed '
            'visual changes: '+json.dumps(rev['changes'],ensure_ascii=False,sort_keys=True)+
            '. Original child-safe fully clothed full-body illustration, neutral background, no text or identifiers. '+style)

def approval_guard(o,body):
    if o.get('character_revision'):
        if (body.get('character_choice')!=o['character_revision']['active']
                or body.get('master_sha256')!=o['assets'].get('master',{}).get('sha256')
                or body.get('angle_sha256')!=o['assets'].get('angle',{}).get('sha256')):
            raise ValueError('Одоогийн дүрийн хоёр зургийг дахин харж батална уу.')

def view(o,row):
    rev=o.get('character_revision') or {}
    return {'available':available(o,row),'used':bool(rev),'active':rev.get('active'),
            'master_sha256':o['assets'].get('master',{}).get('sha256'),
            'angle_sha256':o['assets'].get('angle',{}).get('sha256'),
            'can_restore':rev.get('active')=='revised' and o['state'] in STATES and untouched(o),
            'archived':{v:list(rev[v]['assets']) for v in ('original','revised') if v in rev}}
