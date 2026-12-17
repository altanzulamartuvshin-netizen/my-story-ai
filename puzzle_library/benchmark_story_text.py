"""Local-only synthetic story model benchmark. No pulls, no customer data.

Requires an explicitly approved installed model tag + digest. Results are
structural/editorial tripwires only, not human language or safety approval.
"""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

import knowledge
import live_drafts
from . import local_studio_runtime as rt
from .local_runtime_preflight import check_text

PROMPT_VERSION = 'hero-mn-20261217-v1'


def cases():
    topics = sorted(t['topic_id'] for t in knowledge.topics(3))
    return [(topic, interest) for topic in topics for interest in sorted(live_drafts.INTERESTS)]


def messages_for(topic_id, interest):
    topic = knowledge.topic_for(3, topic_id)
    return [
        {'role': 'system', 'content': 'Three original fictional Mongolian Cyrillic picture book ideas. Each has title, summary, cover_scene and exactly twelve pages with text, scene, emotion, location, props. Keep text natural, short, and child-safe. Use literal БААТАР placeholder. No real personal data, links, diagnoses, shame or claims. Generic English art directions. JSON only. ' + live_drafts.story_language.PROMPT},
        {'role': 'user', 'content': json.dumps({'age_band': '3-6', 'topic': topic['story_rule'], 'interest': live_drafts.INTERESTS[interest], 'visual_rule': topic['visual_rule']}, ensure_ascii=False, sort_keys=True)}
    ]


def benchmark(model, approved_digest, count=1, *, confirm=False, review_sink=None):
    if confirm is not True or type(count) is not int or not 1 <= count <= len(cases()):
        raise rt.LocalBlocked('Explicit local-only benchmark confirmation and bounded case count required')
    if not isinstance(model, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,80}:[A-Za-z0-9_.-]{1,80}', model) or any(x in model.casefold() for x in ('cloud', 'remote')):
        raise rt.LocalBlocked('Explicit local-only model tag required')
    if not isinstance(approved_digest, str) or not re.fullmatch(r'(?:sha256:)?[a-f0-9]{64}', approved_digest):
        raise rt.LocalBlocked('Approved installed model digest required')
    approved = approved_digest.removeprefix('sha256:')
    schema = live_drafts.schema_for(12)
    rows = []
    for topic, interest in cases()[:count]:
        if check_text(model).removeprefix('sha256:') != approved:
            raise rt.LocalBlocked('Model digest differs from the approved local model')
        messages = messages_for(topic, interest)
        request_sha = hashlib.sha256(json.dumps([messages, schema], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        started = time.monotonic()
        row = {'topic_id': topic, 'interest': interest, 'request_sha256': request_sha, 'status': 'STOPPED_OR_UNKNOWN'}
        try:
            raw = rt.ollama_chat(messages, schema, model=model)
            if check_text(model).removeprefix('sha256:') != approved:
                raise rt.LocalBlocked('Installed model changed')
            plans = live_drafts.validate(raw, interior_pages=12)
            row.update(status='STRUCTURE_PASS_REVIEW_REQUIRED', response_sha256=live_drafts.digest(plans), ideas=len(plans), pages=sum(len(p['pages']) for p in plans))
            if review_sink is not None:
                review_sink({'scope': 'SYNTHETIC_REVIEW_ONLY', 'request_sha256': request_sha, 'plans': plans})
        except live_drafts.story_language.EditorialHold as exc:
            row.update(status='EDITORIAL_HOLD', codes=exc.codes)
        except ValueError:
            row.update(status='SCHEMA_HOLD')
        except rt.LocalBlocked:
            # Unknown delivery/inference outcome: never continue or automatically retry.
            row.update(status='STOPPED_OR_UNKNOWN')
        row['elapsed_ms'] = round((time.monotonic() - started) * 1000)
        rows.append(row)
        if row['status'] == 'STOPPED_OR_UNKNOWN':
            break
    return {'prompt_version': PROMPT_VERSION, 'model': model, 'installed_digest': approved, 'planned_cases': count, 'attempted': len(rows), 'structure_pass': sum(r['status'] == 'STRUCTURE_PASS_REVIEW_REQUIRED' for r in rows), 'human_review': 'REQUIRED', 'production_approved': False, 'rows': rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', required=True)
    p.add_argument('--approved-digest', required=True)
    p.add_argument('--cases', type=int, default=1)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--confirm-local-only', action='store_true')
    p.add_argument('--review-output', type=Path, help='Optional new private JSONL of validated fictional drafts for human scoring')
    a = p.parse_args()
    # Reserve a new receipt before any inference; refuse collisions.
    try:
        with a.output.open('x', encoding='utf8') as out:
            try:
                if a.review_output is not None:
                    with a.review_output.open('x', encoding='utf8') as review:
                        def sink(row):
                            review.write(json.dumps(row, ensure_ascii=False)+'\n'); review.flush()
                        report = benchmark(a.model, a.approved_digest, a.cases, confirm=a.confirm_local_only, review_sink=sink)
                else:
                    report = benchmark(a.model, a.approved_digest, a.cases, confirm=a.confirm_local_only)
            except rt.LocalBlocked:
                report = {'status': 'BLOCKED', 'production_approved': False, 'human_review': 'REQUIRED'}
            json.dump(report, out, ensure_ascii=False, indent=2)
            out.write('\n')
        print('Local benchmark receipt saved; human review remains required.')
        return 0 if report.get('structure_pass') == a.cases else 2
    except OSError:
        print('Receipt path unavailable; no retry.')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
