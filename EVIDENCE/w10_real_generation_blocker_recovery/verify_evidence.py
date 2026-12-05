"""Verify W10 actual offline artifacts; does not call a model or write a review.

Run from the repository root with the existing test Python environment.
Original artwork remains local and is deliberately not duplicated in Git.
"""
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
denied = []


def offline(event, args):
    if event in ('socket.connect', 'socket.sendto', 'socket.getaddrinfo'):
        denied.append(event)
        raise RuntimeError('W10 offline verification forbids network')


sys.addaudithook(offline)
from PIL import Image
import providers


def read(name):
    return json.loads((HERE / name).read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


checks = []
refs = read('reference-candidates.json')
cp = json.loads((ROOT / 'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json').read_bytes())
for crop in refs['standalone_crops']:
    key = 'master' if '-master-' in crop['file'] else 'angle'
    raw = (ROOT / '.venv/w04-real-assets' / (key + '.png')).read_bytes()
    assert sha(raw) == cp['assets'][key]['sha256'] == crop['source_sha256']
    with Image.open(io.BytesIO(raw)) as source:
        buffer = io.BytesIO()
        source.convert('RGB').crop(crop['crop']).save(buffer, 'PNG')
    actual = (HERE / crop['file']).read_bytes()
    assert actual == buffer.getvalue() and sha(actual) == crop['sha256']
checks.append('Four crops reproduced byte-for-byte from actual historical source pixels and SHA')
for sheet in refs['sheets'].values():
    assert sha((HERE / sheet['file']).read_bytes()) == sheet['sheet_sha256']
    wire = (HERE / sheet['wire_file']).read_bytes()
    assert sha(wire) == sheet['provider_wire_sha256']
    assert providers.reference_png(HERE / sheet['file']) == wire
    with Image.open(io.BytesIO(wire)) as image:
        assert image.size == (511, 511)
    assert not sheet['technical_blockers']
    for panel in sheet['panels']:
        assert panel['source_sha256'] == cp['assets'][panel['asset_key']]['sha256']
        assert min(panel['wire_box'][2] - panel['wire_box'][0], panel['wire_box'][3] - panel['wire_box'][1]) >= 128
    assert sheet['readback_status'] == 'PENDING'
checks.append('Two exact provider-wire transforms, PNG hashes, bounds and source mappings verified; human readback remains PENDING')
packets = read('page-trial-inputs-draft.json')['pages']
assert {p['page_id'] for p in packets} == {'page07', 'page09', 'page10'}
for packet in packets:
    unsigned = {k: v for k, v in packet.items() if k != 'draft_digest_sha256'}
    assert sha(json.dumps(unsigned, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()) == packet['draft_digest_sha256']
    assert packet['original_image_sha256'] == cp['assets'][packet['page_id']]['sha256']
    assert sha(packet['prompt_draft_en'].encode()) == packet['prompt_sha256']
    assert packet['ready'] is packet['generation_authorized'] is packet['reservation_authorized'] is False
    assert packet['original_order_id'] is None and packet['reconciled_live_approval'] is None
    assert packet['quota']['historical_limit'] == packet['quota']['historical_used'] == 20
    assert packet['quota']['current_permitted_images'] == 0
    assert all(e['entity_id'] != 'object_live_bird' for e in packet['required_entities_and_states'])
    assert any(s['file'] is None and s['sha256'] is None for s in packet['reference_slots_proposal_A'])
    assert packet['estimated_provider_neurons_A'] == providers.flux_image_neurons(len(packet['reference_slots_proposal_A']))
checks.append('Three SHA-bound trial DRAFTs have missing refs, no live approval, zero quota and execution disabled')
assert packets[0]['reference_variant_B']['capacity_status'] == 'BLOCKED_REFERENCE_CAPACITY_EXCEEDED'
assert packets[0]['reference_variant_B']['required_slots'] == 5
checks.append('Page07 detail variant exceeds four slots and is BLOCKED, without dropping references')
plan = read('provider-quota-and-trial-plan.json')
assert plan['current_executable_images'] == 0 and plan['inference_this_work'] == 0
assert plan['proposal_after_all_blockers_cleared']['total_estimated_neurons'] == round(sum(p['estimated_provider_neurons_A'] for p in packets), 2) == 366.3
assert plan['proposal_after_all_blockers_cleared']['automatic_retries'] == 0
checks.append('Conditional provider estimate reconciles; it does not override original application cap')
preserved = read('preservation.json')
assert preserved['all_w09_protected_table_hashes_unchanged']
assert preserved['original_approved_files_unchanged']
assert preserved['existing_character_values'] == 16 and preserved['story_review_rows'] == 3
assert preserved['tables']['quality_cases']['rows'] == 58
checks.append('Read-only preservation receipt retains 16 character values, 3 story reviews and 58 cases')
backup = read('backup-candidate-classification.json')
assert len(backup['archive_database_members']) == 16 and backup['unique_database_payloads'] == 6
assert not backup['has_original_order_database'] and backup['live_order_shaped_json_records'] == 0
assert read('extra-read-only-inventory.json')['wsl']['codespace']['requires_codespace_scope']
checks.append('Research database candidates distinguished from original orders; Codespace access remains auth-blocked')
assert not denied
print(json.dumps({'status': 'PASS_OFFLINE_ARTIFACT_CHECKS_ONLY', 'checks': checks, 'network_attempts': denied, 'inference_calls': 0, 'real_generation_quality': 'UNKNOWN_NOT_RUN'}, ensure_ascii=False, indent=2))
