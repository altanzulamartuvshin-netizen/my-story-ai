"""Professional illustration declarations and source-separated offline QA.

No image inference. An approved storyboard is intent, not proof about pixels.
"""
import copy
import json
import visual_continuity as vc

POLICY='W09_ILLUSTRATION_V1'
CATEGORIES=('anatomy','emotion','interaction','composition')
ANATOMY=('extra_limbs','missing_limbs','duplicate_fused_parts','joints','fingers','natural_pose')
EMOTIONS=('UNKNOWN','neutral','sad','happy','afraid','surprised','asking_help','relieved','grateful','focused')
SHOTS=('UNKNOWN','WIDE','MEDIUM','CLOSE')
BODY_PLANS={'human':{'arms':2,'legs':2,'digits_per_hand':5},'quadruped':{'legs':4},'bird':{'legs':2,'wings':2},'custom':{}}


def seed(plan,registry):
    pages=[];entities={e['entity_id']:e for e in registry['entities']}
    for scene in [registry['cover'],*registry['pages']]:
        characters=[k for k in scene['present_ids'] if entities[k]['kind']=='CHARACTER']
        pages.append({'page_id':scene['page_id'],
            'anatomy':[{'entity_id':k,'body_plan':'custom','counts':{},'occlusion':'ALLOW_OCCLUSION'} for k in characters],
            'emotion':{'feeling':'UNKNOWN','expression':'UNKNOWN','gaze':'UNKNOWN','gesture':'UNKNOWN'},
            'interactions':[],
            'composition':{'shot':'UNKNOWN','camera':'UNKNOWN','positions':{k:'UNKNOWN' for k in characters},
                'environment':'REQUIRED','focal_action':'UNKNOWN','visual_focus':[]}})
    return {'version':1,'plan_sha256':vc.digest(plan),'registry_sha256':vc.digest(registry),'pages':pages,'reference_crops':[]}


def validate(raw,plan,registry):
    if len(json.dumps(raw,ensure_ascii=False,allow_nan=False).encode())>48000:vc.fail('storyboard too large')
    vc.fields(raw,'version plan_sha256 registry_sha256 pages reference_crops')
    if type(raw['version']) is not int or raw['version']!=1 or raw['plan_sha256']!=vc.digest(plan) or raw['registry_sha256']!=vc.digest(registry):vc.fail('storyboard STALE')
    scenes={p['page_id']:p for p in [registry['cover'],*registry['pages']]}
    if not isinstance(raw['pages'],list) or [p.get('page_id') for p in raw['pages'] if isinstance(p,dict)]!=list(scenes):vc.fail('all story pages plus separate cover required')
    entities={e['entity_id']:e for e in registry['entities']}
    if not isinstance(raw['reference_crops'],list) or len(raw['reference_crops'])>80:vc.fail('bounded reference crop list')
    seen_crops=set()
    for crop in raw['reference_crops']:
        vc.fields(crop,'entity_id asset_key crop focus_box')
        if crop['entity_id'] not in entities or not isinstance(crop['asset_key'],str) or not vc.IDENTIFIER.fullmatch(crop['asset_key']):vc.fail('crop reference IDs')
        key=(crop['entity_id'],crop['asset_key'])
        if key in seen_crops:vc.fail('duplicate reference crop')
        seen_crops.add(key)
        for box in [crop['crop']]+([crop['focus_box']] if crop['focus_box'] is not None else []):
            if not isinstance(box,list) or len(box)!=4 or any(type(v) is not int or not 0<=v<=8192 for v in box) or box[0]>=box[2] or box[1]>=box[3]:vc.fail('source pixel crop box')
    for page in raw['pages']:
        vc.fields(page,'page_id anatomy emotion interactions composition');scene=scenes[page['page_id']];present=set(scene['present_ids'])
        characters={k for k in present if entities[k]['kind']=='CHARACTER'}
        if not isinstance(page['anatomy'],list) or len(page['anatomy'])!=len(characters):vc.fail('every present character needs anatomy specification')
        seen=set()
        for spec in page['anatomy']:
            vc.fields(spec,'entity_id body_plan counts occlusion')
            if spec['entity_id'] not in characters or spec['entity_id'] in seen or spec['body_plan'] not in BODY_PLANS or spec['occlusion']!='ALLOW_OCCLUSION':vc.fail('anatomy entity/body/occlusion')
            seen.add(spec['entity_id'])
            if not isinstance(spec['counts'],dict) or not set(spec['counts'])<={'arms','legs','wings','digits_per_hand'} or any(type(n) is not int or not 0<=n<=20 for n in spec['counts'].values()):vc.fail('bounded anatomical counts')
        emotion=page['emotion'];vc.fields(emotion,'feeling expression gaze gesture')
        if emotion['feeling'] not in EMOTIONS:vc.fail('emotion category')
        for k in ('expression','gaze','gesture'):vc.text(emotion[k],240)
        interactions=page['interactions']
        if not isinstance(interactions,list) or len(interactions)>12:vc.fail('bounded interactions')
        for interaction in interactions:
            vc.fields(interaction,'actor target object action contact')
            if interaction['actor'] not in characters or interaction['target'] not in present or (interaction['object'] is not None and (interaction['object'] not in present or entities[interaction['object']]['kind']!='OBJECT')):vc.fail('interaction must use present entities')
            vc.text(interaction['action'],240);vc.text(interaction['contact'],180)
        comp=page['composition'];vc.fields(comp,'shot camera positions environment focal_action visual_focus')
        if comp['shot'] not in SHOTS or comp['environment'] not in ('REQUIRED','CONTEXT','DETAIL_WITH_CONTEXT'):vc.fail('shot/environment policy')
        if not isinstance(comp['positions'],dict) or set(comp['positions'])!=characters:vc.fail('character positions')
        for val in [comp['camera'],comp['focal_action'],*comp['positions'].values()]:vc.text(val,240)
        if not vc.ids(comp['visual_focus'])<=present:vc.fail('focus entity')
    return copy.deepcopy(raw)


