"""Admin-only, additive lock storage. Never rewrites orders or review judgments."""
import copy
import json
import re
import sqlite3
from contextlib import closing

import visual_continuity as vc
import providers


def seed(plan, contract=None):
    """Scaffold arbitrary stories; UNKNOWN attributes require explicit review."""
    entities = []
    if contract:
        groups = [('cast', 'cast_id', 'CHARACTER'), ('objects', 'object_id', 'OBJECT'), ('places', 'place_id', 'ENVIRONMENT')]
        for group, idfield, kind in groups:
            for row in contract[group]:
                states = {s: {} for s in row.get('states', [])}
                if row.get('kind') == 'handmade_folded_paper_bird':
                    states = {k: {'shape': 'folded paper bird', **({'color': 'white paper with blue wings'} if k == 'blue_wings' else {})} for k in states}
                entities.append({'entity_id': row[idfield], 'kind': kind, 'label': row['label'],
                    'prompt_label': 'fictional main child' if kind=='CHARACTER' and not any(e['kind']=='CHARACTER' for e in entities) else 'UNKNOWN',
                    'primary': kind == 'CHARACTER' and not any(e['kind'] == 'CHARACTER' for e in entities),
                    'attributes': {k: 'UNKNOWN' for k in sorted(vc.REQUIRED[kind])},
                    'states': states, 'initial_state': row.get('initial_state'),
                    'transitions': row.get('allowed_changes', []), 'references': []})
                if row.get('kind') == 'handmade_folded_paper_bird':
                    entities[-1]['attributes'].update(material='paper', shape='folded paper bird', color='white paper', fold_pattern='UNKNOWN')
                    if 'folding' in states:states['folding']['shape']='paper being folded'
        pages = []
        for p in contract['pages']:
            scene = p['scene']
            pages.append({'page_id': p['page_id'], 'present_ids': [*scene['cast_ids'], scene['place_id'], *scene['object_ids']],
                'forbidden_ids': p['forbidden_ids'], 'object_states': {k: scene['state'][k] for k in scene['object_ids']},
                'placements': {}, 'allowed_moves': [], 'action': scene['action'], 'source_page_id': p['page_id']})
            pages[-1]['prompt_action']='UNKNOWN'
    else:
        def add(key, kind, label, primary=False):
            if any(e['entity_id'] == key for e in entities):return
            entities.append({'entity_id': key, 'kind': kind, 'label': label[:80], 'primary': primary,
                'prompt_label':'fictional main character' if primary else 'UNKNOWN',
                'attributes': {k: 'UNKNOWN' for k in sorted(vc.REQUIRED[kind])},
                'states': {'initial': {}} if kind == 'OBJECT' else {}, 'initial_state': 'initial' if kind == 'OBJECT' else None,
                'transitions': [], 'references': []})
        add('cast_main', 'CHARACTER', 'Гол дүр', True)
        pages = []
        for index, p in enumerate(plan['pages'], 1):
            location = p.get('location') or 'Орчныг тодорхойлно уу'
            place = 'place_' + vc.digest(location)[:16]
            add(place, 'ENVIRONMENT', location)
            objects = []
            for label in p.get('props', []):
                key = 'object_' + vc.digest(label)[:16];add(key, 'OBJECT', label);objects.append(key)
            pages.append({'page_id': f'page{index:02d}', 'present_ids': ['cast_main', place, *dict.fromkeys(objects)],
                'forbidden_ids': [], 'object_states': {k: 'initial' for k in objects}, 'placements': {},
                'allowed_moves': [], 'action': p.get('scene') or 'Үйлдлийг тодорхойлно уу', 'source_page_id': f'page{index:02d}'})
            pages[-1]['prompt_action']=p.get('scene') if vc.provider_text(p.get('scene')) else 'UNKNOWN'
    cover = copy.deepcopy(pages[0]);cover.update(page_id='cover', source_page_id=None, action=plan['cover_scene'],prompt_action=plan['cover_scene'] if vc.provider_text(plan['cover_scene']) else 'UNKNOWN')
    return vc.validate({'version': 1, 'plan_sha256': vc.digest(plan), 'entities': entities, 'pages': pages, 'cover': cover}, plan)


