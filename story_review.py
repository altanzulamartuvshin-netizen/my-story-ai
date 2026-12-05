"""Verified Mongolian manuscript context and independent story-alignment reviews.

Display/context enrichment never changes W06 source snapshots or character rows.
"""
import json
from pathlib import Path
from autonomous_storybook_v21 import safe_read
from semantic_qa import canonical_sha,UNKNOWN

ROOT=Path(__file__).resolve().parent
MANUSCRIPT=ROOT/'samples/naran_verified_manuscript.json'
MANUSCRIPT_SHA='7c5e5b3ceffb3ab62bd3ed9da92ff2686a467dd94f9ccf9df1966714130221c8'
STATES={'folding':'Эвхэж буй цаасан шувуу','torn':'Булан нь урагдсан цаасан шувуу',
    'repaired':'Урагдсан буланг туузаар нааж зассан цаасан шувуу','blue_wings':'Цэнхэр далавчтай эвхсэн цаасан шувуу',
    'ready':'Ашиглахад бэлэн','alive':'Амьд шувуу'}


def manuscript():
    import hashlib
    raw=safe_read(MANUSCRIPT)
    if hashlib.sha256(raw).hexdigest()!=MANUSCRIPT_SHA:raise ValueError('Verified manuscript changed')
    result=json.loads(raw)
    baseline=json.loads(safe_read(ROOT/'EVIDENCE/w04_real_image_quality/checkpoint.json'))
    if result['source_pdf_sha256']!=baseline['manuscript_binding']['source_pdf_sha256'] or len(result['pages'])!=12:
        raise ValueError('Original PDF binding changed')
    return result


def page_context(data,key):
    book=manuscript();contract=data['contract'];pages=contract['pages']
    registry={r[k]:r for group,k in (('cast','cast_id'),('objects','object_id'),('places','place_id')) for r in contract[group]}
    main=contract['cast'][0]['cast_id']
    def title(cid):return 'Наран · гол дүр' if cid==main else registry[cid]['label']
    def item(page_key):
        if page_key=='cover':return {'page_id':'cover','label':'Хавтас','text':book['title'],'action':'Хавтасны дүрслэл'}
        row=next(p for p in book['pages'] if p['page_id']==page_key);scene=next(p for p in pages if p['page_id']==page_key)
        return {'page_id':page_key,'label':'Хуудас '+str(row['story_page']),'text':row['text'],'action':scene['scene']['action']}
    current=item(key);number=0 if key=='cover' else int(key[4:]);scene=next((p for p in pages if p['page_id']==key),None)
    cast=scene['scene']['cast_ids'] if scene else [main]
    objects=scene['scene']['object_ids'] if scene else []
    required_cast=[{'id':cid,'label':title(cid)} for cid in cast]
    required_objects=[{'id':oid,'label':registry[oid]['label'],'state':STATES.get(scene['scene']['state'][oid],'Төлөв тодорхойгүй')} for oid in objects]
    location=registry[scene['scene']['place_id']]['label'] if scene else 'Хавтасны орчин тусдаа батлагдаагүй'
    forbidden=[registry[k]['label'] for k in scene['forbidden_ids']] if scene else []
    checks=[{'id':'cast:'+row['id'],'label':row['label']+' зурагт байна'} for row in required_cast]
    checks += [{'id':'object:'+row['id'],'label':row['label']+' · '+row['state']} for row in required_objects]
    checks += [{'id':'environment','label':'Орчин · '+location},{'id':'action','label':'Үйлдэл · '+current['action']}]
    checks += [{'id':'forbidden:'+k,'label':registry[k]['label']+' зурагт байхгүй'} for k in scene['forbidden_ids']] if scene else []
    helpers=[{'id':row['cast_id'],'label':row['label'],'required':row['cast_id'] in cast,
        'approved_images':[],'status':'UNAPPROVED','message':'Лавлах дүр батлагдаагүй'} for row in contract['cast'] if row['cast_id']!=main]
    return {'current':current,'previous':item('cover' if number==1 else f'page{number-1:02d}') if number else None,
        'next':item(f'page{number+1:02d}') if number<12 else None,
        'required_cast':required_cast,'required_objects':required_objects,'environment':location,'action':current['action'],
        'forbidden':forbidden,'supporting_references':helpers,'checks':checks,'manuscript_sha256':MANUSCRIPT_SHA,
        'source_pdf_sha256':book['source_pdf_sha256'],'scope':'EXPERIMENTAL_REQUIREMENTS; NOT_PRODUCTION_APPROVAL'}


