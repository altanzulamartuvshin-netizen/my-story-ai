"""W04 local-only experiment on hash-authorized existing Naran images.

Preparation downloads are separate. This runner never calls an image provider,
never writes an order/ledger, and never converts model output to release approval.
"""
import argparse
import io
import json
from pathlib import Path
import statistics
import time
from PIL import Image
from autonomous_storybook_v21 import safe_read, _save
from real_image_inputs import IMAGE_KEYS, digest, intake_archive, verify_directory, reference_from_pdf
from semantic_qa import (QUESTIONS, canonical_sha, observation, compare_page,
                         repair_drafts, evaluate, UNKNOWN)
import scene_contract

ROOT = Path(__file__).resolve().parent


def read_json(path):
    raw = safe_read(Path(path))
    if len(raw) > 256 * 1024:raise ValueError('Bounded JSON file required')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def save(path, value):
    json.dumps(value, allow_nan=False)
    _save(path, value)


def run(args):
    started = time.perf_counter()
    output = Path(args.output).resolve()
    if output.exists():raise ValueError('New experiment output directory required; prior evidence preserved')
    output.mkdir(parents=True, mode=0o700)
    report = {'stage': 'W04', 'status': 'RUNNING', 'production': 'NOT_READY',
              'paid_api_calls': 0, 'new_image_generations': 0, 'image_attempt_limit': 20,
              'live_order_or_ledger_modified': False, 'model_executed': False}
    observer = None
    try:
        checkpoint = read_json(args.checkpoint)
        template = read_json(args.contract)
        fixture, manuscript_binding = reference_from_pdf(args.archive, checkpoint, template)
        protocol = read_json(args.protocol)
        lock = read_json(args.model_lock)
        if protocol['input_archive_sha256'] != checkpoint['archive_sha256']:
            raise ValueError('Protocol/checkpoint input binding mismatch')
        if (protocol.get('source_pdf_sha256') != manuscript_binding['source_pdf_sha256']
                or protocol.get('model_temperature') != 0
                or protocol.get('max_answer_tokens') != 24
                or protocol.get('reference_contract_status') != 'DRAFT'
                or protocol.get('identity_status') != UNKNOWN):
            raise ValueError('Protocol runtime or manuscript policy mismatch')
        if (protocol['contract_sha256'] != canonical_sha(fixture['contract'])
                or protocol['plan_sha256'] != canonical_sha(fixture['plan'])
                or protocol['query_protocol_sha256'] != canonical_sha(QUESTIONS)):
            raise ValueError('Protocol/scene/observer binding mismatch')
        contract = scene_contract.validate(fixture['contract'], plan_sha256=canonical_sha(fixture['plan']),
                                          revision=fixture['contract']['revision'], page_count=12)
        if checkpoint.get('image_attempts') != 20 or checkpoint.get('image_attempt_limit') != 20:
            raise ValueError('Unexpected original 20/20 checkpoint')
        manifest = intake_archive(args.archive, checkpoint, args.images)
        before = verify_directory(args.images, checkpoint)
        save(output / 'verified-inputs.json', manifest)
        report.update(verified_real_images=len(before), input_manifest_sha256=canonical_sha(manifest),
                      source_archive_sha256=manifest['archive_sha256'], protocol_sha256=canonical_sha(protocol),
                      scene_contract_sha256=canonical_sha(contract), model_revision=lock['revision'],
                      scene_contract_scope=protocol['scope'], manuscript_binding=manuscript_binding,
                      source_sha256={name:digest(safe_read(ROOT/name)) for name in
                         ('real_image_inputs.py','semantic_qa.py','local_semantic_model.py','run_real_image_qa.py')})
        initialization = time.perf_counter()
        from local_semantic_model import MoondreamObserver
        observer = MoondreamObserver(args.model, lock, args.cache)
        report.update(model_initialization_seconds=time.perf_counter() - initialization,
                      model_load_seconds=observer.load_seconds, model_verification_seconds=observer.verification_seconds,
                      model_bundle=observer.bundle)
        rows = {}
        for key in IMAGE_KEYS:
            raw = safe_read(Path(args.images) / (key + '.png'))
            if digest(raw) != before[key]['sha256']:raise ValueError('Input changed before observation')
            with Image.open(io.BytesIO(raw)) as source:
                image = source.convert('RGB')
            try:result = observer.observe(image)
            finally:image.close()
            row = {'key': key, 'image_sha256': before[key]['sha256'], 'model_revision': lock['revision'],
                   'weights_sha256': lock['weights_sha256'], 'query_protocol_sha256': canonical_sha(QUESTIONS),
                   'blind_observation': True, 'identity_proven': False} | result
            # Store blind evidence before reading any historical human labels.
            save(output / (key + '-observation.json'), row)
            rows[key] = row
            print(json.dumps({'image': key, 'status': 'OBSERVED', 'seconds': round(row['processing_seconds'], 3)}), flush=True)
        values = {key: observation(row['calls']) for key, row in rows.items()}
        raw_values = {key: observation(row['calls'], consistency=False) for key, row in rows.items()}
        comparisons = [compare_page(page, contract, values[page['page_id']], protocol['semantic_ids']) for page in contract['pages']]
        raw_comparisons = [compare_page(page, contract, raw_values[page['page_id']], protocol['semantic_ids']) for page in contract['pages']]
        # Cover is separate from the 12-page contract and is only a declared control.
        material = values['cover']['bird_material']
        controls = {('cover', 'bird_material'): UNKNOWN if material == UNKNOWN else
                    'EXPERIMENTAL_MATCH' if material == 'PAPER_CRAFT' else 'EXPERIMENTAL_ISSUE'}
        human = read_json(args.human_cases)
        for case in human['cases']:
            source = checkpoint['visual_findings'][case['page_id']]
            if source != case['source_text'] or digest(source.encode()) != case['source_text_sha256']:
                raise ValueError('Historical human-label binding changed')
        metrics = evaluate(comparisons, controls, human['cases'])
        raw_metrics = evaluate(raw_comparisons, controls, human['cases'])
        drafts = repair_drafts(comparisons, contract, report['input_manifest_sha256'], report['protocol_sha256'])
        after = verify_directory(args.images, checkpoint)
        if before != after:raise ValueError('Original pixel files changed')
        if digest(safe_read(Path(args.archive))) != checkpoint['archive_sha256']:
            raise ValueError('Original archive changed')
        if observer.guard.attempts:raise RuntimeError('Unexpected network attempt')
        durations = [row['processing_seconds'] for row in rows.values()]
        report.update(status='COMPLETE_EXPERIMENT', model_executed=True, real_images_processed=len(rows),
                      input_pixels_unchanged=True, comparisons=comparisons, values=values, evaluation=metrics,
                      raw_model_evaluation=raw_metrics,
                      consistency_policy='Adult-dependent action YES with adult_woman NO or fewer than two detected people becomes UNKNOWN; no extra positive detections are credited.',
                      processing_seconds=sum(durations), median_seconds_per_image=statistics.median(durations),
                      resources=observer.resources(), repair_draft_count=len(drafts),
                      identity_status=UNKNOWN, independent_calibration='NOT_PERFORMED',
                      runtime_scope='LOCAL_CUDA_VLM; NO_PROVIDER_API; NO_LIVE_ORDER_ATTACHMENT')
        save(output / 'repair-drafts.json', {'status': 'DRAFT_ONLY', 'drafts': drafts,
             'generation_authorized': False, 'operator_review_required': True})
    except Exception as error:
        report.update(status='BLOCKED', reason_class=type(error).__name__, reason=str(error)[:500])
        if observer is not None:report['resources'] = observer.resources()
    report['total_wall_seconds'] = time.perf_counter() - started
    save(output / 'checkpoint.json', report)
    print(json.dumps({'status': report['status'], 'verified_real_images': report.get('verified_real_images', 0),
                      'model_executed': report['model_executed'], 'evaluation': report.get('evaluation', {}).get('counts'),
                      'reason': report.get('reason'), 'production': 'NOT_READY'}), flush=True)
    return 0 if report['status'] == 'COMPLETE_EXPERIMENT' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--images', type=Path, required=True)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--checkpoint', type=Path, default=ROOT / 'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json')
    parser.add_argument('--contract', type=Path, default=ROOT / 'samples/scene_contract_paper_bird_v1.json')
    parser.add_argument('--protocol', type=Path, default=ROOT / 'samples/w04_naran_protocol.json')
    parser.add_argument('--human-cases', type=Path, default=ROOT / 'samples/w04_naran_human_cases.json')
    parser.add_argument('--model-lock', type=Path, default=ROOT / 'samples/w04_moondream2_lock.json')
    raise SystemExit(run(parser.parse_args()))
