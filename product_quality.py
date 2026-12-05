"""Admin review workspace using existing receipts. No inference/order write path."""
import hashlib
import json
import os
from pathlib import Path
import re
from autonomous_storybook_v21 import safe_read
from semantic_qa import canonical_sha,UNKNOWN
import scene_contract
import story_review

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'EVIDENCE/w05_multi_model_quality'
BASE=ROOT/'EVIDENCE/w04_real_image_quality'
IMAGES=Path(os.getenv('STORY_QUALITY_IMAGE_DIR',str(ROOT/'.venv/w04-real-assets')))
INDEX_SHA='6ca72c43f6987769eba487c5c1b3de7b1a26d1e0c741bd2013b728e579d246e7'
DATASET='naran-w05'
MODELS=('moondream2','florence2','dinov2')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,limit=2*1024**2):
    raw=safe_read(Path(path))
    if len(raw)>limit:raise ValueError('Quality artifact too large')
    return json.loads(raw)
def admin(user):
    if user.get('role')!='admin':raise PermissionError('Admin only')


def source():
    raw=safe_read(SOURCE/'evidence.json')
    if sha(raw)!=INDEX_SHA:raise ValueError('Quality source index changed')
    index=json.loads(raw);manifest=read(BASE/'verified-inputs.json');baseline=read(BASE/'checkpoint.json')
    def bound(name):
        raw=safe_read(SOURCE/name);expected=index['artifact_hashes_excluding_this_index_and_readme'][name]
        if len(raw)!=expected['bytes'] or sha(raw)!=expected['sha256']:raise ValueError('Quality receipt changed')
        return json.loads(raw)
    provenance=bound('provenance.json')
    if sha(safe_read(BASE/'checkpoint.json'))!=provenance['baseline_checkpoint_sha256']:
        raise ValueError('Baseline changed')
    if canonical_sha(manifest)!=baseline['input_manifest_sha256']:raise ValueError('Input manifest changed')
    report=bound('checkpoint.json');alerts=bound('human-review-queue.json');characters=bound('character-review-queue.json')
    appearance=bound('character-comparison.json');protocol=bound('general-protocol.json')
    if len(alerts['items'])!=6 or len(characters['items'])!=52:raise ValueError('Expected 58 source reviews')
    contract=read(ROOT/'samples/scene_contract_paper_bird_v1.json')['contract']
    contract['plan_sha256']=read(ROOT/'samples/w04_naran_protocol.json')['plan_sha256']
    scene_contract.validate(contract,plan_sha256=contract['plan_sha256'],revision=contract['revision'],page_count=12)
    if canonical_sha(contract)!=baseline['scene_contract_sha256'] or canonical_sha(contract)!=protocol['contract_sha256']:
        raise ValueError('Experimental contract changed')
    cases=[]
    for row in alerts['items']:
        if row['image_manifest_sha256']!=baseline['input_manifest_sha256']:raise ValueError('Alert input changed')
        cases.append({'id':row['review_id'],'page_id':row['page_id'],'kind':'SIGNAL','feature':row['feature'],
            'box':None,'allowed_labels':row['allowed_labels']})
    for row in characters['items']:
        key=row['image'];box=row['box']
        if row['image_sha256']!=manifest['images'][key]['sha256']:raise ValueError('Character input changed')
        if len(box)!=4 or any(type(x) is not int or not 0<=x<=1024 for x in box) or box[0]>=box[2] or box[1]>=box[3]:
            raise ValueError('Invalid review region')
        cases.append({'id':canonical_sha(['W05',key,row['region'],row['image_sha256'],box]),'page_id':key,
            'kind':'CHARACTER','feature':row['region'],'box':box,'allowed_labels':row['allowed_labels']})
    if len({c['id'] for c in cases})!=58:raise ValueError('Duplicate review IDs')
    receipts={}
    for key,spec in manifest['images'].items():
        receipts[key]={}
        for model in ('moon','florence','dino'):
            name=f'receipts/{model}/{key}.json';receipt=bound(name)
            if receipt['image_sha256']!=spec['sha256']:raise ValueError('Receipt/image mismatch')
            receipts[key][model]=index['artifact_hashes_excluding_this_index_and_readme'][name]['sha256']
    for key in ('master','angle'):
        if characters['reference_hashes'][key]!=manifest['images'][key]['sha256']:raise ValueError('Reference mismatch')
    context={'scope':'EXPERIMENT_ONLY_NOT_PRODUCTION_APPROVAL','source_index_sha256':INDEX_SHA,
        'contract_revision':contract['revision'],'contract_sha256':canonical_sha(contract),
        'plan_sha256':contract['plan_sha256'],'input_manifest_sha256':baseline['input_manifest_sha256'],
        'receipt_sha256':receipts,'review_context_digest':canonical_sha([baseline['manuscript_binding'],manifest['images']])}
    return {'context':context,'manifest':manifest,'cases':cases,'contract':contract,'report':report,'appearance':appearance}


