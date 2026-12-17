"""Opt-in Studio integration; reuse existing ownership, quota, draft and review gates."""
import json
import tempfile
from pathlib import Path
from . import local_studio_runtime as rt

MODE = 'LOCAL_FLUX'


def configured_identity(path, *, live, confirmed, description_only, image_limit):
    if not (path and live and confirmed and description_only and 0 < image_limit <= 40):
        return None
    try:
        return rt.identity(path), rt.TEXT_MODEL
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def draft_version(kb_version, models):
    if len(models) != 2 or not models[0].startswith('black-forest-labs/FLUX.2-klein-4B-FP8/ComfyUI@') or models[1] != rt.TEXT_MODEL:
        raise ValueError('Local Studio model configuration blocked')
    return kb_version + '|local-comfy-v1|' + rt.digest(json.dumps(list(models)).encode())


class StudioComfyProvider(rt.LocalComfyProvider):
    def __init__(self, path, reserve, expected_identity, transform):
        super().__init__(path, reserve, expected_identity)
        self.transform = transform

    def plan(self, profile):
        raise rt.LocalBlocked('Use the authenticated Studio local draft workflow')

    def edit(self, references, prompt):
        # W09 reviews the exact existing 511px wire transform, not raw inputs.
        if len(references) not in (1, 2):
            raise rt.LocalBlocked('Local reference capacity exceeded')
        with tempfile.TemporaryDirectory(prefix='msai-wire-') as d:
            paths = []
            for i, ref in enumerate(references):
                ref = Path(ref)
                if ref.is_symlink() or not ref.is_file() or ref.stat().st_size > rt.LIMIT:
                    raise rt.LocalBlocked('Invalid reference')
                p = Path(d)/f'{i}.png'
                p.write_bytes(rt.png(self.transform(ref)))
                paths.append(p)
            return super().edit(paths, prompt)


def provider(order, path, reserve, transform):
    if (order.get('mode') != MODE or order.get('synthetic_only') is not True
            or order.get('reference_kind') != 'description' or order.get('strict_character')
            or order.get('continuity_policy') != 'W08_LOCKS_V1'
            or order.get('illustration_policy') != 'W09_ILLUSTRATION_V1'):
        raise rt.LocalBlocked('Only enrolled fictional Studio orders may use local ComfyUI')
    expected = (rt.identity(path), rt.TEXT_MODEL)
    if tuple(order.get('models', [])) != expected:
        raise rt.LocalBlocked('Local model identity changed')
    return StudioComfyProvider(path, reserve, expected[0], transform)


def require_profile(profile, rows, api):
    if (not profile or profile.get('fictional') is not True or profile.get('profile_mode') != 'description'
            or profile.get('answers', {}).get('pages') != 13 or not profile['answers'].get('hair_color')
            or api.cast_policy.from_profile(profile) or rows):
        raise ValueError('Local 13-page pilot requires fictional description-only profile without additional cast')
    api.personalization.gate(profile, MODE, rows)


def current_key(api):
    if not api.config.comfy_requested() or not api.config.local_ready(MODE):
        raise rt.LocalBlocked('Local Studio not configured; no fallback')
    return draft_version(api.knowledge.KB['version'], api.config.model_identity(MODE))


def verify_draft(row, key):
    if row['state'] != 'READY' or row['kb_version'] != key:
        raise ValueError('Local draft unavailable or stale')
    receipt = json.loads(row['receipt'] or '{}')
    if (receipt.get('status') != 'RESPONSE_VALIDATED' or receipt.get('requested_model') != rt.TEXT_MODEL
            or receipt.get('actual_model') != rt.TEXT_MODEL or receipt.get('draft_version') != key
            or receipt.get('response_sha256') != rt.digest(json.dumps(json.loads(row['plans']), ensure_ascii=False, sort_keys=True).encode())):
        raise ValueError('Local draft receipt mismatch')
    return receipt


