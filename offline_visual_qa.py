"""Offline pixel diagnostics and hash-bound human scene observations.

No model, face recognition, semantic detector or release approval. Whole-image
distance and blue-pixel fraction are uncalibrated diagnostics, never identity
or wing-marking judgments. Every automatic semantic result remains UNKNOWN.
"""
import hashlib
import json
from PIL import Image
import character_qa
import engine
import scene_contract as sc


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def binding(order, info, page_id):
    return sha({'version': 1, 'revision': order['revision'], 'plan_sha256': engine.story_digest(order),
                'contract_revision': info['contract_revision'], 'contract': info['contract'],
                'stored_review_digest': order.get('review_digest'), 'actual_review_digest': character_qa.review_digest(order),
                'page_id': page_id, 'image': order['assets'].get(page_id),
                'references': {key: order['assets'].get(key) for key in ('master', 'angle')},
                'approval': order.get('approval')})


def checklist(page, contract):
    labels = {item.get('cast_id', item.get('place_id', item.get('object_id'))): item['label']
              for group in ('cast', 'places', 'objects') for item in contract[group]}
    rows = [{'check_id': 'character', 'label': 'Баталсан гол дүртэй нүүр, үс, нас, хувцсыг тулгах'}]
    for kind, prefix in (('required_ids', 'Шаардлагатай'), ('forbidden_ids', 'Хориотой')):
        rows.extend({'check_id': kind + ':' + key, 'label': prefix + ': ' + labels[key]} for key in page[kind])
    rows.extend({'check_id': 'state:' + key, 'label': labels[key] + ' · хүлээсэн төлөв: ' + page['scene']['state'][key]}
                for key in page['scene']['object_ids'])
    rows.append({'check_id': 'action', 'label': 'Үйлдэл: ' + page['scene']['action']})
    return [row | {'automatic_status': 'UNKNOWN', 'operator_observation': 'UNKNOWN'} for row in rows]


def analyze(order, info, page_id, asset):
    if not info or info['binding_status'] != 'CURRENT':sc.fail('одоогийн үзэгдлийн гэрээ шаардлагатай.')
    contract = sc.validate(info['contract'], plan_sha256=engine.story_digest(order), revision=order['revision'], page_count=len(order['plan']['pages']))
    page = next((p for p in contract['pages'] if p['page_id'] == page_id), None)
    if page is None:sc.fail('хуудасны ID буруу.')
    report = {'version': 1, 'page_id': page_id, 'binding_sha256': binding(order, info, page_id),
              'automatic_status': 'UNKNOWN', 'operator_status': 'NOT_REVIEWED', 'checks': checklist(page, contract),
              'reference_status': 'UNKNOWN', 'technical': {'status': 'UNKNOWN'},
              'method': 'LOCAL_PIXELS_AND_OPERATOR_OBSERVATIONS; NO_SEMANTIC_MODEL', 'release': 'NOT_READY'}
    if any(key not in order['assets'] for key in ('master', 'angle', page_id)):
        report['technical']['reason'] = 'MISSING_REFERENCE_OR_PAGE_IMAGE'
        return report
    paths = {key: asset(order, key) for key in ('master', 'angle', page_id)}
    # Explicitly verify bytes even when a caller supplies a different resolver.
    for key, path in paths.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != order['assets'][key]['sha256']:
            sc.fail('зургийн хэш зөрсөн.')
    approval = order.get('approval') or {}
    if (approval.get('revision') == order['revision']
            and all(approval.get(key + '_sha256') == order['assets'][key]['sha256'] for key in ('master', 'angle'))):
        report['reference_status'] = 'VERIFIED_SHA256_ONLY'
    blank, page_hash = character_qa.image_signals(paths[page_id])
    with Image.open(paths[page_id]) as image:
        width, height = image.size
        sample = image.convert('RGB').resize((64, 64))
        pixels = list(sample.get_flattened_data() if hasattr(sample, 'get_flattened_data') else sample.getdata())
    distances = {key: (page_hash ^ character_qa.image_signals(paths[key])[1]).bit_count() for key in ('master', 'angle')}
    reused = any(order['assets'][page_id]['sha256'] == order['assets'][key]['sha256'] for key in ('master', 'angle'))
    report['technical'] = {'status': 'ISSUE' if blank or reused or min(width, height) < 768 else 'CHECKED',
        'width': width, 'height': height, 'blank_image': blank, 'sha256': order['assets'][page_id]['sha256'],
        'exact_reference_reuse': reused,
        'whole_image_dhash_distance': distances,
        'blue_pixel_fraction': round(sum(b > r * 1.15 and b > g * 1.05 and b > 80 for r, g, b in pixels) / len(pixels), 4),
        'semantic_interpretation': 'UNKNOWN; uncalibrated whole-image metrics do not identify people, objects or wings'}
    return report


