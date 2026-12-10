"""Safe draft stage for the old puzzle CLI. Image generation stays in authenticated Studio."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from puzzle_library.story_contract import selected_idea
from puzzle_library.ollama_story import generate_story


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--intake', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    # Keep old launch commands parseable but never accept unreviewed image jobs.
    p.add_argument('--api-workflow', type=Path)
    p.add_argument('--server', default='127.0.0.1:8188')
    p.add_argument('--skip-comfy', action='store_true')
    a = p.parse_args()
    if not a.skip_comfy:
        print(json.dumps({'status': 'BLOCKED', 'reason': 'USE_APPROVED_STUDIO_IMAGE_WORKFLOW'}))
        return 2
    try:
        if a.output.exists() and any(a.output.iterdir()):
            raise ValueError('Output directory is not empty')
        if a.intake.stat().st_size > 100000:
            raise ValueError('Intake too large')
        idea = selected_idea(json.loads(a.intake.read_text(encoding='utf-8')))
        story = generate_story(idea)
    except (OSError, ValueError, TypeError, KeyError):
        print(json.dumps({'status': 'BLOCKED', 'reason': 'INVALID_OR_STALE_INTAKE'}))
        return 2
    except SystemExit as exc:
        print(exc.code)
        return 2
    a.output.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(story, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8')
    with (a.output / 'story.json').open('xb') as f:
        f.write(raw)
    checkpoint = {'status': 'DRAFT_READY', 'story_sha256': hashlib.sha256(raw).hexdigest(),
                  'story_approved': False, 'image_generation': 'BLOCKED_PENDING_APPROVAL',
                  'source': 'LOCAL_OLLAMA', 'production_ready': False}
    with (a.output / 'CHECKPOINT.json').open('x', encoding='utf-8') as f:
        json.dump(checkpoint, f, indent=2)
    print(json.dumps(checkpoint))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
