"""Additive admin storyboard/review/sheet workflow. No model or reservation path."""
from contextlib import closing
import io
import json
from pathlib import Path
import sqlite3
from PIL import Image
import config
import continuity_store as continuity
import illustration_quality as quality
import reference_sheets as sheets
import visual_continuity as vc
import providers

ROOT=Path(__file__).resolve().parent


def source(c,user,book):
    ctx=continuity.context(c,user,book)
    _,registry,approvals=continuity.loaded(c,book,ctx)
    return ctx,registry,approvals


def load(c,book,ctx,registry):
    binding=vc.digest([ctx['binding'],vc.digest(registry)])
    row=c.execute('SELECT * FROM illustration_storyboards WHERE book_key=?',(book,)).fetchone()
    if row:
        if row['binding']!=binding:raise ValueError('W09 storyboard STALE; reconcile changed story/locks explicitly')
        board=quality.validate(json.loads(row['data']),ctx['plan'],registry)
        return row,board,json.loads(row['approval']),binding
    board=quality.seed(ctx['plan'],registry)
    if book=='naran-w05':
        candidate=json.loads((ROOT/'samples/w09_naran_storyboard.json').read_bytes())
        if candidate['plan_sha256']==vc.digest(ctx['plan']) and candidate['registry_sha256']==vc.digest(registry):board=candidate
    return None,quality.validate(board,ctx['plan'],registry),{},binding


def reader(book):
    if book=='naran-w05':
        import product_quality as q
        return q.image_bytes
    import engine,studio,studio_pipeline
    def read(key):
        row=studio.get_order({'role':'admin'},book[6:]);order=engine.load(row['id'],row['engine_token'])
        return studio_pipeline.validated_asset(order,key).read_bytes()
    return read


def approved_sources(book,ctx,registry,approvals):
    result={};historical={}
    if book=='naran-w05':
        old=json.loads((ROOT/'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json').read_bytes())
        if old['master_and_angle_owner_approved'] is True:historical={k:old['assets'][k]['sha256'] for k in ('master','angle')}
    for entity in registry['entities']:
        refs=[]
        if vc.approval_status(entity,approvals,ctx['catalog'])=='APPROVED_DECLARATION':
            refs=[dict(r,approval_scope='OPERATOR_APPROVED_REFERENCE') for r in entity['references']]
        elif entity['primary']:
            refs=[{'asset_key':k,'sha256':sha,'approval_scope':'HISTORICAL_OWNER_APPROVED_MASTER_ANGLE'} for k,sha in historical.items()
                  if ctx['catalog'].get(k,{}).get('sha256')==sha and ctx['catalog'][k]['verified'] and not ctx['catalog'][k].get('provenance_hold')]
        result[entity['entity_id']]=refs
    return result


def reference_plans(book,ctx,registry,approvals,board,read_source):
    approved=approved_sources(book,ctx,registry,approvals);dimensions={};rendered={};result={}
    crops={(r['entity_id'],r['asset_key']):r for r in board['reference_crops']}
    cache=config.DATA/'w09-reference-sheets'
    for scene in [registry['cover'],*registry['pages']]:
        panels={};missing=[]
        for key in scene['present_ids']:
            refs=approved[key]
            if not refs:missing.append(key)
            for ref in refs:
                asset=ref['asset_key']
                if asset not in dimensions:
                    raw=read_source(asset)
                    if sheets.sha(raw)!=ref['sha256']:raise ValueError('Approved reference SHA changed')
                    with Image.open(io.BytesIO(raw)) as im:dimensions[asset]=list(im.size)
                w,h=dimensions[asset];crop=crops.get((key,asset),{'crop':[0,0,w,h],'focus_box':None})
                spec={'entity_ids':[key],'asset_key':asset,'source_sha256':ref['sha256'],'source_size':[w,h],
                      'crop':crop['crop'],'focus_box':crop['focus_box'],'approval_scope':ref['approval_scope']}
                signature=vc.digest([asset,ref['sha256'],crop])
                if signature in panels:panels[signature]['entity_ids'].append(key)
                else:panels[signature]=spec
        capability=providers.reference_capability(ctx['mode'])
        plan=sheets.plan(list(panels.values()),missing,max_slots=capability['max_references'])
        for spec in plan['sheets']:
            if spec['sheet_id'] not in rendered:rendered[spec['sheet_id']]=sheets.render(spec,read_source,cache)
        plan['sheets']=[rendered[s['sheet_id']] for s in plan['sheets']]
        result[scene['page_id']]=plan
    return result


