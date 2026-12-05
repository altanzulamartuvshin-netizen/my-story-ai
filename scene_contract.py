"""Bounded, deterministic review data. Never passed to a generation provider.

Scene IDs describe a proposed scene, not recognized image contents. Storage is
separate from engine orders so legacy approvals and asset digests stay intact.
"""
import copy
import json
import re
import hashlib

VERSION = 1
LIVE_MULTI_CAST_ENABLED = False
MAX_BYTES = 49152
ID = re.compile(r'^(cast|place|object)_[a-z][a-z0-9_]{0,39}$')
STATE = re.compile(r'^[a-z][a-z0-9_]{0,39}$')
SHA = re.compile(r'^[a-f0-9]{64}$')


def seed(order, plan_sha256):
    """Scaffold from structured plan fields, requiring subsequent operator review."""
    if order.get('synthetic_only') is not True or len(order['plan']['pages']) != 12:
        fail('12 хуудаст зохиомол захиалга шаардлагатай.')
    places, objects, pages = {}, {}, []
    for index, page in enumerate(order['plan']['pages'], 1):
        location = page.get('location') or 'Газар тодорхойлоогүй'
        place_id = 'place_p' + hashlib.sha256(location.encode()).hexdigest()[:12]
        places[place_id] = {'place_id': place_id, 'label': location[:80]}
        ids = []
        for prop in page.get('props', []):
            object_id = 'object_o' + hashlib.sha256(prop.encode()).hexdigest()[:12]
            objects[object_id] = {'object_id': object_id, 'label': prop[:80], 'kind': 'prop',
                                  'states': ['unspecified'], 'initial_state': 'unspecified', 'allowed_changes': []}
            if object_id not in ids:ids.append(object_id)
        action = page.get('scene') or 'Үйлдлийг эхтэй тулган тодорхойлно уу.'
        pages.append({'page_id': f'page{index:02d}', 'current_page': index,
                      'required_ids': ['cast_main', place_id, *ids], 'forbidden_ids': [],
                      'scene': {'cast_ids': ['cast_main'], 'place_id': place_id, 'object_ids': ids,
                                'action': action if len(action) <= 240 else 'Үйлдлийг эхтэй тулган тодорхойлно уу.', 'state': {}},
                      'allowed_changes': []})
    if not objects:
        objects['object_unassigned'] = {'object_id': 'object_unassigned', 'label': 'Эд зүйл тодорхойлоогүй',
             'kind': 'prop', 'states': ['unspecified'], 'initial_state': 'unspecified', 'allowed_changes': []}
    for page in pages:page['scene']['state'] = {key: 'unspecified' for key in objects}
    contract = {'version': VERSION, 'status': 'DRAFT', 'plan_sha256': plan_sha256, 'revision': order['revision'],
                'cast': [{'cast_id': 'cast_main', 'label': order.get('profile', {}).get('nickname') or 'Зохиомол гол дүр', 'fictional': True}],
                'places': list(places.values()), 'objects': list(objects.values()), 'pages': pages}
    return validate(contract, plan_sha256=plan_sha256, revision=order['revision'], page_count=12)


def fail(message):
    raise ValueError('Үзэгдлийн гэрээ: ' + message)


def fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        fail('талбарын бүтэц буруу.')


def text(value, limit=160):
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= limit
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)):
        fail('тайлбарын хэмжээ эсвэл тэмдэгт буруу.')


def items(value, maximum, *, minimum=0):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        fail('жагсаалтын хэмжээ буруу.')
    return value


def unique_strings(value, maximum, *, minimum=0):
    values = items(value, maximum, minimum=minimum)
    if any(not isinstance(x, str) for x in values) or len(set(values)) != len(values):
        fail('давхардсан эсвэл буруу ID.')
    return values


def bounded(value):
    try:
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False)
        if len(raw.encode('utf-8')) > MAX_BYTES:
            fail('өгөгдөл хэт том.')
    except (TypeError, RecursionError, UnicodeError):
        fail('JSON өгөгдөл буруу.')


def binding(order, body, plan_sha256):
    if (type(body.get('revision')) is not int or body['revision'] != order['revision']
            or body.get('story_sha256') != plan_sha256):
        fail('эх эсвэл дүрийн хувилбар хуучирсан; дахин нээнэ үү.')


