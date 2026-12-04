"""Same-origin and localhost guards for the private Codespaces pilot."""
import os
import json
import re

def active():
    return os.getenv('STORY_CODESPACE_PILOT') == '1'

def origin(port):
    name=os.getenv('CODESPACE_NAME','')
    domain=os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN','')
    if (os.getenv('CODESPACES')!='true' or port!=8770 or
        not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}',name) or domain!='app.github.dev'):
        raise PermissionError('Invalid Codespaces environment')
    return f'https://{name}-{port}.{domain}'

def guard(host, request_origin, method, peer, local_header, port):
    expected=origin(port)
    if peer not in ('127.0.0.1','::1'):
        raise PermissionError('Loopback proxy only')
    allowed_hosts={expected.removeprefix('https://'),f'localhost:{port}',f'127.0.0.1:{port}','localhost','127.0.0.1'}
    if host not in allowed_hosts:
        raise PermissionError('Host denied')
    if request_origin is not None and request_origin!=expected:
        raise PermissionError('Origin denied')
    if method=='POST' and (request_origin!=expected or local_header!='1'):
        raise PermissionError('Same-origin HTTPS POST required')

def startup(bind, port):
    if not active(): return
    origin(port)
    if bind!='127.0.0.1' or os.getenv('STORY_PREVIEW')=='1':
        raise SystemExit('Private pilot requires loopback and no preview bypass')
    private_flux=os.getenv('STORY_CODESPACE_FLUX_PILOT')=='1'
    for key in ('STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED','STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED','STORY_CLOUD_PRIVACY_REVIEWED'):
        if os.getenv(key)=='1':raise SystemExit('Private pilot: real-child processing disabled')
    if not private_flux and any(os.getenv(key)=='1' for key in ('STORY_ENABLE_AI','STORY_FREE_PLANS_CONFIRMED')):
        raise SystemExit('Private fixture pilot: live AI disabled')
    if private_flux and (os.getenv('STORY_IMAGE_LIMIT')!='20' or os.getenv('STORY_ENABLE_AI')!='1'
                         or os.getenv('STORY_FREE_PLANS_CONFIRMED')!='1'):
        raise SystemExit('Private FLUX pilot requires the verified bounded startup')
    if os.getenv('STORY_BANK_INSTRUCTIONS') or os.getenv('STORY_PREVIEW_ADMIN_PASSWORD'):
        raise SystemExit('Private pilot: payment and preview credentials prohibited')
    if private_flux:
        from cloudflare_preflight import preflight
        report=preflight()
        print(json.dumps(report),flush=True)
        # 20 attempts, each up to four inputs and four output tiles.
        if report['status']!='READ_VERIFIED' or report['pilot_remaining_if_all_today_usage_counted']<2600:
            raise SystemExit('Verified Workers Free and at least 2600 pilot neurons required')
