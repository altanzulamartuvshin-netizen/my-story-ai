"""Compile bounded observation jobs from arbitrary validated Scene Contracts.

Expected values stay in comparison jobs, never in observer prompts. Untranslated
labels and unsupported predicates are explicit review work, not guessed semantics.
"""
import copy
import math
import re
import scene_contract
from semantic_qa import canonical_sha, UNKNOWN

MATERIAL_QUESTIONS = {
    'description': 'Describe the main visible object, its surface texture and how it is constructed. If unclear say UNKNOWN.',
    'material': 'What material is the main visible object made of? Answer briefly, or UNKNOWN if uncertain.',
    'feathers': 'Are distinct feathers visibly present on the main object? Answer only YES, NO, or UNKNOWN.',
    'folds': 'Are distinct folded paper edges visibly present on the main object? Answer only YES, NO, or UNKNOWN.',
}


def compile_protocol(contract, descriptors):
    contract=scene_contract.validate(contract,plan_sha256=contract['plan_sha256'],revision=contract['revision'],page_count=len(contract['pages']))
    registry={row[key]:row for group,key in (('cast','cast_id'),('objects','object_id')) for row in contract[group]}
    if not isinstance(descriptors,dict) or not set(descriptors)<=registry.keys():raise ValueError('Unknown descriptor ID')
    entities={}
    for key,row in registry.items():
        neutral=descriptors.get(key)
        if neutral is not None and (not isinstance(neutral,str) or not re.fullmatch(r'[A-Za-z][A-Za-z -]{0,69}',neutral)):
            raise ValueError('Neutral English noun phrase required; no instructions')
        entities[key]={'neutral_label':neutral,'source_label':row['label'],'category':'CAST' if 'fictional' in row else 'OBJECT',
            'query':f'Describe any visible {neutral}. If absent or unclear say UNKNOWN.' if neutral else None,
            'status':'READY' if neutral else 'NEEDS_REVIEWED_TRANSLATION'}
    pages=[]
    for page in contract['pages']:
        expectations=[]
        for key in page['required_ids']:
            if key in entities:expectations.append({'entity_id':key,'predicate':'PRESENT','expected':True})
        for key in page['forbidden_ids']:
            if key in entities:expectations.append({'entity_id':key,'predicate':'PRESENT','expected':False})
        for key in page['scene']['object_ids']:
            expectations.append({'entity_id':key,'predicate':'DECLARED_STATE','expected':page['scene']['state'][key],
                                 'automatic_interpretation':UNKNOWN})
        pages.append({'page_id':page['page_id'],'expected_people':len(page['scene']['cast_ids']),
            'expectations':expectations,'action':{'source_text':page['scene']['action'],
            'observer_query':'Describe what the visible people are doing. If unclear say UNKNOWN.',
            'automatic_free_text_entailment':UNKNOWN}})
    return {'version':1,'status':'DRAFT','contract_sha256':canonical_sha(contract),'entities':entities,'pages':pages,
            'generation_authorized':False,'identity':UNKNOWN,'scope':'STRUCTURED_GENERAL_PROTOCOL; UNSUPPORTED_SEMANTICS_UNKNOWN'}


def crop_box(box,size,padding=0.18):
    if (not isinstance(box,dict) or set(box)!={'x_min','y_min','x_max','y_max'}
        or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in box.values())):
        raise ValueError('Invalid normalized box')
    x,y,X,Y=[box[k] for k in ('x_min','y_min','x_max','y_max')]
    if X<=x or Y<=y:raise ValueError('Empty box')
    w,h=size;dx=(X-x)*padding;dy=(Y-y)*padding
    pixels=(max(0,int((x-dx)*w)),max(0,int((y-dy)*h)),min(w,math.ceil((X+dx)*w)),min(h,math.ceil((Y+dy)*h)))
    if min(pixels[2]-pixels[0],pixels[3]-pixels[1])<16:raise ValueError('Crop too small')
    return list(pixels)


def region_plan(boxes,size):
    valid=[]
    for box in boxes[:5] if isinstance(boxes,list) else []:
        try:valid.append(crop_box(box,size))
        except ValueError:continue
    if valid:return [{'box':b,'source':'MODEL_DETECTION'} for b in valid[:2]]
    w,h=size
    return [{'box':[int(x*w),int(y*h),int(X*w),int(Y*h)],'source':'FIXED_OVERLAPPING_TILE'}
        for x,y,X,Y in ((0,0,.65,.65),(.35,0,1,.65),(0,.35,.65,1),(.35,.35,1,1))]