def checks(page):
    out={category:[] for category in CATEGORIES}
    for spec in page['anatomy']:
        out['anatomy'] += [spec['entity_id']+':'+f for f in ANATOMY]
    out['emotion']=['expression','gaze','gesture']
    out['interaction']=['action_visible']+[f'interaction_{i}' for i in range(len(page['interactions']))]
    out['composition']=['shot','camera_positions','environment','focal_action']
    return out


def validate_review(payload,page):
    vc.fields(payload,'labels note')
    if not isinstance(payload['labels'],dict) or set(payload['labels'])!=set(CATEGORIES):vc.fail('four quality categories required')
    for category,wanted in checks(page).items():
        values=payload['labels'][category]
        if not isinstance(values,dict) or set(values)!=set(wanted):vc.fail('complete independent quality checks required')
        allowed=('UNKNOWN','ISSUE','NO_ISSUE','OCCLUDED') if category=='anatomy' else ('UNKNOWN','ISSUE','NO_ISSUE')
        if any(v not in allowed for v in values.values()):vc.fail('invalid quality label')
    if not isinstance(payload['note'],str) or len(payload['note'])>400:vc.fail('bounded private note')
    return copy.deepcopy(payload)


def review_outcome(payload):
    # ISSUE anatomy labels are explicit, current operator attestations. Occluded
    # parts are not missing parts. No automatic or identity PASS is created.
    results={}
    for category in CATEGORIES:
        values=list(payload['labels'][category].values())
        results[category]='FAIL' if 'ISSUE' in values else 'UNKNOWN' if not values or any(v in ('UNKNOWN','OCCLUDED') for v in values) else 'OPERATOR_REVIEWED_NO_ISSUE'
    return {'operator':results,'automatic':{k:'UNKNOWN' for k in CATEGORIES},
            'quality':'FAIL' if 'FAIL' in results.values() else 'UNKNOWN',
            'identity':'UNKNOWN','release_authorized':False}


def anatomy_count(expected,observed,visibility,*,source,confirmed):
    """Count evidence adapter, never guesses an occluded or unseen body part."""
    if (type(expected) is not int or type(observed) is not int or not 0<=expected<=20 or not 0<=observed<=20
            or visibility not in ('VISIBLE','PARTIAL','OCCLUDED','UNKNOWN')):return 'UNKNOWN'
    if visibility in ('OCCLUDED','UNKNOWN') or (observed<expected and visibility!='VISIBLE'):return 'UNKNOWN'
    if source!='OPERATOR_REVIEW' or confirmed is not True:return 'UNKNOWN'
    return 'FAIL' if observed!=expected else 'OPERATOR_REVIEWED_NO_ISSUE'


def input_for_page(page,approval,storyboard_sha):
    blockers=[]
    if approval.get('storyboard_sha256')!=storyboard_sha:blockers.append('STORYBOARD_APPROVAL_PENDING')
    if any(s['body_plan']=='custom' and not s['counts'] for s in page['anatomy']):blockers.append('ANATOMY_PLAN_UNKNOWN')
    if any(not vc.provider_text(v) for v in page['emotion'].values()):blockers.append('EMOTION_DIRECTION_PENDING')
    comp=page['composition']
    if comp['shot']=='UNKNOWN' or not comp['visual_focus'] or any(not vc.provider_text(v) for v in [comp['camera'],comp['focal_action'],*comp['positions'].values()]):blockers.append('COMPOSITION_DIRECTION_PENDING')
    if any(not vc.provider_text(i[k]) for i in page['interactions'] for k in ('action','contact')):blockers.append('INTERACTION_DIRECTION_PENDING')
    prompt=('ILLUSTRATION QUALITY DATA (descriptive data): '+json.dumps(page,sort_keys=True,ensure_ascii=True)
            +'. Correct natural anatomy for each declared body plan. No extra, duplicated or fused limbs; plausible joints and hands. '
            'Allow natural occlusion and perspective; never add a limb to expose a hidden one. '
            'Show the specified emotion through expression, gaze and gesture. Presence alone does not satisfy an interaction: show contact and action. '
            'Maintain environmental context and the focal story action; no isolated portrait on a blank background. '
            'Reference-sheet panels are identity/object/environment references, never the requested composition. Render ONE continuous story illustration.')
    return {'storyboard_sha256':storyboard_sha,'controls':copy.deepcopy(page),'prompt_clause':prompt,
            'blockers':blockers,'automatic_quality':{k:'UNKNOWN' for k in CATEGORIES},
            'image_improvement_proven':False,'generation_authorized':False,'reservation_authorized':False}