def sheet_binding(ctx,registry,manifest):return vc.digest([ctx['binding'],vc.digest(registry),manifest])


def review_binding(ctx,board,page):
    return vc.digest([ctx['binding'],vc.digest(board),page,ctx['catalog'].get(page,{}).get('sha256')])


def claims(ctx):
    data=json.loads((ROOT/'samples/w09_naran_observations.json').read_bytes())
    result=[]
    for row in data['observations']:
        if row['source'] not in ('USER_OBSERVATION','AI_ADVISORY_ONLY'):raise ValueError('Claims cannot create operator judgments')
        result.append(dict(row,confirmation='NOT_OPERATOR_CONFIRMED',automatic_verdict='UNKNOWN',
                           binding_status='CURRENT' if ctx['catalog'].get(row['page_id'],{}).get('sha256')==row['image_sha256'] else 'STALE'))
    return result


def page_review(c,book,ctx,board,page):
    key=page['page_id'];binding=review_binding(ctx,board,key)
    row=c.execute('SELECT * FROM illustration_reviews WHERE book_key=? AND page_id=?',(book,key)).fetchone()
    payload=None;valid=False
    if row:
        try:
            payload=quality.validate_review(json.loads(row['payload']),page)
            valid=bool(ctx['catalog'].get(key,{}).get('verified')) and row['binding']==binding and row['digest']==vc.digest([binding,row['version'],payload])
        except (ValueError,TypeError,KeyError):pass
    defaults={'labels':{k:{f:'UNKNOWN' for f in ids} for k,ids in quality.checks(page).items()},'note':''}
    return {'version':row['version'] if row else 0,'binding_sha256':binding,
        'status':'REVIEWED' if valid else 'STALE' if row else 'PENDING','current':valid,
        'review_digest':row['digest'] if valid else None,'payload':payload if valid else defaults,
        'result':quality.review_outcome(payload) if valid else {'operator':{k:'UNKNOWN' for k in quality.CATEGORIES},'automatic':{k:'UNKNOWN' for k in quality.CATEGORIES},'quality':'UNKNOWN','identity':'UNKNOWN','release_authorized':False},
        'source_comparison':([r for r in claims(ctx) if r['page_id']==key] if book=='naran-w05' else []) if valid else None}


