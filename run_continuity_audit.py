"""Read-only W08 real-artwork audit and offline input export. No model loading."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

import continuity_store as store
import product_quality as q
import providers
import visual_continuity as vc

ROOT=Path(__file__).resolve().parent


def sha(raw):return hashlib.sha256(raw).hexdigest()


def export(workspace, before_path, output):
    denied=[]
    def offline(event,args):
        if event in ('socket.connect','socket.sendto','socket.getaddrinfo'):
            denied.append(event);raise RuntimeError('W08 audit permits no networking')
    sys.addaudithook(offline)
    output.mkdir(exist_ok=False,parents=True)
    def write(name,data):(output/name).write_bytes((json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
    before=json.loads(before_path.read_bytes())
    with closing(sqlite3.connect((workspace/'studio.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row
        value=store.view(c,{'id':'OFFLINE_READ_ONLY','role':'admin'},q.DATASET)
        protection={}
        for table,old in before['tables'].items():
            if table in ('sessions',):continue  # authentication tokens are volatile, never published
            rows=c.execute('SELECT * FROM "'+table+'"').fetchall()
            packed=sorted(json.dumps(tuple(row),ensure_ascii=False,default=str) for row in rows)
            current=sha(json.dumps(packed,ensure_ascii=False).encode())
            if current!=old['sha256']:raise ValueError('Protected table changed: '+table+'; do not restore over operator work')
            protection[table]={'rows':len(rows),'sha256_before':old['sha256'],'sha256_after':current,'unchanged':True}
        char_count=0
        for row in c.execute('SELECT payload FROM quality_page_reviews'):
            char_count+=sum(v in ('CONSISTENT','INCONSISTENT') for v in json.loads(row['payload'])['labels'].values())
        w08_rows=c.execute('SELECT count(*) FROM continuity_registries').fetchone()[0]
    preserved=[]
    for name,expected in before['assets'].items():
        if sha((ROOT/name).read_bytes())!=expected:raise ValueError('Original asset changed: '+name)
        preserved.append({'file':Path(name).name,'sha256':expected})
    source=q.source();fixture=json.loads((ROOT/'samples/w08_naran_regression.json').read_bytes())
    regression=[]
    for case in fixture['cases']:
        raw=q.image_bytes(case['page_id'],source)
        if sha(raw)!=case['image_sha256']:raise ValueError('Regression image hash mismatch')
        rows=vc.compare_observations(value['registry'],case['page_id'],case['image_sha256'],[case])
        matched=next(r for r in rows if r['entity_id']==case['entity_id'] and r['feature']==case['feature'])
        if matched['status']!=case['expected_status']:raise ValueError('Deterministic comparison changed')
        regression.append(matched|{'image_sha256':case['image_sha256'],'expected_status':case['expected_status'],
                                   'fresh_pixel_recognition':'NOT_RUN','model_identity_verdict':'UNKNOWN'})
    write('continuity-registry-draft.json',{'registry':value['registry'],'lock_status':value['lock_status'],
        'story_lock_status':value['story_lock_status'],'source_scope':value['source_scope'],'human_approval_created_by_audit':False})
    write('offline-inputs.json',value['compiled'])
    write('provider-reference-receipt.json',providers.reference_capability('FREE_CF_BOOK')|{
        'verification':'Official documentation + existing adapter code + mocked multipart transport regression. No live probe.',
        'adapters_with_unverified_reference_support':['LOCAL_QWEN','LOCAL_FLUX'],
        'new_model_or_tokenizer_downloads':0,'new_model_calls':0})
    write('naran-regression-report.json',{'status':'PASS','scope':fixture['scope'],'cases':regression,
        'comparison_mismatches':sum(r['status']=='MISMATCH' for r in regression),
        'unknown':sum(r['status']=='UNKNOWN' for r in regression),'new_visual_accuracy_claim':False,
        'w05_model_detection_improvement':'NOT_MEASURED_NO_MODEL_CALLS','identity':'UNKNOWN',
        'page10_11_semantic_model_disagreement':'UNKNOWN_AS_W05_NOT_OVERRIDDEN_BY_ADVISORY'})
    write('preservation.json',{'protected_tables':protection,'asset_files':preserved,'existing_character_values':char_count,
        'actual_character_review_rows':protection['quality_page_reviews']['rows'],
        'actual_story_review_rows':protection['quality_story_reviews']['rows'],'w08_registry_rows':w08_rows,
        'audit_review_writes':0,'private_notes_raw_rows_database_credentials_exported':False,
        'source_live_order_and_ledger':'PREVIOUS_W07_RECONCILIATION_BLOCKED; no new reconciliation claim'})
    summary={'status':'OFFLINE_IMPLEMENTATION_PASS','real_images_sha_verified':len(source['manifest']['images']),
        'offline_page_inputs':len(value['compiled']['inputs']),'real_inputs_ready':sum(p['ready'] for p in value['compiled']['inputs'].values()),
        'real_reference_locks':value['lock_status'],'story_lock':value['story_lock_status'],
        'generation_authorized':False,'release_authorized':False,'new_ai_images':0,'new_model_calls':0,'paid_api_calls':0,
        'new_reservations':0,'network_attempts':denied,'historical_image_attempts':20,'historical_image_attempt_limit':20,
        'existing_character_values_preserved':char_count,'actual_character_review_rows_preserved':protection['quality_page_reviews']['rows'],
        'actual_story_review_rows_preserved':protection['quality_story_reviews']['rows'],'production':'NOT_READY'}
    write('audit-summary.json',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path);parser.add_argument('--workspace',type=Path,default=ROOT/'.venv/w06-review-workspace')
    parser.add_argument('--before',type=Path,default=ROOT/'.venv/w08-before.json');args=parser.parse_args()
    print(json.dumps(export(args.workspace,args.before,args.output)))