def import_reviews(c,user,created):
    admin(user);data=source();binding=canonical_sha(data['context'])
    existing=c.execute('SELECT binding FROM quality_datasets WHERE id=?',(DATASET,)).fetchone()
    if existing:
        if existing['binding']!=binding:raise ValueError('Existing dataset is stale; explicit reconciliation required')
        return view(c,user)
    c.execute('INSERT INTO quality_datasets VALUES (?,?,?,?)',(DATASET,binding,json.dumps(data,ensure_ascii=False),created))
    c.executemany('INSERT INTO quality_cases VALUES (?,?,?,?)',[(DATASET,row['id'],row['page_id'],json.dumps(row,ensure_ascii=False)) for row in data['cases']])
    # Prepare review-only work for known errors, uncertainty and unscored alerts.
    # These proposals are withheld from the annotation payload until human save.
    targets={r['page_id'] for r in data['report']['metrics']['baseline']['rows'] if r['violation'] is True or r['violation']==UNKNOWN}
    targets|={r['page_id'] for r in data['report']['comparisons']['multi_model'] if r['status']=='EXPERIMENTAL_ISSUE'}
    for page in sorted(targets):
        payload=repair_payload(data,page,binding,'PENDING')
        c.execute('INSERT INTO quality_work_drafts VALUES (?,?,?,?,?,?)',(DATASET,page,'REPAIR','PENDING',json.dumps(payload,ensure_ascii=False),created))
    return view(c,user)


def image_bytes(key,snapshot=None):
    if key not in {'master','angle','cover',*(f'page{i:02d}' for i in range(1,13))}:raise ValueError('Invalid quality image')
    data=snapshot or source();spec=data['manifest']['images'][key]
    raw=safe_read(IMAGES/(key+'.png'))
    if len(raw)!=spec['bytes'] or sha(raw)!=spec['sha256']:raise ValueError('Quality image changed')
    return raw


def state(c):
    stored=c.execute('SELECT * FROM quality_datasets WHERE id=?',(DATASET,)).fetchone()
    if not stored:return None
    data=json.loads(stored['snapshot']);errors=[]
    try:
        latest=source()
        if canonical_sha(latest['context'])!=stored['binding'] or canonical_sha(data)!=canonical_sha(latest):raise ValueError('Quality context changed')
    except (ValueError,OSError,KeyError):errors.append('SOURCE_OR_CONTRACT_STALE')
    pixels={}
    for key in data['manifest']['images']:
        try:image_bytes(key,data);pixels[key]=True
        except (ValueError,OSError):pixels[key]=False
    return stored,data,errors,pixels


def page_binding(stored,data,page):
    return canonical_sha({'dataset_binding':stored['binding'],'page_id':page,
        'image_sha256':data['manifest']['images'][page]['sha256'],
        'references':{k:data['manifest']['images'][k]['sha256'] for k in ('master','angle')},
        'contract_revision':data['context']['contract_revision'],'receipts':data['context']['receipt_sha256'][page],
        'review_digest':data['context']['review_context_digest']})