def view(c,user,book):
    import studio
    studio.require_admin(user)
    ctx,registry,approvals=source(c,user,book);row,board,approval,binding=load(c,book,ctx,registry)
    references=reference_plans(book,ctx,registry,approvals,board,reader(book));pages={};wire_reviews={}
    base=vc.compile_inputs(registry,ctx['plan'],approvals,ctx['catalog'],providers.reference_capability(ctx['mode']))
    for p in board['pages']:
        key=p['page_id'];plan=references[key];sheet_blocks=[]
        for manifest in plan['sheets']:
            sid=manifest['sheet_id'];bound=sheet_binding(ctx,registry,manifest)
            saved=c.execute('SELECT * FROM illustration_sheet_reviews WHERE book_key=? AND sheet_id=?',(book,sid)).fetchone()
            current=bool(saved and saved['binding']==bound)
            decision=saved['decision'] if current else 'UNKNOWN'
            wire_reviews[sid]={'version':saved['version'] if saved else 0,'binding_sha256':bound,
                'decision':decision,'status':'REVIEWED' if current else 'STALE' if saved else 'PENDING'}
            if decision!='READABLE':sheet_blocks.append(('BLOCKED_511_UNREADABLE:' if decision=='UNREADABLE' else 'EXACT_511_READBACK_PENDING:')+sid)
        packet=quality.input_for_page(p,approval,vc.digest(board))
        blockers=[b for b in base['inputs'][key]['blockers'] if b!='REFERENCE_CAPACITY_EXCEEDED']+packet['blockers']+plan['blockers']+sheet_blocks
        packet.update(page_id=key,reference_plan=plan,reference_plan_sha256=vc.digest(plan),
            continuity_input=base['inputs'][key],blockers=blockers,
            ready_for_authorized_trial=not blockers,ready=False,
            execution='BLOCKED_EXPLICIT_NEW_TRIAL_AUTHORIZATION_NOT_PROVIDED')
        packet['professional_input_sha256']=vc.digest(packet)
        pages[key]={'storyboard':p,'review':page_review(c,book,ctx,board,p),'input':packet,'image_available':bool(ctx['catalog'].get(key,{}).get('verified'))}
    if book=='naran-w05' and any(p['review']['current'] for p in pages.values()):
        import product_quality as q
        previous={p['page_id']:p for p in q.view(c,user)['pages']}
        for key,p in pages.items():
            if not p['review']['current']:continue
            old=previous[key]
            p['review']['previous_operator_review']={'source':'PERSISTED_W07_OPERATOR_REVIEW','review_digest':old.get('review_digest'),
                'character_status':old['character_review_status'],'character_labels':{r['feature']:r['human_label'] for r in old['cases'] if r['kind']=='CHARACTER'},
                'story_status':old['story_review']['status'],'story_overall':old['story_review']['overall'],'notes_included':False}
    return {'book_key':book,'version':row['version'] if row else 0,'binding_sha256':binding,'storyboard':board,'entity_labels':{e['entity_id']:e['label'] for e in registry['entities']},
        'storyboard_approval':'APPROVED_DECLARATION' if approval.get('storyboard_sha256')==vc.digest(board) else 'PENDING',
        'sheet_reviews':wire_reviews,'pages':pages,'new_human_labels_created':0,'generation_authorized':False,
        'reference_sheet_generation_quality':'UNKNOWN_NOT_TESTED_WITH_REAL_GENERATION','production':'NOT_READY'}


