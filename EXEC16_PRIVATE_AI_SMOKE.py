"""One-shot synthetic provider test in the existing private Codespace.
No HTTP server, real-child data, payments, public deployment or auto retries.
"""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import warnings

ROOT = Path(__file__).resolve().parent
REPO = 'altanzulamartuvshin-netizen/my-story-ai'
DATA = ROOT / 'isolated_live_synthetic_data' / 'exec16-smoke'


def verify_environment():
    if os.getenv('CODESPACES') != 'true' or os.getenv('GITHUB_REPOSITORY') != REPO:
        raise ValueError('Use the existing MY STORY AI Codespace only.')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', os.getenv('CODESPACE_NAME', '')):
        raise ValueError('Missing Codespace identity.')
    if ROOT != Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], cwd=ROOT, text=True).strip()).resolve():
        raise ValueError('Run from the isolated source worktree.')
    if subprocess.check_output(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=ROOT, text=True).strip() == 'main':
        raise ValueError('Do not run this test on main.')
    result = subprocess.check_output(['gh', 'api', 'repos/' + REPO, '--jq', '.private and (.owner.type == "User")'], cwd=ROOT, text=True).strip()
    if result != 'true':
        raise ValueError('Private personal repository verification failed.')
    if not DATA.is_relative_to(ROOT) or DATA.resolve() != DATA:
        raise ValueError('Unsafe smoke data location.')
    subprocess.run(['git', 'check-ignore', '-q', str(DATA)], cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--confirmed-zero-cost', action='store_true')
    p.add_argument('--confirmed-free-ai-quota', action='store_true')
    args = p.parse_args()
    if not (args.confirmed_zero_cost and args.confirmed_free_ai_quota):
        p.error('First verify Codespaces remaining included quota, no overage, Workers Free, remaining daily AI neurons, and model terms. Both confirmations required.')
    os.umask(0o077)
    verify_environment()
    if (DATA / 'attempt.json').exists():
        raise ValueError('Existing one-shot attempt. Do not delete or repeat; reconcile its receipt.')
    account = os.getenv('CLOUDFLARE_ACCOUNT_ID', '') or input('Cloudflare Account ID: ').strip()
    if not re.fullmatch(r'[a-fA-F0-9]{32}', account):
        raise ValueError('Invalid Cloudflare account ID.')
    token = os.getenv('CLOUDFLARE_API_TOKEN', '')
    if not token:
        if not sys.stdin.isatty():
            raise ValueError('Bind a scoped Codespaces secret or use a real terminal.')
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            token = getpass.getpass('Scoped Workers AI API token (hidden): ')
    if not token or any(c.isspace() for c in token):
        raise ValueError('Missing or invalid token.')
    for key in ('GEMINI_API_KEY', 'GROQ_API_KEY', 'OPENAI_API_KEY', 'STORY_QWEN_MODEL_DIR', 'STORY_FLUX_MODEL_DIR'):
        os.environ.pop(key, None)
    os.environ.update(CLOUDFLARE_ACCOUNT_ID=account, CLOUDFLARE_API_TOKEN=token,
                      STORY_DATA_DIR=str(DATA), STORY_ENABLE_AI='1', STORY_FREE_PLANS_CONFIRMED='1',
                      STORY_IMAGE_LIMIT='15', STORY_TEXT_LIMIT='1', STORY_PAYMENT_SANDBOX='0',
                      STORY_PREVIEW='0', STORY_PREVIEW_ADMIN_PASSWORD='', STORY_BANK_INSTRUCTIONS='',
                      STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0', STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0',
                      STORY_CLOUD_PRIVACY_REVIEWED='0', STORY_BIND='127.0.0.1')
    del token
    import config
    import engine
    import studio
    import providers
    from instance_lock import exclusive
    from PIL import Image
    import io
    from provider_usage import collect
    with exclusive(DATA):
        if (DATA / 'attempt.json').exists():
            raise ValueError('One-shot attempt already reserved.')
        if not config.ready('FREE_CF_BOOK'):
            raise ValueError('Cloud provider configuration not ready.')
        studio.init()
        receipt = {'stage': 'EXEC16', 'synthetic_only': True, 'text': 'NOT_RUN', 'image': 'NOT_RUN', 'production': 'NO_GO'}
        with (DATA / 'attempt.json').open('x', encoding='utf8') as f:
            json.dump(receipt, f)
            f.flush()
            os.fsync(f.fileno())
        def save():
            tmp = DATA / 'receipt.tmp'
            tmp.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
            tmp.replace(DATA / 'receipt.json')
        try:
            user = {'id': studio.create_user('exec16_synthetic', secrets.token_urlsafe(24)), 'role': 'customer'}
            child = studio.child_add(user, {'nickname': 'Туршилт', 'age': 3, 'consent': True, 'fictional': True})
            receipt['text'] = 'RESERVED_UNKNOWN'
            save()
            draft = studio.make_draft(user, child, {'topic_id': 'RECON-HELP', 'interest': 'art', 'external_consent': True, 'confirm_api_calls': True})
            if len(draft['ideas']) != 3:
                raise ValueError('Three validated story ideas required.')
            receipt['text'] = 'VALIDATED_DRAFTS'
            receipt['draft_count'] = len(draft['ideas'])
            save()
            order = engine.new({'mode': 'FREE_CF_BOOK', 'nickname': 'Туршилт', 'age': 3, 'theme': 'fictional forest', 'outfit': 'teal coat', 'theme_code': 'forest', 'consent': True, 'synthetic_only': True, 'external_consent': True, 'adult_operator': True})
            record = engine.load(order['id'], order['token'])
            ref = DATA / 'synthetic-reference.png'
            ref.write_bytes(providers.fixture_art('master'))
            provider = engine.provider(record)
            receipt['image'] = 'RESERVED_UNKNOWN'
            save()
            raw = provider.edit([ref], 'Original fictional watercolor picture-book character wearing a teal coat and gold scarf, smiling on a forest path. Preserve the synthetic reference design, no words, no real person.')
            try:
                with Image.open(io.BytesIO(raw)) as im:
                    im.verify()
                with Image.open(io.BytesIO(raw)) as im:
                    im.load()
                    if min(im.size) < 256:
                        raise ValueError('Image too small.')
                    receipt['image_size'] = list(im.size)
                    receipt['image_format'] = im.format
            except Exception:
                engine.stop_cloud('image', 'invalid_smoke_image')
                raise
            (DATA / 'generated-image.bin').write_bytes(raw)
            receipt['image_sha256'] = hashlib.sha256(raw).hexdigest()
            receipt['image'] = 'DECODED_IMAGE'
            receipt['image_request'] = provider.last_request_meta
            receipt['status'] = 'PROVIDER_SMOKE_PASS_ONLY'
        except Exception as e:
            receipt['status'] = 'STOPPED_NO_RETRY'
            receipt['error_type'] = type(e).__name__
        finally:
            receipt['ledger'] = collect(DATA)
            save()
            print(json.dumps(receipt, ensure_ascii=False, indent=2))
            os.environ.pop('CLOUDFLARE_API_TOKEN', None)
        return 0 if receipt.get('status') == 'PROVIDER_SMOKE_PASS_ONLY' else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print('STOP: ' + type(e).__name__ + ' (check preflight and existing receipt; no automatic retry)', file=sys.stderr)
        sys.exit(1)