def view(c,user):
    admin(user);loaded=state(c)
    if not loaded:return {'imported':False,'production':'NOT_READY'}
    stored,data,errors,pixels=loaded;pages=[]
    db_cases=[json.loads(row['payload']) for row in c.execute('SELECT payload FROM quality_cases WHERE dataset_id=? ORDER BY page_id,id',(DATASET,))]
    if canonical_sha(sorted(db_cases,key=lambda x:x['id']))!=canonical_sha(sorted(data['cases'],key=lambda x:x['id'])):
        errors.append('IMPORTED_CASES_CHANGED')
    for page in ['cover',*(f'page{i:02d}' for i in range(1,13))]:
        cases=[row.copy() for row in db_cases if row['page_id']==page];binding=page_binding(stored,data,page)
        current=not errors and all(pixels[k] for k in ('master','angle',page))
        row=c.execute('SELECT * FROM quality_page_reviews WHERE dataset_id=? AND page_id=?',(DATASET,page)).fetchone()
        try:review=json.loads(row['payload']) if row else None
        except ValueError:review=None
        valid=bool(row and review and current and row['binding']==binding
            and row['digest']==canonical_sha([binding,row['version'],review])
            and set(review) in ({'labels','scene_verdict','note'},{'labels','scene_verdict','note','reviewed_ids'})
            and isinstance(review['labels'],dict) and set(review['labels'])=={r['id'] for r in cases}
            and all(review['labels'][r['id']] in r['allowed_labels'] for r in cases)
            and ('reviewed_ids' not in review or isinstance(review['reviewed_ids'],list)
                and len(set(review['reviewed_ids']))==len(review['reviewed_ids'])
                and set(review['reviewed_ids'])<={r['id'] for r in cases}))
        reviewed=set(review.get('reviewed_ids',[r['id'] for r in cases])) if valid else set()
        for case in cases:
            case['human_label']=review['labels'][case['id']] if case['id'] in reviewed else UNKNOWN
            case['status']='REVIEWED' if case['id'] in reviewed else 'STALE' if row and not valid else 'PENDING'
        comparison=None
        if valid:
            auto=next((x for x in data['report']['comparisons']['multi_model'] if x['page_id']==page),None)
            char=next((x for x in data['appearance']['rows'] if x['image']==page),None)
            comparison={'automatic':None,'character':char,'identity':UNKNOWN,
                'human_confirmed_issues':[key for key,value in review['labels'].items() if value in ('ISSUE','INCONSISTENT')],
                'human_scene_verdict':review['scene_verdict'],'receipt_sha256':data['context']['receipt_sha256'][page]}
        drafts=[]
        for draft in c.execute('SELECT * FROM quality_work_drafts WHERE dataset_id=? AND page_id=?',(DATASET,page)):
            drafts.append({'kind':draft['kind'],'current':bool(valid and draft['review_digest']==row['digest']),
                           'payload':json.loads(draft['payload']) if valid else None})
        item={'page_id':page,'current':current,'binding_sha256':binding,'version':row['version'] if row else 0,
            'expected_scene':next((x for x in data['contract']['pages'] if x['page_id']==page),None),
            'review_digest':row['digest'] if valid else None,'cases':cases,'comparison':comparison,
            'note':review['note'] if valid else '', 'scene_verdict':review['scene_verdict'] if valid else UNKNOWN,
            'review_status':'REVIEWED' if valid else 'STALE' if row else 'PENDING','drafts':drafts,
            'character_review_status':'REVIEWED' if all(r['status']=='REVIEWED' for r in cases if r['kind']=='CHARACTER') else 'STALE' if row and not valid else 'PENDING'}
        try:story=story_review.view(c,data,item)
        except (ValueError,OSError,KeyError):story={'status':'BLOCKED','current':False,'context':None,'error':'Баталгаажсан эх өгүүлбэрийн мэдээлэл өөрчлөгдсөн.'}
        item['story_review']=story
        if story['current']:
            for case in cases:
                if case['kind']=='SIGNAL':case['human_label']=story['signals'][case['id']];case['status']='REVIEWED'
            auto=next((x for x in data['report']['comparisons']['multi_model'] if x['page_id']==page),None)
            story['comparison']={'automatic':auto,'human_checks':story['checks'],'human_overall':story['overall'],'identity':UNKNOWN}
            item['review_digest']=canonical_sha([row['digest'] if valid else None,story['review_digest']])
            item['review_status']='REVIEWED';item['scene_verdict']=story['overall']
            if comparison is None:comparison={'automatic':None,'character':None,'identity':UNKNOWN,'human_confirmed_issues':[],
                'human_scene_verdict':story['overall'],'receipt_sha256':data['context']['receipt_sha256'][page]}
            comparison.update(automatic=auto,human_scene_verdict=story['overall'],
                human_confirmed_issues=[r['id'] for r in cases if r['status']=='REVIEWED' and r['human_label'] in ('ISSUE','INCONSISTENT')]
                    +[k for k,v in story['checks'].items() if v=='MISMATCH'])
            item['comparison']=comparison
        for work in item['drafts']:
            draft=c.execute('SELECT review_digest,payload FROM quality_work_drafts WHERE dataset_id=? AND page_id=? AND kind=?',(DATASET,page,work['kind'])).fetchone()
            work['current']=bool(item['review_digest'] and current and draft['review_digest']==item['review_digest'])
            if story['current']:work['payload']=json.loads(draft['payload'])
        pages.append(item)
    return {'imported':True,'dataset_id':DATASET,'binding_sha256':stored['binding'],'scope':data['context']['scope'],
        'contract_revision':data['context']['contract_revision'],'production':'NOT_READY','identity':UNKNOWN,
        'entity_labels':{row[key]:row['label'] for group,key in (('cast','cast_id'),('objects','object_id'),('places','place_id')) for row in data['contract'][group]},
        'release_authorized':False,'generation_authorized':False,'case_count':len(db_cases),
        'pending':sum(case['status']!='REVIEWED' for page in pages for case in page['cases']),
        'story_reviewed_pages':sum(p['story_review']['current'] for p in pages),
        'story_pending_pages':sum(not p['story_review']['current'] for p in pages),
        'current':not errors and all(pixels.values()),'errors':errors,'pages':pages,
        'policy':{'fast_checker':'moondream2','optional_models':['florence2','dinov2'],'execution':'CACHED_RECEIPTS_ONLY',
                  'automatic_release_gate':False,'image_attempts':20,'image_attempt_limit':20}}


