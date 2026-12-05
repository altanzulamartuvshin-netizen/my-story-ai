"""Read-only W09 export: declarations, derived sheets and preserved review hashes."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys

ROOT=Path(__file__).resolve().parent


def sha(raw):return hashlib.sha256(raw).hexdigest()


def export(workspace,before_path,output):
    denied=[]
    def offline(event,args):
        if event in ('socket.connect','socket.sendto','socket.getaddrinfo'):
            denied.append(event);raise RuntimeError('W09 audit forbids network/model calls')
    sys.addaudithook(offline)
    import config,illustration_store as store,illustration_quality as quality,visual_continuity as vc
    config.DATA=workspace.resolve()
    output.mkdir(exist_ok=False,parents=True)
    def write(name,value):(output/name).write_bytes((json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
    before=json.loads(before_path.read_bytes())
    with closing(sqlite3.connect((workspace/'studio.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row
        value=store.view(c,{'role':'admin'},'naran-w05');ctx,registry,_=store.source(c,{'role':'admin'},'naran-w05')
        protection={}
        for table,old in before['tables'].items():
            if table=='sessions':continue
            rows=c.execute('SELECT * FROM "'+table+'"').fetchall()
            packed=sorted(json.dumps(tuple(r),ensure_ascii=False,default=str) for r in rows)
            digest=sha(json.dumps(packed,ensure_ascii=False).encode())
            if digest!=old['sha256']:raise ValueError('Protected table changed: '+table+'; never restore over operator input')
            protection[table]={'rows':len(rows),'sha256_before':old['sha256'],'sha256_after':digest,'unchanged':True}
        new_counts={t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('illustration_storyboards','illustration_reviews','illustration_sheet_reviews')}
        count=0
        for row in c.execute('SELECT payload FROM quality_page_reviews'):
            count+=sum(v in ('CONSISTENT','INCONSISTENT') for v in json.loads(row['payload'])['labels'].values())
    originals=[]
    for name,digest in before['assets'].items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError('Original asset changed')
        originals.append({'file':Path(name).name,'sha256':digest})
    all_sheets={s['sheet_id']:s for p in value['pages'].values() for s in p['input']['reference_plan']['sheets']}
    for sheet in all_sheets.values():
        for key,expected in [('file','sheet_sha256'),('wire_file','provider_wire_sha256')]:
            source=workspace/'w09-reference-sheets'/sheet[key]
            if sha(source.read_bytes())!=sheet[expected]:raise ValueError('Sheet changed')
            shutil.copyfile(source,output/sheet[key])
    write('storyboard-draft.json',value['storyboard'])
    write('offline-inputs.json',{k:p['input'] for k,p in value['pages'].items()})
    write('reference-sheet-manifests.json',{'sheets':list(all_sheets.values()),'readback_reviews':value['sheet_reviews'],
        'rule':'Never drop a required panel; block tiny details or excess slots. Numerical thresholds are conservative, not independent calibration.',
        'derived_sheet_files':2*len(all_sheets),'new_ai_images':0,'sheet_generation_quality':'UNKNOWN_NOT_TESTED'})
    observations=store.claims(ctx)
    write('observation-source-index.json',{'observations':observations,
        'book_level_claim':{'source':'USER_OBSERVATION','source_ref':'OWNER_W09_REQUEST_20261205','scope':'BOOK_LEVEL_UNLOCALIZED',
            'claim':'Many illustrations described as isolated poses on empty backgrounds; exact affected pages need review.',
            'asset_sha256':{k:v['sha256'] for k,v in ctx['catalog'].items()},'confirmation':'NOT_OPERATOR_CONFIRMED','automatic_verdict':'UNKNOWN'},
        'persisted_operator_source':{'source':'PERSISTED_W07_OPERATOR_REVIEW','character_rows':protection['quality_page_reviews']['rows'],
            'story_rows':protection['quality_story_reviews']['rows'],'raw_labels_or_notes_exported':False},
        'sources_are_not_merged':True,'new_human_judgments':0})
    anatomy=next(r for r in observations if r['page_id']=='page10' and r['feature']=='extra_limbs')
    write('anatomy-regression-report.json',{'page10':anatomy,'actual_automatic_verdict':'UNKNOWN','actual_operator_confirmation':'PENDING',
        'confirmed_critical_issue_rule':'FAIL; independently tested only with discarded synthetic labels',
        'occlusion_rule':'Occluded/partially seen limbs are not counted as missing; UNKNOWN remains',
        'other_story_tests':['clockwork fox/quadruped','multiple characters','partial occlusion','different camera angles'],
        'fresh_pixel_inference':'NOT_RUN','real_anatomy_correction':'NOT_PERFORMED'})
    write('preservation.json',{'protected_tables':protection,'original_files':originals,'existing_character_values':count,
        'new_table_rows':new_counts,'actual_review_or_approval_writes':0,'raw_notes_database_credentials_exported':False,
        'original_live_order_ledger':'RECONCILIATION_BLOCKED_AS_W08; no new claim'})
    trial={'status':'NOT_AUTHORIZED','owner_new_image_inference_reservation_permission':'NOT_PROVIDED',
        'required_before_trial':['approved mother reference','approved craft material/shape/color/state references','approved room/window/furniture references',
            'W08 four locks current','W09 storyboard declaration approved','every exact 511px sheet reviewed and readable','no tiny source/panel/focus detail or slot overflow',
            'explicit provider reference-sheet trial capability/limitations acknowledgement','original live order, approvals, cover provenance and ledger reconciled',
            'available original-ledger quota without reset or new-order bypass','explicit zero-paid-cost budget and owner authorization tied to exact per-page input SHA'],
        'current_provider_receipt':'REUSED EVIDENCE/w08_visual_continuity_engine/provider-reference-receipt.json',
        'provider_sheet_generation_quality':'UNKNOWN; no live probe','reference_slots':4,
        'strict_character_packed_sheet_protocol':'BLOCKED_UNVALIDATED; original strict policy unchanged',
        'mask_repair_adapter':'NOT_IMPLEMENTED; repair remains DRAFT',
        'historical_usage':{'image_attempts':20,'limit':20,'remaining':0,'reset_allowed':False,'new_order_bypass_allowed':False},
        'additional_budget_usd':0,'new_trial_attempts_authorized':0,'independent_calibration_holdout':'NOT_RUN',
        'cover_provenance':'HOLD','production':'NOT_READY'}
    write('next-real-trial-conditions.json',trial)
    summary={'status':'OFFLINE_IMPLEMENTATION_PASS','real_illustration_quality':'NOT_VALIDATED_OR_CORRECTED',
        'storyboard_pages':len(value['pages']),'offline_inputs':len(value['pages']),'generation_ready':sum(p['input']['ready'] for p in value['pages'].values()),
        'derived_reference_sheets':len(all_sheets),'derived_png_files':2*len(all_sheets),'sheet_511_readback':'PENDING',
        'source_bound_observations':len(observations),'page10_anatomy':'USER_REPORTED_SUSPECTED; AUTOMATIC UNKNOWN; OPERATOR PENDING',
        'existing_character_values_preserved':count,'character_review_rows_preserved':protection['quality_page_reviews']['rows'],
        'story_review_rows_preserved':protection['quality_story_reviews']['rows'],'new_actual_human_labels':0,
        'new_model_calls':0,'new_ai_images':0,'external_provider_api_calls':0,'paid_api_calls':0,'new_reservations':0,'new_weights_downloaded':0,
        'network_attempts':denied,'historical_cap':'20/20 unchanged','production':'NOT_READY'}
    write('audit-summary.json',summary)
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    p.add_argument('--workspace',type=Path,default=ROOT/'.venv/w06-review-workspace');p.add_argument('--before',type=Path,default=ROOT/'.venv/w09-before.json')
    a=p.parse_args();print(json.dumps(export(a.workspace,a.before,a.output)))