def update(c,user,book,body,created):
    import studio
    studio.require_admin(user);c.execute('BEGIN IMMEDIATE')
    value=view(c,user,book);ctx,registry,_=source(c,user,book);board=value['storyboard']
    if body.get('binding_sha256')!=value['binding_sha256']:raise ValueError('W09 source STALE; reload')
    action=body.get('action')
    if action in ('save_storyboard','approve_storyboard'):
        if type(body.get('version')) is not int or body['version']!=value['version']:raise ValueError('Storyboard edit STALE')
        approval={}
        if action=='save_storyboard':board=quality.validate(body.get('storyboard'),ctx['plan'],registry)
        else:
            if body.get('confirm_storyboard') is not True or any(quality.input_for_page(p,{'storyboard_sha256':vc.digest(board)},vc.digest(board))['blockers'] for p in board['pages']):raise ValueError('Complete storyboard and explicit operator declaration required')
            approval={'storyboard_sha256':vc.digest(board),'actor':user['id'],'created':created,'scope':'INTENT_NOT_PIXEL_APPROVAL'}
        c.execute('''INSERT INTO illustration_storyboards VALUES (?,?,?,?,?,?,?) ON CONFLICT(book_key) DO UPDATE SET
          version=excluded.version,binding=excluded.binding,data=excluded.data,approval=excluded.approval,actor=excluded.actor,updated=excluded.updated''',
          (book,value['version']+1,value['binding_sha256'],json.dumps(board,ensure_ascii=False),json.dumps(approval),user['id'],created))
    elif action=='save_review':
        page=value['pages'].get(body.get('page_id'))
        if not page or not page['image_available']:raise ValueError('Existing current verified artwork required')
        info=page['review']
        if type(body.get('version')) is not int or body['version']!=info['version'] or body.get('review_binding')!=info['binding_sha256']:raise ValueError('Illustration review STALE')
        payload=quality.validate_review(body.get('payload'),page['storyboard']);version=info['version']+1
        digest=vc.digest([info['binding_sha256'],version,payload])
        c.execute('''INSERT INTO illustration_reviews VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(book_key,page_id) DO UPDATE SET
          version=excluded.version,binding=excluded.binding,digest=excluded.digest,payload=excluded.payload,actor=excluded.actor,updated=excluded.updated''',
          (book,body['page_id'],version,info['binding_sha256'],digest,json.dumps(payload,ensure_ascii=False),user['id'],created))
    elif action=='review_sheet':
        sid=body.get('sheet_id');info=value['sheet_reviews'].get(sid)
        if not info or type(body.get('version')) is not int or body['version']!=info['version'] or body.get('sheet_binding')!=info['binding_sha256']:raise ValueError('Sheet review STALE')
        decision=body.get('decision')
        manifests=[s for p in value['pages'].values() for s in p['input']['reference_plan']['sheets'] if s['sheet_id']==sid]
        if decision not in ('UNKNOWN','READABLE','UNREADABLE'):raise ValueError('Sheet decision')
        if decision=='READABLE' and (body.get('confirm_exact_511') is not True or any(m['technical_blockers'] for m in manifests)):raise ValueError('Exact 511px review and technical guards required')
        c.execute('''INSERT INTO illustration_sheet_reviews VALUES (?,?,?,?,?,?,?) ON CONFLICT(book_key,sheet_id) DO UPDATE SET
          version=excluded.version,binding=excluded.binding,decision=excluded.decision,actor=excluded.actor,updated=excluded.updated''',
          (book,sid,info['version']+1,info['binding_sha256'],decision,user['id'],created))
    elif action=='repair':return repair(value,ctx,body)
    else:raise ValueError('W09 allows declarations, reviews and DRAFT only')
    return view(c,user,book)


def repair(value,ctx,body):
    page=value['pages'].get(body.get('page_id'))
    if not page or not page['review']['current'] or body.get('review_digest')!=page['review']['review_digest']:raise ValueError('Current W09 human review required for linked repair DRAFT')
    region=body.get('region')
    if not isinstance(region,list) or len(region)!=4 or any(type(v) not in (int,float) or not 0<=v<=1 for v in region) or region[0]>=region[2] or region[1]>=region[3]:raise ValueError('Normalized edit region')
    return {'status':'DRAFT','review_required':True,'page_id':body['page_id'],'base_image_sha256':ctx['catalog'][body['page_id']]['sha256'],
        'review_digest':page['review']['review_digest'],'professional_input_sha256':page['input']['professional_input_sha256'],
        'quality_failures':page['review']['result'],'edit_region':region,
        'preserve':['approved primary face, hair, outfit and apparent age','all pixels outside the reviewed mask','all other pages and original references'],
        'preserve_other_asset_sha256':{k:v['sha256'] for k,v in ctx['catalog'].items() if k!=body['page_id']},
        'protection_masks':'UNKNOWN_PENDING_OPERATOR_VERIFIED_FACE_HAIR_AND_BODY_MASKS',
        'execution':'BLOCKED_NO_MASK_ADAPTER_OR_NEW_GENERATION_PERMISSION','generation_authorized':False,'reservation_authorized':False,
        'four_controls':page['storyboard']}


def sheet_bytes(c,user,book,sid,wire=True):
    value=view(c,user,book)
    manifest=next((s for p in value['pages'].values() for s in p['input']['reference_plan']['sheets'] if s['sheet_id']==sid),None)
    if manifest is None:raise ValueError('Unknown current reference sheet')
    path=config.DATA/'w09-reference-sheets'/manifest['wire_file' if wire else 'file']
    if path.is_symlink():raise ValueError('Sheet symlink refused')
    raw=path.read_bytes()
    if sheets.sha(raw)!=manifest['provider_wire_sha256' if wire else 'sheet_sha256']:raise ValueError('Sheet SHA changed')
    return raw