def save_review(c,user,body,created):
    admin(user);value=view(c,user)
    page=next((p for p in value.get('pages',[]) if p['page_id']==body.get('page_id')),None)
    if not page or not page['current'] or body.get('binding_sha256')!=page['binding_sha256']:
        raise ValueError('Stale image, contract or receipt; review cannot be saved')
    if type(body.get('version')) is not int or body['version']!=page['version']:raise ValueError('Concurrent review changed; reload')
    labels=body.get('labels')
    character_only=body.get('scope')=='CHARACTER'
    selected=[r for r in page['cases'] if not character_only or r['kind']=='CHARACTER']
    if not isinstance(labels,dict) or set(labels)!={r['id'] for r in selected}:raise ValueError('Save all selected review records')
    if any(labels[r['id']] not in r['allowed_labels'] for r in selected):raise ValueError('Invalid human label')
    note=body.get('note','');verdict=body.get('scene_verdict',UNKNOWN)
    if not isinstance(note,str) or len(note)>400 or any(ord(x)<32 and x not in '\n\t' for x in note):raise ValueError('Bounded admin note required')
    if verdict not in ('ISSUE','NONISSUE',UNKNOWN):raise ValueError('Invalid scene verdict')
    payload={'labels':labels,'scene_verdict':verdict,'note':note};version=body['version']+1
    if character_only:
        old=c.execute('SELECT payload FROM quality_page_reviews WHERE dataset_id=? AND page_id=?',(DATASET,page['page_id'])).fetchone()
        previous=json.loads(old['payload']) if old and page['character_review_status']=='REVIEWED' else None
        merged={r['id']:UNKNOWN for r in page['cases']};reviewed_ids=set()
        if previous:
            merged.update(previous['labels']);reviewed_ids.update(previous.get('reviewed_ids',previous['labels'].keys()))
        merged.update(labels);reviewed_ids.update(labels)
        payload.update(labels=merged,reviewed_ids=sorted(reviewed_ids),scene_verdict=previous['scene_verdict'] if previous else UNKNOWN)
    digest=canonical_sha([page['binding_sha256'],version,payload])
    result=c.execute('''INSERT INTO quality_page_reviews VALUES (?,?,?,?,?,?,?,?)
      ON CONFLICT(dataset_id,page_id) DO UPDATE SET version=excluded.version,binding=excluded.binding,
      digest=excluded.digest,payload=excluded.payload,actor=excluded.actor,created=excluded.created
      WHERE quality_page_reviews.version=?''',
      (DATASET,page['page_id'],version,page['binding_sha256'],digest,json.dumps(payload,ensure_ascii=False),user['id'],created,body['version']))
    if result.rowcount!=1:raise ValueError('Concurrent review changed; reload')
    return view(c,user)


