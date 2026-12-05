"""W07 read-only acceptance snapshot and explicitly opt-in post-review DRAFT binding."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import contextmanager,closing
import product_quality as quality
from semantic_qa import UNKNOWN,canonical_sha

ROOT=Path(__file__).resolve().parent
TARGETS=tuple(f'page{i:02d}' for i in range(5,13))


@contextmanager
def connect(workspace,*,write=False):
    path=(Path(workspace)/'studio.sqlite3').resolve()
    if not path.is_file():raise ValueError('Existing W06 database required')
    c=sqlite3.connect(path.as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True);c.row_factory=sqlite3.Row
    try:
        with c:yield c
    finally:c.close()


def snapshot(c):
    view=quality.view(c,{'role':'admin'});links=[]
    for key in TARGETS:
        page=next(p for p in view['pages'] if p['page_id']==key)
        draft=c.execute("SELECT review_digest FROM quality_work_drafts WHERE dataset_id=? AND page_id=? AND kind='REPAIR'",(quality.DATASET,key)).fetchone()
        linked=bool(page['review_status']=='REVIEWED' and draft and draft['review_digest']==page['review_digest'])
        links.append({'page_id':key,'review_status':page['review_status'],'draft_exists':bool(draft),
            'draft_linked_to_current_operator_review':linked,'status':'DRAFT_REVIEW_BOUND' if linked else 'PENDING_OPERATOR'})
    return {'status':'PENDING_OPERATOR' if view['pending'] else 'OPERATOR_REVIEW_RECORDED; APPROVAL_NOT_INFERRED','production':'NOT_READY','cases':view['case_count'],'groups':len(view['pages']),
        'pending_cases':view['pending'],'current':view['current'],
        'actual_operator_page_review_rows':c.execute('SELECT count(*) FROM quality_page_reviews').fetchone()[0],
        'actual_current_case_labels_saved':sum(r['status']=='REVIEWED' for p in view['pages'] for r in p['cases']),
        'saved_unknown_case_labels':sum(r['status']=='REVIEWED' and r['human_label']==UNKNOWN for p in view['pages'] for r in p['cases']),
        'identity':UNKNOWN,'draft_links':links,'human_approval_inferred':False,
        'new_model_calls':0,'new_image_generations':0,'new_reservations':0,'paid_api_calls':0,
        'image_attempts':20,'image_attempt_limit':20}


def continuity(data,page):
    contract=data['contract'];bird=next(o for o in contract['objects'] if o['kind']=='handmade_folded_paper_bird')
    mothers=[c for c in contract['cast'] if 'mother' in c['cast_id']]
    states=[{'page_id':p['page_id'],'state':p['scene']['state'][bird['object_id']]} for p in contract['pages']]
    return {'status':'DRAFT_REQUIREMENTS_NOT_APPROVAL','page_id':page,'child':{
        'reference_sha256':{k:data['manifest']['images'][k]['sha256'] for k in ('master','angle')},
        'preserve':['face','hair','clothing','apparent_age','body_proportions','art_style'],'per_page_identity':UNKNOWN},
        'mother':{'cast_ids':[m['cast_id'] for m in mothers],
            'required_pages':[p['page_id'] for p in contract['pages'] if any(m['cast_id'] in p['scene']['cast_ids'] for m in mothers)],
            'appearance_lock':UNKNOWN,'reference_sha256':UNKNOWN,'status':'BLOCKED_UNAPPROVED_MOTHER_REFERENCE',
            'requirement':'One operator-approved fictional mother appearance across every required page; do not invent or approve a face/hair/outfit automatically.'},
        'environment':{'declared_places':contract['places'],'approved_room_layout':UNKNOWN,
            'requirement':'Operator must establish a consistent room/window/work area layout; no new furniture or approved setting is inferred.'},
        'paper_bird':{'object_id':bird['object_id'],'required_kind':bird['kind'],'canonical_folded_shape':UNKNOWN,
            'base_color':UNKNOWN,'approved_object_reference':UNKNOWN,'state_sequence':states,
            'requirement':'Keep one folded-paper design across pages; preserve declared folding/torn/repaired/blue-wing stages. A flat sheet or live bird is not a substitute.'},
        'generation_authorized':False,'reservation_authorized':False,'release_authorized':False}


def export_drafts(c):
    data=quality.source();view=quality.view(c,{'role':'admin'});drafts=[]
    for key in TARGETS:
        row=c.execute("SELECT payload,review_digest FROM quality_work_drafts WHERE dataset_id=? AND page_id=? AND kind='REPAIR'",(quality.DATASET,key)).fetchone()
        if not row:raise ValueError('Existing eight DRAFT packages required')
        draft=copy.deepcopy(json.loads(row['payload']));page=next(p for p in view['pages'] if p['page_id']==key)
        draft['continuity']=continuity(data,key)
        draft['operator_review_linked']=bool(page['review_status']=='REVIEWED' and row['review_digest']==page['review_digest'])
        draft['operator_status']='REVIEW_BOUND' if draft['operator_review_linked'] else 'PENDING_OPERATOR'
        drafts.append(draft)
    return {'status':'DRAFT_ONLY','human_approval':False,'drafts':drafts,'generation_authorized':False,'reservation_authorized':False}


def update_reviewed_drafts(c,created):
    """Never creates labels. Update only pages with a current operator review."""
    view=quality.view(c,{'role':'admin'});data=quality.source();updated=[];pending=[]
    for key in TARGETS:
        page=next(p for p in view['pages'] if p['page_id']==key)
        if page['review_status']!='REVIEWED' or 'story_review' in page and not page['story_review']['current'] and page['scene_verdict']==UNKNOWN:
            pending.append(key);continue
        table='quality_story_reviews' if page.get('story_review',{}).get('current') else 'quality_page_reviews'
        row=c.execute('SELECT actor FROM '+table+' WHERE dataset_id=? AND page_id=?',(quality.DATASET,key)).fetchone()
        actor=c.execute("SELECT id FROM users WHERE id=? AND role='admin'",(row['actor'],)).fetchone() if row else None
        if not actor:pending.append(key);continue
        payload=quality.draft(c,{'id':actor['id'],'role':'admin'},{'page_id':key,'review_digest':page['review_digest']},created)
        payload['continuity']=continuity(data,key)
        c.execute("UPDATE quality_work_drafts SET payload=? WHERE dataset_id=? AND page_id=? AND kind='REPAIR' AND review_digest=?",
            (json.dumps(payload,ensure_ascii=False),quality.DATASET,key,page['review_digest']))
        updated.append(key)
    return {'updated':updated,'pending':pending,'new_human_labels_created':0,'generation_authorized':False,'reservation_authorized':False}


def reconcile_local(roots):
    expected=quality.source()['manifest']['images'];checked=[];matches=[];databases=[];seen=set()
    def inspect(order,*,ledger=None):
        assets=order.get('assets',{})
        if all(assets.get(k,{}).get('sha256')==expected[k]['sha256'] for k in ('master','angle')):
            matches.append({'order_id_sha256':canonical_sha(order.get('id')),
                'matched_image_metadata':sum(assets.get(k,{}).get('sha256')==v['sha256'] for k,v in expected.items()),
                'approval_present':bool(order.get('approval')),'review_digest_present':bool(order.get('review_digest')),
                'ledger_image_attempts':ledger})
    for root in map(Path,roots):
        scopes=[root/'data',root/'.story-cloud-pilot',root/'isolated_live_synthetic_data']
        if (root/'orders.sqlite3').is_file():scopes.insert(0,root)
        for folder in scopes:
            if str(folder.resolve()) in seen:continue
            seen.add(str(folder.resolve()))
            checked.append({'root':str(folder),'exists':folder.is_dir()})
            if not folder.is_dir():continue
            for db in folder.rglob('orders.sqlite3'):
                if db.is_symlink():continue
                with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
                    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    if not {'orders','usage'}<=tables:continue
                    rows=c.execute('SELECT id,data FROM orders LIMIT 1001').fetchall()
                    if len(rows)>1000:raise ValueError('Original-order audit requires bounded scope')
                    databases.append({'path':str(db),'order_rows':len(rows),'read_only':True})
                    for order_id,raw in rows:
                        if len(raw)>2*1024**2:continue
                        order=json.loads(raw)
                        ledger=c.execute("SELECT count(*) FROM usage WHERE order_id=? AND kind='image'",(order_id,)).fetchone()[0]
                        inspect(order,ledger=ledger)
            for path in folder.rglob('order.json'):
                if path.is_symlink() or path.stat().st_size>2*1024**2:continue
                try:order=json.loads(path.read_bytes())
                except (ValueError,OSError):continue
                inspect(order)
    return {'status':'BLOCKED' if not matches else 'MANUAL_RECONCILIATION_REQUIRED','checked_local_scopes':checked,
        'sqlite_databases_inspected':databases,
        'matching_original_orders':matches,'original_live_order_reconciled':False,'original_approval_reconciled':False,
        'original_usage_ledger_reconciled':False,'master_angle_pixels':'VERIFIED_EXISTING_SHA256; original live provenance unresolved',
        'cover_provenance':'HOLD_UNCHANGED; historical checkpoint reports master-only metadata; original order unavailable',
        'historical_image_usage':20,'historical_limit':20,'quota_reset_or_increase':False,
        'reason':('Original order/approval/review digest/usage ledger not found in checked local scopes; historical checkpoints are not a live ledger.' if not matches else 'Matching metadata found; full original approval and per-order usage ledger still require reconciliation.'),
        'mode':'READ_ONLY; no remote runtime started, no ledger write'}


def main(args):
    output=Path(args.output)
    if output.exists():raise ValueError('New checkpoint directory required; preserve previous evidence')
    output.mkdir(parents=True)
    with connect(args.workspace,write=args.update_reviewed_drafts) as c:
        updates=update_reviewed_drafts(c,__import__('time').time_ns()//10**9) if args.update_reviewed_drafts else {'status':'NOT_REQUESTED; read-only snapshot'}
        state=snapshot(c);drafts=export_drafts(c)
    for name,value in (('checkpoint.json',state),('continuity-drafts.json',drafts),('draft-updates.json',updates),
        ('live-order-reconciliation.json',reconcile_local([ROOT,Path('C:/Users/Muugi/Tools/MyStory-Research-20261205-095841'),args.workspace,*args.live_root]))):
        (output/name).write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(state))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,default=ROOT/'.venv/w06-review-workspace')
    p.add_argument('--output',type=Path,required=True);p.add_argument('--live-root',type=Path,action='append',default=[])
    p.add_argument('--update-reviewed-drafts',action='store_true');main(p.parse_args())
