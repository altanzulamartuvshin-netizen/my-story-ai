"""W11-specific read-only reconciliation; no Studio import, model or network.

Run with the exact recovery ZIP path. Private DB copies stay under ignored .venv.
Only explicitly allowlisted statuses, counts and digests enter the public reports.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
EXPECTED = '489264937c1e42f493e5e9be6e8619a3a2d6becf4dd30a5313180015fff7d23e'
sys.path.insert(0, str(ROOT))
DENIED = []


def offline(event, args):
    if event in ('socket.connect', 'socket.sendto', 'socket.getaddrinfo'):
        DENIED.append(event)
        raise RuntimeError('W11 reconciliation forbids network and inference')


sys.addaudithook(offline)
import character_qa
import providers


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())


def load(path):
    return json.loads(path.read_bytes())


def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def read_db(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True))


def reconcile(archive):
    raw = archive.read_bytes()
    assert sha(raw) == EXPECTED, 'Recovery ZIP SHA-256 mismatch; stop'
    private = ROOT / '.venv/w11-original-recovery' / EXPECTED
    private.mkdir(parents=True, exist_ok=True)
    assert not private.is_symlink()
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == {'manifest.json', 'orders.sqlite3', 'studio.sqlite3'}
        for name in z.namelist():
            target = private / name
            assert target.resolve().is_relative_to(private.resolve()) and not target.is_symlink()
            data = z.read(name)
            if target.exists():
                assert target.read_bytes() == data
            else:
                with target.open('xb') as f:
                    f.write(data)
    manifest = load(private / 'manifest.json')
    db_reports = []
    for item in manifest['files']:
        assert item['file'] in ('orders.sqlite3', 'studio.sqlite3')
        path = private / item['file']
        assert len(path.read_bytes()) == item['bytes'] and sha(path.read_bytes()) == item['sha256']
        with read_db(path) as c:
            integrity = c.execute('PRAGMA integrity_check').fetchall()
        assert integrity == [('ok',)]
        db_reports.append({'file':item['file'], 'bytes':item['bytes'], 'sha256':item['sha256'], 'integrity':'PASS', 'read_only_immutable':True})
    with read_db(private / 'orders.sqlite3') as c:
        rows = c.execute('SELECT id,state,data FROM orders').fetchall()
        assert len(rows) == manifest['orders'] == 1
        identity, state, data = rows[0]
        order = json.loads(data)
        assert order['id'] == identity and state == order['state'] == 'BOOK_REVIEW'
        usage = c.execute('SELECT id,order_id,kind,created FROM usage ORDER BY id').fetchall()
        cloud_stop = c.execute('SELECT count(*) FROM cloud_stop').fetchone()[0]
    with read_db(private / 'studio.sqlite3') as c:
        studio = c.execute('SELECT state,payment_state,review_state FROM orders WHERE id=?', (identity,)).fetchall()
        assert len(studio) == 1
        payment, review_state = studio[0][1:]
        assert payment == 'PILOT_AUTHORIZED'
        invoice_count = c.execute('SELECT count(*) FROM invoices').fetchone()[0]
        real_photo_count = c.execute('SELECT count(*) FROM child_photos').fetchone()[0]
    cp = load(ROOT / 'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json')
    metadata = {k:{'sha256':v['sha256'], 'matches_recovered_order':order['assets'][k]['sha256']==v['sha256']} for k,v in cp['assets'].items()}
    assert len(metadata) == 18 and all(x['matches_recovered_order'] for x in metadata.values())
    local_pixels = []
    for key in ('master','angle','cover', *(f'page{i:02d}' for i in range(1,13))):
        path = ROOT / '.venv/w04-real-assets' / (key + '.png')
        assert sha(path.read_bytes()) == order['assets'][key]['sha256']
        local_pixels.append(key)
    approval = order['approval']
    plan_sha = digest(order['plan'])
    assert len(order['plan']['pages']) == 12
    assert approval['revision'] == order['revision'] == 2
    assert all(approval[k+'_sha256'] == order['assets'][k]['sha256'] for k in ('master','angle'))
    assert approval['source_sha256'] == order['source_hashes']
    assert approval['plan_sha256'] == plan_sha == order['story_approval_sha256']
    assert approval['cover_sha256'] is None and approval['sample_sha256'] is None
    assert approval['preview_review'] == {'source_match':True,'same_character':True,'safe':True,'story_sample':False}
    preview_sha = order['assets']['preview']['sha256']
    assert order['preview_approval_sha256'] == order['preview_visual_review_sha256'] == preview_sha
    assert character_qa.review_digest(order) == order['review_digest']
    manuscript = load(ROOT / 'samples/naran_verified_manuscript.json')
    assert all(a['text'] == b['text'] for a,b in zip(order['plan']['pages'], manuscript['pages']))
    receipts = order['image_receipts']
    assert len(receipts) == len(usage) == order['cost_attempts']['image'] == manifest['image_attempts'] == 20
    assert len({r['receipt_id'] for r in receipts}) == 20
    assert all(r['status']=='ASSET_VALIDATED' and r['requested_model']==order['models'][0] and r.get('transport',{}).get('http_status')==200 for r in receipts)
    assert all(r[1] == identity and r[2] == 'image' for r in usage)
    assert order['cost_attempts']['text'] == 0
    linked = []
    for key, meta in order['assets'].items():
        if 'receipt_id' not in meta:
            continue
        match = [r for r in receipts if r['receipt_id']==meta['receipt_id'] and r['asset']==key and r['asset_sha256']==meta['sha256'] and r['reference_sha256']==meta['reference_sha256'] and r['revision']==meta['generation_revision'] and r['requested_model']==meta['models'][0]]
        assert len(match) == 1
        linked.append(key)
    assert len(linked) == 18
    cover = order['assets']['cover']
    cover_receipt = next(r for r in receipts if r['receipt_id']==cover['receipt_id'])
    master, angle = (order['assets'][k]['sha256'] for k in ('master','angle'))
    assert cover['reference_sha256'] == cover_receipt['reference_sha256'] == [master]
    source_wire = sha(providers.reference_png(ROOT / '.venv/w04-real-assets/master.png'))
    # The archive contains digests, not historical encoded wire PNG bytes.
    # A local re-encode is an observation, not proof of those historical bytes.
    wire_matches = cover_receipt['transport']['wire_reference_sha256'] == [source_wire]
    assert len(cover_receipt['transport']['wire_reference_sha256']) == 1
    before_cover = order['preview_cover_repair']['original_cover']
    assert before_cover['reference_sha256'] == [master,angle]
    assert any(r['asset']=='cover' and r['asset_sha256']==before_cover['sha256'] and r['reference_sha256']==[master,angle] for r in receipts)
    assert order['quality']['visual_status'] == 'NOT_REVIEWED'
    assert not order['quality']['reference_ok'] and not order['quality']['technical_pass']
    assert order['synthetic_only'] is True and real_photo_count == 0
    write('original-reconciliation.json', {
        'checked_at_utc':datetime.now(timezone.utc).isoformat(), 'status':'RECOVERED_RECONCILED_SNAPSHOT',
        'archive':archive.name, 'archive_sha256':EXPECTED, 'archive_bytes':len(raw), 'original_storage_path_supplied_by_owner':'/workspaces/my-story-ai/.story-cloud-pilot/',
        'scope':'Supplied immutable backup snapshot; no current remote Codespace read or complete asset directory restore claimed.',
        'databases':db_reports, 'original_orders':1, 'order_ref_sha256':sha(identity.encode()), 'revision':order['revision'], 'mode':order['mode'], 'state':state,
        'asset_metadata_against_historical_checkpoint':{'matched':18,'expected':18,'items':metadata}, 'recovered_asset_metadata_total':len(order['assets']),
        'current_image_assets_with_matching_receipts':len(linked), 'independent_local_artwork_pixel_hashes':{'matched':15,'keys':local_pixels},
        'archive_contains_artwork_bytes':False, 'other_asset_bytes_not_rechecked':'styleA/B/C, print, guide and PDF/HTML outputs are metadata/previous evidence only in W11.',
        'approval':{'master_angle':'PASS','revision_source_and_plan_binding':'PASS','record_sha256':digest(approval),'original_plan_sha256':plan_sha,'story':'PASS','separate_book_preview':'PASS','preview_visual_review_hash':'PASS','review_digest':'PASS','review_digest_sha256':order['review_digest'],'preview_sha256':preview_sha,'cover_and_sample_fields':None,'null_fields_interpretation':'Expected for character approval before separate 12-page book preview; not missing book-preview approval.'},
        'image_receipts':{'validated':20,'total':20,'unique_receipt_ids':20,'current_assets_linked':18,'superseded_angle_and_cover_retained':2,'http_200_recorded':20,'actual_provider_response_bytes_in_archive':False},
        'ledger':{'image_attempts':20,'image_limit_preserved':20,'all_rows_link_same_original_order':True,'text_attempts':0,'rows_sha256':digest(usage),'receipt_and_ledger_counts_match':True,'per_receipt_id_foreign_key_in_usage':False,'limitation':'Counts/order/timeline snapshot reconciliation; not independent provider billing proof.'},
        'payment':{'state':payment,'invoices':invoice_count,'meaning':'Pilot authorization, not a settled customer payment.'}, 'studio_record_state':studio[0][0], 'studio_review_state':review_state,
        'quality':{'visual_status':'NOT_REVIEWED','reference_ok':False,'technical_pass':False,'not_overridden':True}, 'manuscript_text_matches_verified_pdf':12,
        'cloud_stop_rows':cloud_stop,'fictional_only':True,'real_child_photos':0,'public_export':'Allowlisted statuses/counts/digests only; no raw DB, IDs, engine token, token hashes, passwords, sessions or private notes.',
        'current_studio_database_replaced':False,'new_orders':0,'ledger_or_approval_mutations':0,'network_attempts':DENIED,'inference_calls':0})
    write('cover-provenance.json', {
        'status':'HOLD_CONFIRMED_MASTER_ONLY_REPAIR', 'current_cover_sha256':cover['sha256'], 'current_cover_file':cover['file'],
        'recorded_source_reference_sha256':cover['reference_sha256'], 'recorded_wire_reference_sha256':cover_receipt['transport']['wire_reference_sha256'],
        'master_wire_recomputed_from_existing_approved_pixels':source_wire, 'historical_wire_digest_reproduced_by_current_encoder':wire_matches,
        'historical_wire_png_bytes_in_archive':False,'wire_reproduction_status':'MATCH' if wire_matches else 'UNKNOWN_REENCODE_DIGEST_DIFFERS_CAUSE_NOT_ESTABLISHED',
        'wire_interpretation':'Recorded wire digest is retained truthfully. The historical PNG is not available for pixel/encoder comparison; a differing current re-encode does not prove an extra/missing reference or data tampering.',
        'current_receipt_matches_current_cover_metadata':True,
        'former_cover_sha256':before_cover['sha256'], 'former_cover_reference_sha256':before_cover['reference_sha256'], 'former_cover_is_not_current_approved_preview_cover':True,
        'separate_preview_sha256':preview_sha,'preview_approval_matches_repaired_preview':True,'preview_visual_review_matches_repaired_preview':True,
        'character_approval_null_cover_sample':'EXPECTED_12_PAGE_SEPARATE_PREVIEW_FLOW', 'source_path':'studio_pipeline.py:repair_book_preview_cover -> produce([master]); studio.py:approve_book_preview; character_qa.py:inspect',
        'expected_quality_reference_set':[master,angle], 'expected_references_satisfied':False, 'historical_single_master_scene_policy_present':order.get('scene_reference_policy') is not None,
        'quality_reference_and_technical_pass':False,'final_visual_review':'NOT_REVIEWED','interpretation':'Origin is now explained and receipt-linked. A valid separate preview approval does not add an absent angle reference or satisfy the unchanged two-reference quality policy.',
        'angle_reference_fabricated':False,'cover_receipt_or_policy_modified':False,'owner_decision_needed':'Keep HOLD. A future explicit provenance-policy decision or separately authorized new candidate must preserve the truthful master-only receipt; neither is approved or implemented.'})
    for item in db_reports:
        assert sha((private/item['file']).read_bytes()) == item['sha256']
    return {'archive_sha256':'PASS','sqlite_integrity':'2/2 PASS','original_order':1,'metadata_hashes':'18/18 PASS','master_angle_story_preview_review_digest':'PASS','receipts_and_ledger':'20/20','cover':'HOLD_CONFIRMED_MASTER_ONLY_REPAIR','generation_allowed':0,'private_database_bytes_unchanged':True,'network_attempts':DENIED}


def verify_readiness():
    checks = []
    original = load(OUT / 'original-reconciliation.json')
    assert original['status'] == 'RECOVERED_RECONCILED_SNAPSHOT'
    assert original['approval']['master_angle'] == original['approval']['story'] == original['approval']['separate_book_preview'] == original['approval']['review_digest'] == 'PASS'
    checks.append('Original-data blocker superseded only within verified immutable archive scope')
    cover = load(OUT / 'cover-provenance.json')
    assert cover['status'] == 'HOLD_CONFIRMED_MASTER_ONLY_REPAIR'
    assert len(cover['recorded_source_reference_sha256']) == len(cover['recorded_wire_reference_sha256']) == 1
    assert cover['preview_approval_matches_repaired_preview'] and not cover['expected_references_satisfied']
    assert not cover['angle_reference_fabricated'] and not cover['historical_wire_png_bytes_in_archive']
    checks.append('Valid separate preview approval does not erase master-only cover provenance or invent wire bytes')
    packet = load(OUT / 'page10-trial-readiness.json')
    assert digest({k:v for k,v in packet.items() if k!='draft_sha256'}) == packet['draft_sha256']
    assert packet['original_plan_sha256'] == original['approval']['original_plan_sha256']
    assert packet['original_review_digest'] == original['approval']['review_digest_sha256']
    assert packet['original_order_ref_sha256'] == original['order_ref_sha256']
    assert not packet['experiment_plan_equals_original']
    assert not packet['ready'] and not packet['generation_authorized'] and not packet['reservation_authorized']
    assert packet['mother_in_page10'] is False
    assert {r['entity_id'] for r in packet['reference_slots']} == {'cast_child','place_workroom','object_paper_bird'}
    assert all(r['file'] is None and r['sha256'] is None for r in packet['reference_slots'][1:])
    checks.append('Page10 DRAFT binds original approval/plan/review/image; old experiment not promoted to production approval')
    sheet = load(OUT / 'sheet-A-readiness.json')
    for file,expected in [('sheet_file','sheet_sha256'),('wire_file','provider_wire_sha256')]:
        assert sha((OUT / sheet[file]).read_bytes()) == sheet[expected]
    assert sheet['recovered_master_angle_approval_matches_sources'] and sheet['operator_readback'] == 'PENDING'
    assert packet['reference_slots'][0]['sha256'] == sheet['provider_wire_sha256']
    checks.append('W10 A sheet unchanged and source approvals reconciled; missing refs/readback remain PENDING')
    choice = load(OUT / 'owner-trial-decision.json')
    future = choice['future_one_candidate_proposal']
    assert choice['current_authorized_images'] == 0 and choice['current_per_order_limit'] == 20
    assert future['maximum_image_requests'] == 1 and future['automatic_retries'] == 0
    assert future['expected_neurons'] == providers.flux_image_neurons(3) == 120.31
    assert future['conservative_quota_precheck_neurons'] == providers.flux_image_neurons(4) == 125.68
    assert future['quota_decision_required']['requested_total_original_order_attempt_ceiling'] == 21
    assert future['quota_decision_required']['status'] == 'NOT_APPROVED_NOT_IMPLEMENTED'
    assert choice['new_inference_images_reservations_or_quota_mutations'] == 0
    checks.append('One-call/zero-retry/$0 proposal is separate from unchanged 20/20 current authorization')
    preserved = load(OUT / 'preservation.json')
    assert preserved['all_w10_table_counts_and_hashes_unchanged'] and preserved['existing_character_values']==16 and preserved['story_review_rows']==3 and preserved['cases']==58
    with closing(sqlite3.connect((ROOT / '.venv/w06-review-workspace/studio.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as c:
        for name, expected in preserved['protected_tables'].items():
            rows = c.execute('SELECT * FROM "'+name+'"').fetchall()
            actual = sha(json.dumps(sorted(json.dumps(r,ensure_ascii=False,default=str) for r in rows),ensure_ascii=False).encode())
            assert len(rows)==expected['rows'] and actual==expected['sha256']
    checks.append('Current Studio protected tables and all saved operator values remain unchanged')
    private = ROOT / '.venv/w11-original-recovery' / EXPECTED
    forbidden = []
    for file,table,columns in [('orders.sqlite3','orders',['id','token_hash']),('studio.sqlite3','orders',['id','engine_token','idempotency']),('studio.sqlite3','users',['salt','password_hash']),('studio.sqlite3','sessions',['token_hash'])]:
        with read_db(private/file) as c:
            for row in c.execute('SELECT '+','.join(columns)+' FROM '+table):
                forbidden.extend(str(v) for v in row if v is not None and len(str(v))>=16)
    public_files = [p for p in OUT.iterdir() if p.is_file()]
    assert all(p.suffix in ('.json','.py','.md') or p.name=='.gitattributes' for p in public_files)
    assert not any(secret in p.read_text(encoding='utf-8') for secret in forbidden for p in public_files)
    ignored = subprocess.run(['git','check-ignore',str(private/'orders.sqlite3'),str(private/'studio.sqlite3')],cwd=ROOT,capture_output=True,text=True)
    assert ignored.returncode == 0
    checks.append('Public allowlist export contains no raw order IDs/access tokens/password hashes/sessions; DBs remain ignored')
    diff = subprocess.run(['git','diff','--name-only','0a6863ce4cde200a72fd13b087e404e0739fe226','--','.',':(exclude)EVIDENCE/w11_original_reconciliation'],cwd=ROOT,capture_output=True,text=True,check=True).stdout
    assert not diff.strip() and not DENIED
    checks.append('No application/quota/release source changes or network/inference in verifier')
    return checks


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('--verify-readiness', action='store_true')
    args = p.parse_args()
    result = reconcile(args.archive)
    if args.verify_readiness:
        result['draft_safety_checks'] = verify_readiness()
        result['status'] = 'PASS_SNAPSHOT_RECONCILIATION_AND_OFFLINE_DRAFT_SAFETY_ONLY'
        result['actual_generation_quality'] = 'UNKNOWN_NOT_RUN'
    write('reconciliation-verification.json', result)
    print(json.dumps(result, ensure_ascii=False))