def context(c, user, book_key):
    import studio, engine, product_quality as q
    studio.require_admin(user)
    if book_key == q.DATASET:
        loaded = q.state(c)
        if not loaded:raise ValueError('Existing review dataset required')
        stored, data, errors, pixels = loaded
        if errors or not all(pixels.values()):raise ValueError('Review source is stale')
        text = q.story_review.manuscript()
        plan = {'title': text['title'], 'cover_scene': 'Батлагдсан эхтэй нийцсэн хавтас; дүрслэх мөчийг тусад нь сонгоно.',
                'pages': [{'text': p['text'], 'scene': data['contract']['pages'][i]['scene']['action']} for i, p in enumerate(text['pages'])]}
        catalog = {key: {'sha256': row['sha256'], 'verified': pixels[key], 'provenance_hold': key == 'cover'}
                   for key, row in data['manifest']['images'].items()}
        return {'plan': plan, 'catalog': catalog, 'contract': data['contract'], 'mode': 'FREE_CF_BOOK',
                'binding': vc.digest([book_key, stored['binding'], vc.digest(plan)]),
                'source_scope': 'EXPERIMENT_ONLY_NOT_PRODUCTION_APPROVAL'}
    if not re.fullmatch(r'order_[a-f0-9]{32}', book_key):raise ValueError('Invalid continuity book ID')
    row = studio.get_order(user, book_key[6:]);order = engine.load(row['id'], row['engine_token'])
    return order_context(order)


def order_context(order):
    import studio_pipeline as pipe
    catalog = {}
    for key, meta in order['assets'].items():
        if not re.fullmatch(r'(?:master|angle|sheet|style[A-C]|cover|page[0-9]{2})', key):continue
        try:pipe.validated_asset(order, key);verified = True
        except (OSError, ValueError, KeyError):verified = False
        # Normalize legacy mixed-case style keys out of selectable reference IDs.
        if not vc.IDENTIFIER.fullmatch(key):continue
        catalog[key] = {'sha256': meta['sha256'], 'verified': verified, 'provenance_hold': False}
    return {'plan': order['plan'], 'catalog': catalog, 'contract': None, 'mode': order['mode'],
            'binding': vc.digest(['order', order['id'], order['revision'], order['plan']]),
            'source_scope': 'DECLARATION_ONLY_NOT_RELEASE'}


def loaded(c, book_key, ctx):
    row = c.execute('SELECT * FROM continuity_registries WHERE book_key=?', (book_key,)).fetchone()
    if not row:
        registry=seed(ctx['plan'], ctx['contract'])
        main=next(e for e in registry['entities'] if e['primary'])
        main['references']=[{'asset_key': k,'sha256': ctx['catalog'][k]['sha256']} for k in ('master','angle','sheet') if k in ctx['catalog']]
        return None, registry, {}
    registry, approvals = json.loads(row['registry']), json.loads(row['approvals'])
    if row['binding'] != ctx['binding']:raise ValueError('Continuity registry STALE; explicit reconciliation required')
    vc.validate(registry, ctx['plan'])
    return row, registry, approvals


def view(c, user, book_key):
    ctx = context(c, user, book_key);row, registry, approvals = loaded(c, book_key, ctx)
    statuses = {e['entity_id']: vc.approval_status(e, approvals, ctx['catalog']) for e in registry['entities']}
    return {'book_key': book_key, 'version': row['version'] if row else 0, 'binding_sha256': ctx['binding'],
            'story_lock_status':'APPROVED_DECLARATION' if approvals.get('_story',{}).get('story_sha256')==vc.story_digest(registry) else 'PENDING',
            'registry': registry, 'lock_status': statuses, 'catalog': ctx['catalog'],
            'source_scope': ctx['source_scope'], 'imported': row is not None,
            'compiled': vc.compile_inputs(registry, ctx['plan'], approvals, ctx['catalog'], providers.reference_capability(ctx['mode'])),
            'human_reviews_modified': False, 'generation_authorized': False, 'production': 'NOT_READY'}