def view(c, order, info):
    results = {}
    for row in c.execute('SELECT * FROM offline_visual_qa WHERE order_id=?', (order['id'],)):
        report = json.loads(row['data'])
        current = bool(info and info['binding_status'] == 'CURRENT'
                       and report['binding_sha256'] == binding(order, info, row['page_id']))
        results[row['page_id']] = report | {'qa_revision': row['qa_revision'], 'current': current}
    return results


def save(c, order, body, asset, actor, now, *, review=False):
    sc.binding(order, body, engine.story_digest(order))
    info = sc.view(c, order, engine.story_digest(order), character_qa.review_digest(order))
    if (not info or type(body.get('contract_revision')) is not int
            or body['contract_revision'] != info['contract_revision']
            or not order.get('review_digest') or body.get('review_digest') != order['review_digest']
            or body['review_digest'] != character_qa.review_digest(order)):
        sc.fail('гэрээ эсвэл зургийн үнэлгээ хуучирсан.')
    page_id = body.get('page_id')
    # Validate the page before using it in a report lookup.
    report = analyze(order, info, page_id, asset)
    old = c.execute('SELECT * FROM offline_visual_qa WHERE order_id=? AND page_id=?', (order['id'], page_id)).fetchone()
    expected = old['qa_revision'] if old else 0
    if type(body.get('qa_revision')) is not int or body['qa_revision'] != expected:
        sc.fail('харааны QA хувилбар хуучирсан.')
    if review:
        if not old or body.get('binding_sha256') != report['binding_sha256']:
            sc.fail('одоогийн офлайн харьцуулалтыг дахин нээнэ үү.')
        checks = body.get('checks')
        keys = {row['check_id'] for row in report['checks']}
        if (not isinstance(checks, dict) or set(checks) != keys
                or any(value not in ('MATCH', 'MISMATCH', 'UNKNOWN') for value in checks.values())):
            sc.fail('харааны шалгуурын бүтэц буруу.')
        if report['technical']['status'] == 'UNKNOWN' and any(value != 'UNKNOWN' for value in checks.values()):
            sc.fail('зураггүй үед ажиглалт батлах боломжгүй.')
        if report['reference_status'] != 'VERIFIED_SHA256_ONLY' and checks['character'] != 'UNKNOWN':
            sc.fail('баталсан дүрийн лавлагаа баталгаажаагүй.')
        note = body.get('note', '')
        if note:sc.text(note, 400)
        elif not isinstance(note, str) or 'MISMATCH' in checks.values():sc.fail('зөрүүний тайлбар шаардлагатай.')
        for row in report['checks']:row['operator_observation'] = checks[row['check_id']]
        report['operator_status'] = ('OPERATOR_OBSERVED_ISSUE' if 'MISMATCH' in checks.values()
                                     else 'UNKNOWN' if 'UNKNOWN' in checks.values() else 'OPERATOR_REVIEWED')
        report['admin_note'] = note
    report.update(actor=actor, updated=now)
    c.execute('''INSERT INTO offline_visual_qa VALUES (?,?,?,?) ON CONFLICT(order_id,page_id)
                 DO UPDATE SET qa_revision=excluded.qa_revision,data=excluded.data''',
              (order['id'], page_id, expected + 1, json.dumps(report, ensure_ascii=False)))