def validate(raw, *, plan_sha256, revision, page_count):
    """Validate declared expectations only; return a detached, unchanged copy."""
    bounded(raw)
    fields(raw, 'version status plan_sha256 revision cast places objects pages')
    if (type(raw['version']) is not int or raw['version'] != VERSION
            or raw['status'] not in ('DRAFT', 'APPROVED')
            or not isinstance(raw['plan_sha256'], str) or not SHA.fullmatch(raw['plan_sha256'])
            or raw['plan_sha256'] != plan_sha256
            or type(raw['revision']) is not int or raw['revision'] != revision
            or page_count != 12):
        fail('хувилбар, эхийн хэш эсвэл хуудасны тоо буруу.')
    registry = {}
    groups = {}
    for group, prefix, maximum in (('cast', 'cast', 5), ('places', 'place', 8), ('objects', 'object', 12)):
        groups[group] = set()
        for entry in items(raw[group], maximum, minimum=1):
            key = prefix + '_id'
            extra = 'fictional' if group == 'cast' else 'kind states initial_state allowed_changes' if group == 'objects' else ''
            fields(entry, key + ' label ' + extra)
            value = entry[key]
            if (not isinstance(value, str) or not ID.fullmatch(value)
                    or not value.startswith(prefix + '_') or value in registry):
                fail('давхардсан эсвэл буруу ID.')
            text(entry['label'], 80)
            if group == 'cast' and entry['fictional'] is not True:
                fail('зөвхөн зохиомол дүр ашиглана.')
            registry[value] = entry
            groups[group].add(value)
    previous = {}
    allowed = {}
    for key in groups['objects']:
        obj = registry[key]
        if obj['kind'] not in ('prop', 'handmade_folded_paper_bird', 'live_bird'):
            fail('эд зүйлийн төрөл буруу.')
        states = unique_strings(obj['states'], 8, minimum=1)
        if any(not STATE.fullmatch(s) for s in states) or obj['initial_state'] not in states:
            fail('анхны төлөв буруу.')
        transitions = set()
        for change in items(obj['allowed_changes'], 12):
            fields(change, 'from to')
            if (not isinstance(change['from'], str) or not isinstance(change['to'], str)
                    or change['from'] not in states or change['to'] not in states
                    or change['from'] == change['to']):
                fail('төлөвийн шилжилт буруу.')
            pair = (change['from'], change['to'])
            if pair in transitions:
                fail('төлөвийн шилжилт давхардсан.')
            transitions.add(pair)
        previous[key] = obj['initial_state']
        allowed[key] = transitions
    pages = items(raw['pages'], 12, minimum=12)
    for index, page in enumerate(pages, 1):
        fields(page, 'page_id current_page required_ids forbidden_ids scene allowed_changes')
        if (page['page_id'] != f'page{index:02d}' or type(page['current_page']) is not int
                or page['current_page'] != index):
            fail('хуудасны ID эсвэл дугаар буруу; хавтас тусдаа байна.')
        required = set(unique_strings(page['required_ids'], 25, minimum=1))
        forbidden = set(unique_strings(page['forbidden_ids'], 25))
        if not (required | forbidden) <= registry.keys() or required & forbidden:
            fail('үл мэдэгдэх эсвэл зөрчилтэй лавлагаа.')
        scene = page['scene']
        fields(scene, 'cast_ids place_id object_ids action state')
        cast = set(unique_strings(scene['cast_ids'], 5, minimum=1))
        objects = set(unique_strings(scene['object_ids'], 12))
        if (not cast <= groups['cast'] or not objects <= groups['objects']
                or not isinstance(scene['place_id'], str) or scene['place_id'] not in groups['places']):
            fail('үл мэдэгдэх дүр, газар эсвэл эд зүйл.')
        present = cast | objects | {scene['place_id']}
        if not required <= present or forbidden & present:
            fail('шаардлагатай дүр/эд зүйл дутуу эсвэл хориотой ID орсон.')
        if cast != required & groups['cast']:
            fail('нэмэлт дүр зөвшөөрөөгүй.')
        text(scene['action'], 240)
        if not isinstance(scene['state'], dict) or set(scene['state']) != groups['objects']:
            fail('бүх эд зүйлийн төлөв шаардлагатай.')
        actual_changes = set()
        for key, value in scene['state'].items():
            if not isinstance(value, str) or value not in registry[key]['states']:
                fail('эд зүйлийн төлөв буруу.')
            if value != previous[key]:
                if (previous[key], value) not in allowed[key]:
                    fail('зөвшөөрөөгүй төлөвийн өөрчлөлт.')
                actual_changes.add((key, previous[key], value))
        declared = set()
        for change in items(page['allowed_changes'], 12):
            fields(change, 'object_id from to')
            if any(not isinstance(change[k], str) for k in ('object_id', 'from', 'to')):
                fail('төлөвийн шилжилт буруу.')
            triple = (change['object_id'], change['from'], change['to'])
            if triple in declared:
                fail('төлөвийн шилжилт давхардсан.')
            declared.add(triple)
        if declared != actual_changes:
            fail('хуудсын төлөвийн өөрчлөлт өмнөх хуудастай нийцээгүй.')
        previous = scene['state']
    return copy.deepcopy(raw)