def binding(page,context):return canonical_sha([page['binding_sha256'],context])


def view(c,data,page):
    context=page_context(data,page['page_id']);bound=binding(page,context)
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='quality_story_reviews'").fetchone()
    row=c.execute('SELECT * FROM quality_story_reviews WHERE dataset_id=? AND page_id=?',('naran-w05',page['page_id'])).fetchone() if exists else None
    try:payload=json.loads(row['payload']) if row else None
    except ValueError:payload=None
    wanted={r['id'] for r in context['checks']};signals={r['id'] for r in page['cases'] if r['kind']=='SIGNAL'}
    valid=bool(row and page['current'] and row['binding']==bound and payload and set(payload)=={'checks','signals','overall','note'}
        and isinstance(payload['checks'],dict) and set(payload['checks'])==wanted
        and all(v in ('MATCH','MISMATCH',UNKNOWN) for v in payload['checks'].values())
        and isinstance(payload['signals'],dict) and set(payload['signals'])==signals
        and all(v in ('ISSUE','NONISSUE',UNKNOWN) for v in payload['signals'].values())
        and row['digest']==canonical_sha([bound,row['version'],payload]))
    return {'context':context,'binding_sha256':bound,'version':row['version'] if row else 0,
        'status':'REVIEWED' if valid else 'STALE' if row else 'PENDING','current':valid,
        'review_digest':row['digest'] if valid else None,'checks':payload['checks'] if valid else {key:UNKNOWN for key in wanted},
        'signals':payload['signals'] if valid else {},'overall':payload['overall'] if valid else UNKNOWN,
        'note':payload['note'] if valid else '','comparison':None}


def save(c,user,body,created):
    import product_quality as quality
    quality.admin(user);data=quality.view(c,user)
    page=next((p for p in data['pages'] if p['page_id']==body.get('page_id')),None)
    if not page or not page['current']:raise ValueError('Current image and contract required')
    info=page['story_review']
    if not info.get('context'):raise ValueError('Verified story context unavailable')
    if body.get('binding_sha256')!=info['binding_sha256'] or type(body.get('version')) is not int or body['version']!=info['version']:
        raise ValueError('Story review changed; reload')
    checks=body.get('checks');signals=body.get('signals');overall=body.get('overall',UNKNOWN);note=body.get('note','')
    if not isinstance(checks,dict) or set(checks)!=set(info['checks']) or any(v not in ('MATCH','MISMATCH',UNKNOWN) for v in checks.values()):raise ValueError('Complete story checks required')
    signal_ids={r['id'] for r in page['cases'] if r['kind']=='SIGNAL'}
    if not isinstance(signals,dict) or set(signals)!=signal_ids or any(v not in ('ISSUE','NONISSUE',UNKNOWN) for v in signals.values()):raise ValueError('Complete scene signals required')
    if overall not in ('ISSUE','NONISSUE',UNKNOWN) or not isinstance(note,str) or len(note)>400:raise ValueError('Invalid story observation')
    payload={'checks':checks,'signals':signals,'overall':overall,'note':note};version=info['version']+1
    digest=canonical_sha([info['binding_sha256'],version,payload])
    result=c.execute('''INSERT INTO quality_story_reviews VALUES (?,?,?,?,?,?,?,?)
      ON CONFLICT(dataset_id,page_id) DO UPDATE SET version=excluded.version,binding=excluded.binding,digest=excluded.digest,
      payload=excluded.payload,actor=excluded.actor,created=excluded.created WHERE quality_story_reviews.version=?''',
      ('naran-w05',page['page_id'],version,info['binding_sha256'],digest,json.dumps(payload,ensure_ascii=False),user['id'],created,body['version']))
    if result.rowcount!=1:raise ValueError('Concurrent story review changed; reload')
    return quality.view(c,user)