def update(c, user, book_key, body, created):
    import studio
    studio.require_admin(user)
    c.execute('BEGIN IMMEDIATE')
    ctx = context(c, user, book_key);row, registry, approvals = loaded(c, book_key, ctx)
    version = row['version'] if row else 0
    if type(body.get('version')) is not int or body['version'] != version or body.get('binding_sha256') != ctx['binding']:
        raise ValueError('Continuity edit STALE; reload before saving')
    action = body.get('action')
    if action == 'repair':
        if book_key != 'naran-w05':raise ValueError('Use current book review before repair')
        import product_quality as q
        page=next((p for p in q.view(c,user)['pages'] if p['page_id']==body.get('page_id')),None)
        if not page or not page['current'] or not page.get('review_digest') or body.get('review_digest')!=page['review_digest']:
            raise ValueError('Current saved human review required; do not invent judgments')
        compiled=vc.compile_inputs(registry,ctx['plan'],approvals,ctx['catalog'],providers.reference_capability(ctx['mode']))
        return vc.repair_draft(registry,compiled,page['page_id'],ctx['catalog'],body.get('targets'),body.get('region'),body['review_digest'])
    if action == 'save':
        registry = vc.validate(body.get('registry'), ctx['plan'])
        # Edited entities lose their approvals without changing any legacy judgment.
        approvals = {k: a for k, a in approvals.items() if (k=='_story' and a.get('story_sha256')==vc.story_digest(registry)) or any(e['entity_id'] == k and vc.digest(e) == a.get('entity_sha256') for e in registry['entities'])}
    elif action == 'approve_story':
        if body.get('confirm_story_continuity') is not True:raise ValueError('Explicit Story Continuity Lock approval required')
        if vc.continuity_checks(registry) or registry['cover']['source_page_id'] is None or any(not vc.provider_text(p['prompt_action']) for p in [registry['cover'],*registry['pages']]):
            raise ValueError('Story transitions, cover moment or provider art direction still UNKNOWN/PENDING')
        approvals['_story']={'story_sha256':vc.story_digest(registry),'actor':user['id'],'created':created,'scope':'OPERATOR_DECLARATION_NOT_RELEASE'}
    elif action == 'approve':
        entity = next((e for e in registry['entities'] if e['entity_id'] == body.get('entity_id')), None)
        if entity is None or body.get('confirm_reference_and_traits') is not True:raise ValueError('Explicit illustrated reference/traits approval required')
        if not vc.provider_text(entity['prompt_label']) or not entity['references'] or any(v == 'UNKNOWN' for v in entity['attributes'].values()):raise ValueError('Лавлах болон шинжүүд батлагдаагүй · PENDING')
        if any(v == 'UNKNOWN' for state in entity['states'].values() for v in state.values()):raise ValueError('Unknown object state attributes')
        for ref in entity['references']:
            asset = ctx['catalog'].get(ref['asset_key'])
            if not asset or not asset['verified'] or asset['sha256'] != ref['sha256'] or asset['provenance_hold']:raise ValueError('Reference hash/provenance not approved')
        approvals[entity['entity_id']] = {'entity_sha256': vc.digest(entity), 'actor': user['id'], 'created': created, 'scope': 'OPERATOR_DECLARATION_NOT_RELEASE'}
    else:raise ValueError('Only save/approve actions allowed; no generation')
    c.execute('''INSERT INTO continuity_registries VALUES (?,?,?,?,?,?,?)
                 ON CONFLICT(book_key) DO UPDATE SET version=excluded.version,binding=excluded.binding,
                 registry=excluded.registry,approvals=excluded.approvals,actor=excluded.actor,updated=excluded.updated''',
              (book_key, version+1, ctx['binding'], json.dumps(registry, ensure_ascii=False), json.dumps(approvals), user['id'], created))
    return view(c, user, book_key)


def enrolled(order):
    import config
    if order.get('continuity_policy')==vc.POLICY:return True
    path=config.DATA/'studio.sqlite3'
    if not path.is_file():return False
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        table=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='continuity_registries'").fetchone()
        return bool(table and c.execute('SELECT 1 FROM continuity_registries WHERE book_key=?',('order_'+order['id'],)).fetchone())


def pipeline_inputs(order, keys):
    """Enforce new-book policy before provider/capacity/state/receipt mutation."""
    import studio,config
    import illustration_store
    professional=illustration_store.enrolled(order)
    book_key = 'order_' + order['id']
    if not enrolled(order):
        if professional:raise ValueError('W09 requires existing W08 continuity declarations before generation')
        return None
    if not (config.DATA/'studio.sqlite3').is_file():
        if order.get('continuity_policy') == vc.POLICY:raise ValueError('W08 registry unavailable')
        return None
    with studio.db() as c:
        table=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='continuity_registries'").fetchone()
        exists = c.execute('SELECT 1 FROM continuity_registries WHERE book_key=?', (book_key,)).fetchone() if table else None
        if not exists and order.get('continuity_policy') != vc.POLICY:return None  # existing orders stay untouched
        if not exists:raise ValueError('W08 Continuity Locks PENDING; approve registry before scene generation')
        ctx = order_context(order);_, registry, approvals = loaded(c, book_key, ctx)
    compiled = vc.compile_inputs(registry, ctx['plan'], approvals, ctx['catalog'], providers.reference_capability(order['mode']))
    inputs = {key: compiled['inputs']['cover' if key == 'cover_candidate' else key] for key in keys}
    if any([b for b in p['blockers'] if not (professional and b=='REFERENCE_CAPACITY_EXCEEDED')] for p in inputs.values()):raise ValueError('W08 Continuity Locks UNKNOWN/PENDING or provider/reference limit; generation blocked')
    required = ['master', 'angle'] + (['sheet'] if order.get('strict_character') else [])
    for page in inputs.values():
        if [r['asset_key'] for r in page['references'][:len(required)]] != required:raise ValueError('Existing Character Lock references and order must all be retained')
    for key,packet in inputs.items():
        if key in order['assets'] and order['assets'][key].get('continuity_registry_sha256')!=packet['registry_sha256']:
            raise ValueError('Existing artwork belongs to a different continuity input; STALE, no overwrite')
    return illustration_store.pipeline(order,inputs) if professional else inputs