def get(c, order_id):
    row = c.execute('SELECT * FROM scene_contract_drafts WHERE order_id=?', (order_id,)).fetchone()
    return dict(row) if row else None


def view(c, order, plan_sha256, current_review_digest):
    row = get(c, order['id'])
    if not row:
        return None
    contract = json.loads(row['data'])
    current = contract['revision'] == order['revision'] and contract['plan_sha256'] == plan_sha256
    reviews = {}
    for draft in c.execute('SELECT * FROM scene_repair_drafts WHERE order_id=?', (order['id'],)):
        reviews[draft['page_id']] = json.loads(draft['data']) | {
            'repair_revision': draft['repair_revision'],
            'current': (current and draft['contract_revision'] == row['contract_revision']
                        and draft['review_digest'] == order.get('review_digest') == current_review_digest)}
    return {'contract': contract, 'contract_revision': row['contract_revision'],
            'binding_status': 'CURRENT' if current else 'STALE', 'reviews': reviews,
            'pixel_validation': 'UNKNOWN', 'live_generation_enabled': LIVE_MULTI_CAST_ENABLED}


def save_draft(c, order, body, plan_sha256, actor, now):
    binding(order, body, plan_sha256)
    contract = validate(body.get('contract'), plan_sha256=plan_sha256,
                        revision=order['revision'], page_count=len(order['plan']['pages']))
    if contract['status'] != 'DRAFT':
        fail('W02 зөвхөн ноорог хадгална; батлах боломжгүй.')
    old = get(c, order['id'])
    expected = old['contract_revision'] if old else 0
    if type(body.get('contract_revision')) is not int or body['contract_revision'] != expected:
        fail('гэрээний ноорог хуучирсан.')
    c.execute('''INSERT INTO scene_contract_drafts VALUES (?,?,?,?,?)
                 ON CONFLICT(order_id) DO UPDATE SET contract_revision=excluded.contract_revision,
                 data=excluded.data, actor=excluded.actor, updated=excluded.updated''',
              (order['id'], expected + 1, json.dumps(contract, ensure_ascii=False), actor, now))


def save_repair(c, order, body, plan_sha256, review_digest, actor, now):
    binding(order, body, plan_sha256)
    row = get(c, order['id'])
    if (not row or type(body.get('contract_revision')) is not int
            or body['contract_revision'] != row['contract_revision']
            or not order.get('review_digest') or body.get('review_digest') != order['review_digest']
            or review_digest != order['review_digest']):
        fail('гэрээ эсвэл зургийн үнэлгээ хуучирсан.')
    contract = validate(json.loads(row['data']), plan_sha256=plan_sha256,
                        revision=order['revision'], page_count=len(order['plan']['pages']))
    page = next((p for p in contract['pages'] if p['page_id'] == body.get('page_id')), None)
    if page is None:
        fail('хуудасны ID буруу.')
    old = c.execute('SELECT repair_revision FROM scene_repair_drafts WHERE order_id=? AND page_id=?',
                    (order['id'], page['page_id'])).fetchone()
    expected = old['repair_revision'] if old else 0
    if type(body.get('repair_revision')) is not int or body['repair_revision'] != expected:
        fail('засварын ноорог хуучирсан.')
    targets = unique_strings(body.get('target_ids'), 25, minimum=1)
    if not set(targets) <= set(page['required_ids'] + page['forbidden_ids']):
        fail('засварын зорилтот ID буруу.')
    reason = body.get('reason')
    text(reason, 400)
    status = body.get('observation')
    if status not in ('UNKNOWN', 'OPERATOR_OBSERVED_ISSUE'):
        fail('ажиглалтын төлөв буруу.')
    draft = {'status': 'DRAFT', 'observation': status, 'reason': reason,
             'target_ids': targets, 'page_id': page['page_id'], 'actor': actor,
             'preview': {'kind': 'REVIEW_DATA_ONLY', 'expected_scene': page,
                         'inference_authorized': False},
             'pixel_validation': 'UNKNOWN', 'updated': now}
    c.execute('''INSERT INTO scene_repair_drafts VALUES (?,?,?,?,?,?)
                 ON CONFLICT(order_id,page_id) DO UPDATE SET contract_revision=excluded.contract_revision,
                 repair_revision=excluded.repair_revision,
                 review_digest=excluded.review_digest, data=excluded.data''',
              (order['id'], page['page_id'], row['contract_revision'], expected + 1, review_digest,
               json.dumps(draft, ensure_ascii=False)))