def observation_jobs(compiled,specifications=None):
    """Bind reviewed neutral questions to entity IDs, with no expected values."""
    automatic=specifications is None
    if automatic:
        specifications={key:{'questions':{'description':entity['query'],
            'details':'Describe visible face, hair, clothing and body proportions. If unclear say UNKNOWN.'
                if entity['category']=='CAST' else 'Describe visible surface texture, shape, colors and construction. If unclear say UNKNOWN.'}}
            for key,entity in compiled['entities'].items() if entity['status']=='READY'}
        if not specifications:return {}
    if not isinstance(specifications,dict) or not 1<=len(specifications)<=12:raise ValueError('Bounded observation specifications required')
    result={}
    for key,spec in specifications.items():
        if key not in compiled['entities'] or compiled['entities'][key]['status']!='READY':raise ValueError('Entity needs neutral translation')
        if not isinstance(spec,dict) or set(spec)!={'questions'}:raise ValueError('Observation specification fields')
        queries=spec['questions']
        if not isinstance(queries,dict) or not 1<=len(queries)<=6:raise ValueError('Bounded question map required')
        for feature,q in queries.items():
            if (not re.fullmatch('[a-z_]{1,40}',feature) or not isinstance(q,str) or not 1<=len(q)<=300
                or any(ord(c)<32 for c in q)):raise ValueError('Bounded question text required')
        result[key]={'neutral_label':compiled['entities'][key]['neutral_label'],'questions':copy.deepcopy(queries)}
    return result


def consensus(values):
    """Any known disagreement is UNKNOWN; unknown votes never create consensus."""
    if not values or any(v==UNKNOWN for v in values):return UNKNOWN
    return values[0] if all(v==values[0] for v in values) else UNKNOWN


def text_material(text):
    if not isinstance(text,str) or len(text)>8000:return UNKNOWN
    value=text.lower()
    if re.search(r'\b(?:no|not|without)\s+(?:[\w-]+\s+){0,4}(?:paper|origami|feathers?|feathered|living bird|live bird)\b',value):return UNKNOWN
    paper=bool(re.search(r'\b(origami|paper|papercraft|folded card)\b',value))
    live=bool(re.search(r'\b(feather(?:s|ed)?|living bird|live bird|real bird)\b',value))
    return 'PAPER_CRAFT' if paper and not live else 'LIVE_BIRD' if live and not paper else UNKNOWN


def material_from_calls(calls):
    # Neutral surface cues can strengthen an open answer, never override conflict.
    from semantic_qa import parse_answer
    answers=[text_material(calls.get(k,{}).get('answer')) for k in ('description','material')]
    feathers=parse_answer('adult_woman',calls.get('feathers',{}).get('answer'))
    folds=parse_answer('adult_woman',calls.get('folds',{}).get('answer'))
    if feathers=='YES' and folds=='YES':return UNKNOWN
    if feathers=='YES' and folds=='NO':answers.append('LIVE_BIRD')
    if folds=='YES' and feathers=='NO':answers.append('PAPER_CRAFT')
    known=[v for v in answers if v!=UNKNOWN]
    return consensus(known) if known else UNKNOWN


def review_queue(w04_alerts,manifest_sha256):
    return {'status':'AWAITING_HUMAN_REVIEW','generation_authorized':False,
        'items':[{'review_id':canonical_sha([manifest_sha256,row['page_id'],row['feature']])[:24],
            'page_id':row['page_id'],'feature':row['feature'],'source':'W04_UNSCORED_ALERT',
            'image_manifest_sha256':manifest_sha256,'human_label':UNKNOWN,'status':'PENDING',
            'allowed_labels':['ISSUE','NONISSUE',UNKNOWN],'model_prediction_hidden_in_annotation_view':True}
            for row in w04_alerts['checks']]}


def calibration_partition(records):
    """Split by independent book/subject group, not by pages of the same book."""
    groups={};seen=set()
    for row in records:
        if row['record_id'] in seen or row['split'] not in ('CALIBRATION','HOLDOUT'):raise ValueError('Duplicate/invalid annotation')
        seen.add(row['record_id']);group=row['independence_group']
        if group in groups and groups[group]!=row['split']:raise ValueError('Calibration/holdout group leakage')
        groups[group]=row['split']
    return {'calibration_count':sum(r['split']=='CALIBRATION' for r in records),
            'holdout_count':sum(r['split']=='HOLDOUT' for r in records),
            'independent_accuracy':UNKNOWN,'identity':UNKNOWN,'threshold_fitted':False}