def draft(c,user,body,created,*,plan=False):
    admin(user);value=view(c,user);page=next((p for p in value.get('pages',[]) if p['page_id']==body.get('page_id')),None)
    if not page or page['review_status']!='REVIEWED' or body.get('review_digest')!=page['review_digest']:
        raise ValueError('Current saved human review required')
    if not page['story_review']['current'] and page['scene_verdict']==UNKNOWN:
        raise ValueError('Current story-alignment review required before a work draft')
    stored,data,errors,pixels=state(c)
    if errors or not all(pixels[k] for k in ('master','angle',page['page_id'])):raise ValueError('Quality context became stale')
    payload={'status':'DRAFT','page_id':page['page_id'],'review_digest':page['review_digest'],
        'binding_sha256':page['binding_sha256'],'contract_revision':data['context']['contract_revision'],
        'contract_status':'EXPERIMENT_ONLY_NOT_PRODUCTION_APPROVAL','receipt_sha256':data['context']['receipt_sha256'][page['page_id']],
        'generation_authorized':False,'reservation_authorized':False,'release_authorized':False,'operator_review_required':True}
    if plan:
        models=body.get('models')
        if not isinstance(models,list) or any(not isinstance(m,str) or m not in MODELS for m in models) or len(set(models))!=len(models) or 'moondream2' not in models:raise ValueError('Invalid model plan')
        payload.update(models=models,execution='REUSE_CACHED_RECEIPTS; NO_MODEL_EXECUTION',regions=[r['box'] for r in page['cases'] if r['box']])
    else:
        if page['scene_verdict']!='ISSUE' and not page['comparison']['human_confirmed_issues'] and not any(x['status'] in ('EXPERIMENTAL_ISSUE',UNKNOWN) for x in (page['comparison']['automatic'] or {}).get('checks',[])):
            raise ValueError('No issue selected for repair review')
        payload.update(repair_payload(data,page['page_id'],page['binding_sha256'],page['review_digest']),
            human_confirmed_issues=page['comparison']['human_confirmed_issues'],human_scene_verdict=page['scene_verdict'])
    kind='PLAN' if plan else 'REPAIR'
    c.execute('INSERT INTO quality_work_drafts VALUES (?,?,?,?,?,?) ON CONFLICT(dataset_id,page_id,kind) DO UPDATE SET review_digest=excluded.review_digest,payload=excluded.payload,created=excluded.created',
              (DATASET,page['page_id'],kind,page['review_digest'],json.dumps(payload,ensure_ascii=False),created))
    return payload


def repair_payload(data,page,binding,review_digest):
    scene=next((p for p in data['contract']['pages'] if p['page_id']==page),None)
    return {'status':'DRAFT','page_id':page,'expectations':scene,
        'required_cast':[c for c in data['contract']['cast'] if scene and c['cast_id'] in scene['scene']['cast_ids']],
        'objects':data['contract']['objects'],'review_digest':review_digest,'binding_sha256':binding,
        'contract_revision':data['context']['contract_revision'],'contract_status':'EXPERIMENT_ONLY_NOT_PRODUCTION_APPROVAL',
        'receipt_sha256':data['context']['receipt_sha256'][page],
        'preserve':{'features':['face','hair','clothing','apparent_age','body_proportions','style'],
            'reference_sha256':{k:data['manifest']['images'][k]['sha256'] for k in ('master','angle')},
            'other_images_sha256':{k:v['sha256'] for k,v in data['manifest']['images'].items() if k!=page}},
        'original_image_sha256':data['manifest']['images'][page]['sha256'],'persisted_to_live_order':False,
        'generation_authorized':False,'reservation_authorized':False,'release_authorized':False,'operator_review_required':True}
