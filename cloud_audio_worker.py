"""Reuse the fenced private order worker and media assembler for an audio book.
PLAN_ONLY by default. No TTS, customer auth, payment, storage upload or public delivery.
"""
import argparse
import json
import os
import shutil
from pathlib import Path

from cloud_animation_worker import D1Query, QueueUncertain, execute_order
from studio_animation import checked, raw, snapshot
from studio_media import assemble, validate_inputs, MAX_BOOK


def render_audio(book, source, manifest, job):
    book_bytes = checked(book, MAX_BOOK, manifest['book_sha256'])
    result = assemble(book, source, manifest, job/'delivery')
    snapshot(job/'delivery'/'book.epub', book_bytes)
    return result


def execute_audio_order(*, query, order_id, worker_id, book, source, manifest, job, **options):
    return execute_order(query=query, order_id=order_id, worker_id=worker_id,
                         book=book, source=source, manifest=manifest, job=job,
                         render=render_audio, package_id='audio', **options)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('order_id'); p.add_argument('worker_id')
    for name in ('book', 'source', 'manifest', 'job'):
        p.add_argument(name, type=Path)
    p.add_argument('--execute', action='store_true')
    a = p.parse_args()
    manifest = json.loads(raw(a.manifest, 65536))
    if not isinstance(manifest, dict) or manifest.get('package_id') != 'audio':
        raise SystemExit('Audio manifest required')
    _, timeline, _, _, samples, _ = validate_inputs(a.book, a.source, manifest)
    if not a.execute:
        print(json.dumps({'state':'PLAN_ONLY','pages':len(timeline),'audio_samples':samples,'release_allowed':False}))
        return
    if (manifest['mode'] != 'OPERATOR_PREVIEW_ONLY'
            or os.environ.get('STORY_AUDIO_FREE_COMPUTE_CONFIRMED') != '1'
            or os.environ.get('STORY_D1_SANDBOX_CONFIRMED') != '1'
            or not shutil.which('ffmpeg')):
        raise SystemExit('Verified private sandbox, approved inputs and free compute required')
    query = D1Query(os.environ.get('STORY_CF_ACCOUNT'), os.environ.get('STORY_D1_DATABASE'), os.environ.get('STORY_D1_TOKEN'))
    try:
        print(json.dumps(execute_audio_order(query=query, order_id=a.order_id, worker_id=a.worker_id,
            book=a.book, source=a.source, manifest=manifest, job=a.job, lease_ms=360000)))
    except QueueUncertain as e:
        raise SystemExit(str(e)) from None


if __name__ == '__main__':
    main()