def generate_draft(draft_id, key, age, topic_id, interest, api, save_receipt):
    topic = api.knowledge.topic_for(age, topic_id)
    schema = api.live_drafts.schema_for(12)
    messages = [
        {'role': 'system', 'content': 'Write three different original child-safe picture book ideas. Each includes a Mongolian Cyrillic title (under 40 characters), summary (under 140), exactly twelve narrative pages (two or three very short sentences, under 130 characters each), and distinct English illustration prompts, emotion, location and props. Use the literal hero placeholder БААТАР. No real personal data, diagnoses, punishment, shame or unsafe content. Preserve character, outfit, recurring setting and object continuity. Output JSON only.' + ' ' + api.live_drafts.story_language.PROMPT},
        {'role': 'user', 'content': json.dumps({'age_band': '3-6' if age <= 6 else '7-10', 'interest': api.live_drafts.INTERESTS[interest], 'objective': topic['objective'], 'story_rule': topic['story_rule'], 'visual_rule': topic['visual_rule']}, ensure_ascii=False)}]
    receipt = {'requested_model': rt.TEXT_MODEL, 'actual_model': None, 'status': 'RESERVED_UNKNOWN', 'draft_version': key,
               'request_sha256': rt.digest(json.dumps({'messages': messages, 'schema': schema}, ensure_ascii=False, sort_keys=True).encode()), 'usage': None}
    save_receipt(receipt)
    try:
        if current_key(api) != key:
            raise rt.LocalBlocked('Local configuration changed before request')
        from .local_runtime_preflight import check_text
        receipt['installed_model_digest_before_call'] = check_text()
        save_receipt(receipt)
        api.engine.reserve({'id': draft_id, 'mode': MODE, 'cost_attempts': {'text': 0, 'image': 0}}, 'text')
        raw = rt.ollama_chat(messages, schema)
        plans = api.live_drafts.validate(raw, interior_pages=12)
        if check_text() != receipt['installed_model_digest_before_call']:
            raise rt.LocalBlocked('Installed text model changed during request')
        if current_key(api) != key:
            raise rt.LocalBlocked('Local configuration changed during request')
        receipt.update(status='RESPONSE_VALIDATED', actual_model=rt.TEXT_MODEL,
                       response_sha256=rt.digest(json.dumps(plans, ensure_ascii=False, sort_keys=True).encode()))
        return plans, receipt
    except Exception:
        receipt['status'] = 'STOPPED_OR_UNKNOWN'
        save_receipt(receipt)
        raise


def make_local_draft(u, ch, b, api):
    if u.get('role') != 'customer':
        raise PermissionError('Customer only')
    if b.get('confirm_api_calls') is not True or b.get('external_consent') not in (None, False):
        raise ValueError('Explicit local-only generation confirmation required')
    interest = b.get('interest', 'art')
    if interest not in api.live_drafts.INTERESTS:
        raise ValueError('Invalid interest')
    key = current_key(api)
    ch = api.child(u, ch['id'])
    topic = api.knowledge.topic_for(ch['age'], b.get('topic_id'))
    if not 3 <= ch['age'] <= 10:
        raise ValueError('Age outside pilot')
    with api.WRITE, api.db() as c:
        ch = api.child(u, ch['id'])
        profile = api.personalization.get(c, ch['id'])
        refs = api.personalization.photos(c, ch['id'], True) if profile else []
        require_profile(profile, refs, api)
        if current_key(api) != key:
            raise rt.LocalBlocked('Local configuration changed')
        old = c.execute('SELECT * FROM live_drafts WHERE child_id=? AND topic_id=? AND interest=? AND kb_version=?', (ch['id'], topic['topic_id'], interest, key)).fetchone()
        if old:
            verify_draft(old, key)
            return api.draft_view(ch, old, interior_pages=12) | {'mode': MODE}
        api.engine.capacity({'id': 'draft-'+ch['id'], 'mode': MODE}, 18, 1)
        draft_id = api.uid()
        c.execute('INSERT INTO live_drafts(id,child_id,topic_id,interest,kb_version,state,created) VALUES (?,?,?,?,?,?,?)', (draft_id, ch['id'], topic['topic_id'], interest, key, 'RUNNING', api.now()))
    try:
        def save_receipt(receipt):
            with api.db() as c:
                c.execute('UPDATE live_drafts SET receipt=? WHERE id=?', (json.dumps(receipt), draft_id))
        plans, receipt = generate_draft(draft_id, key, ch['age'], topic['topic_id'], interest, api, save_receipt)
        with api.WRITE, api.db() as c:
            api.child(u, ch["id"])
            profile = api.personalization.get(c, ch['id'])
            refs = api.personalization.photos(c, ch['id'], True) if profile else []
            require_profile(profile, refs, api)
            if current_key(api) != key:
                raise rt.LocalBlocked('Local configuration changed')
            if c.execute("UPDATE live_drafts SET state='READY',plans=?,receipt=? WHERE id=? AND state='RUNNING'", (json.dumps(plans, ensure_ascii=False), json.dumps(receipt), draft_id)).rowcount != 1:
                raise rt.LocalBlocked('Draft no longer running')
            row = c.execute('SELECT * FROM live_drafts WHERE id=?', (draft_id,)).fetchone()
            verify_draft(row, key)
            return api.draft_view(ch, row, interior_pages=12) | {'mode': MODE}
    except Exception:
        with api.WRITE, api.db() as c:
            c.execute("UPDATE live_drafts SET state='BLOCKED' WHERE id=? AND state='RUNNING'", (draft_id,))
        raise rt.LocalBlocked('Local draft blocked; no automatic retry or fallback') from None