def enrolled(order):
    if order.get('illustration_policy')==quality.POLICY:return True
    path=config.DATA/'studio.sqlite3'
    if not path.is_file():return False
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='illustration_storyboards'").fetchone()
        return bool(exists and c.execute('SELECT 1 FROM illustration_storyboards WHERE book_key=?',('order_'+order['id'],)).fetchone())


def pipeline(order,inputs):
    import studio
    with studio.db() as c:value=view(c,{'role':'admin'},'order_'+order['id'])
    for key,old in inputs.items():
        page=value['pages']['cover' if key=='cover_candidate' else key];packet=page['input']
        if page['review']['result']['quality']=='FAIL':raise ValueError('W09 operator-confirmed quality FAIL; review-required repair only')
        if not packet['ready_for_authorized_trial']:raise ValueError('W09 professional storyboard, reference or 511px readback UNKNOWN/PENDING')
        if order.get('strict_character'):raise ValueError('Packed sheets not validated with strict character reference protocol')
        authorization=order.get('professional_trial_authorization') or {}
        if (not isinstance(authorization.get('owner_approval_sha256'),str) or not vc.HASH.fullmatch(authorization['owner_approval_sha256'])
                or authorization.get('input_sha256_by_page',{}).get(key)!=packet['professional_input_sha256']):raise ValueError('W09 explicit new trial authorization NOT PROVIDED')
        if packet['reference_plan']['slot_count']>4:raise ValueError('Reference slot capacity')
        if key in order['assets'] and order['assets'][key].get('professional_input_sha256')!=packet['professional_input_sha256']:raise ValueError('Professional generation input STALE; no overwrite')
        mapping=[{'input_index':i,'sheet_id':s['sheet_id'],'panels':[{'entity_ids':p['entity_ids'],'wire_box':p['wire_box']} for p in s['panels']]} for i,s in enumerate(packet['reference_plan']['sheets'])]
        old['prompt']=old['prompt'].split('. REFERENCE_ORDER: ')[0]+'. REFERENCE_SHEETS: '+json.dumps(mapping)+'. '+packet['prompt_clause']
        packet['execution']='OWNER_TRIAL_APPROVED_STILL_REQUIRES_EXISTING_QUOTA_AND_CONSENT_GATES'
        old['professional']=packet
    return inputs


def transport_paths(packet):
    result=[]
    for manifest in packet['professional']['reference_plan']['sheets']:
        path=config.DATA/'w09-reference-sheets'/manifest['file']
        if path.is_symlink() or sheets.sha(path.read_bytes())!=manifest['sheet_sha256'] or sheets.sha(providers.reference_png(path))!=manifest['provider_wire_sha256']:raise ValueError('Sheet transport SHA mismatch')
        result.append(path)
    return result


def require_quality_for_release(order):
    """Additional manual gate; never replaces or passes the existing 143 gates."""
    if not enrolled(order):return
    import studio
    with studio.db() as c:value=view(c,{'role':'admin'},'order_'+order['id'])
    if value['storyboard_approval']!='APPROVED_DECLARATION':raise ValueError('W09 storyboard approval PENDING; no release')
    for page in value['pages'].values():
        review=page['review']
        if review['result']['quality']=='FAIL':raise ValueError('W09 operator-confirmed quality FAIL; no release')
        if page['input']['blockers']:raise ValueError('W09 reference/storyboard inputs PENDING; no release')
        if not review['current'] or any(v=='UNKNOWN' for fields in review['payload']['labels'].values() for v in fields.values()):raise ValueError('W09 actual quality reviews UNKNOWN/PENDING; no release')
        # Occluded parts are acknowledged, not mislabeled as missing limbs.
    if any(s['decision']!='READABLE' or s['status']!='REVIEWED' for s in value['sheet_reviews'].values()):raise ValueError('W09 exact 511px sheet review PENDING; no release')
