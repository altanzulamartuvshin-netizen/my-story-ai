import os, re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DATA=Path(os.getenv('STORY_DATA_DIR',str(ROOT/'data'))).resolve()
MODES=('DEMO_FIXTURE','FREE_CLOUD','FREE_CLOUD_TEMPLATE','LOCAL_QWEN','LOCAL_FLUX','FREE_CF_BOOK')
LIVE=os.getenv('STORY_ENABLE_AI')=='1'
# Operator attestation; API keys alone cannot establish billing plan.
FREE_CONFIRMED=os.getenv('STORY_FREE_PLANS_CONFIRMED')=='1'
CF_ACCOUNT=os.getenv('CLOUDFLARE_ACCOUNT_ID','')
CF_TOKEN=os.getenv('CLOUDFLARE_API_TOKEN','')
GEMINI_KEY=os.getenv('GEMINI_API_KEY','')
CF_MODEL='@cf/black-forest-labs/flux-2-klein-4b'
PRIVATE_FLUX_PILOT=os.getenv('STORY_CODESPACE_PILOT')=='1' and os.getenv('STORY_CODESPACE_FLUX_PILOT')=='1'
GEMINI_MODEL='gemini-2.5-flash-lite'
CF_TEXT_MODEL='@cf/openai/gpt-oss-20b'
LOCAL_PATHS={'LOCAL_QWEN':os.getenv('STORY_QWEN_MODEL_DIR',''),'LOCAL_FLUX':os.getenv('STORY_FLUX_MODEL_DIR','')}
# No paid provider is registered. Limits are persistent lifetime attempts per data dir.
IMAGE_LIMIT=int(os.getenv('STORY_IMAGE_LIMIT','12'))
TEXT_LIMIT=int(os.getenv('STORY_TEXT_LIMIT','1'))
MAX_REVISION=2
MAX_ORDER_IMAGES=20
MAX_ORDER_TEXT=2
MAX_UPLOAD=5*1024*1024
CLOUD_REAL_PHOTOS=os.getenv('STORY_CLOUD_PRIVACY_REVIEWED')=='1'
# Current pilot is description-only in every launcher. Environment flags cannot reopen photo mode.
# Photo-enabled regression tests may explicitly patch this constant in an isolated synthetic harness.
DESCRIPTION_ONLY=True
CLOUD_MODES=('FREE_CLOUD','FREE_CLOUD_TEMPLATE','FREE_CF_BOOK')
# Separate private-pilot operator opt-in. Set only after checking the current
# free allocation and service terms; a true flag is not provider quota evidence.
EXTENDED_CLOUD_PILOT=os.getenv('STORY_EXTENDED_CLOUD_PILOT_CONFIRMED')=='1'
def extended_cloud_ready():
    return bool(DESCRIPTION_ONLY and EXTENDED_CLOUD_PILOT and cloud_ready('FREE_CF_BOOK')
                and IMAGE_LIMIT>=18 and MAX_ORDER_IMAGES>=18)
def cloud_ready(mode='FREE_CLOUD'):
    if PRIVATE_FLUX_PILOT and mode!='FREE_CF_BOOK':return False
    return bool(LIVE and FREE_CONFIRMED and re.fullmatch(r'[a-fA-F0-9]{32}',CF_ACCOUNT) and CF_TOKEN and (mode in ('FREE_CLOUD_TEMPLATE','FREE_CF_BOOK') or GEMINI_KEY) and 0<IMAGE_LIMIT<=40 and 0<TEXT_LIMIT<=5 and (mode!='FREE_CF_BOOK' or IMAGE_LIMIT>=15))
# Explicit operator configuration; no implicit switch or network fallback.
COMFY_MANIFEST=os.getenv('STORY_LOCAL_COMFY_MANIFEST','')
COMFY_CONFIRMED=os.getenv('STORY_LOCAL_COMFY_CONFIRMED','')=='1'
def comfy_requested():
    return bool(COMFY_MANIFEST or COMFY_CONFIRMED)
def comfy_identity():
    from puzzle_library.studio_local_bridge import configured_identity
    return configured_identity(COMFY_MANIFEST,live=LIVE,confirmed=COMFY_CONFIRMED,description_only=DESCRIPTION_ONLY,image_limit=IMAGE_LIMIT)
def local_ready(mode):
    if mode=='LOCAL_FLUX' and comfy_requested():
        return bool(not PRIVATE_FLUX_PILOT and 18<=IMAGE_LIMIT<=40 and 0<TEXT_LIMIT<=5 and comfy_identity())
    p=LOCAL_PATHS.get(mode,'')
    if not LIVE or not p or not (Path(p)/'model_index.json').is_file() or not 0<IMAGE_LIMIT<=40: return False
    try:
        import torch, importlib.util
        return torch.cuda.is_available() and torch.cuda.is_bf16_supported() and importlib.util.find_spec('diffusers') is not None
    except Exception: return False
def ready(mode):
    return mode=='DEMO_FIXTURE' or (cloud_ready(mode) if mode in CLOUD_MODES else local_ready(mode) if mode in LOCAL_PATHS else False)
def live_ready(): return any(cloud_ready(m) for m in CLOUD_MODES) or any(local_ready(m) for m in LOCAL_PATHS)
def model_identity(mode):
    if mode=='LOCAL_FLUX' and comfy_requested():
        identity=comfy_identity()
        if not identity:raise ValueError('Local ComfyUI manifest not approved; no fallback')
        return identity
    return {'DEMO_FIXTURE':('fixture','template'), 'FREE_CLOUD':(CF_MODEL,GEMINI_MODEL),'FREE_CLOUD_TEMPLATE':(CF_MODEL,'template-v4'), 'FREE_CF_BOOK':(CF_MODEL,CF_TEXT_MODEL), 'LOCAL_QWEN':('Qwen/Qwen-Image-Edit-2511','template'), 'LOCAL_FLUX':('black-forest-labs/FLUX.2-klein-4B','template')}[mode]

# Real-photo mode is local-only; operator verifies storage, model license and privacy first.
PRIVATE_PHOTO_STORAGE_CONFIRMED=os.getenv('STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED')=='1'
LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED=os.getenv('STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED')=='1'
def real_local_ready():
    return not DESCRIPTION_ONLY and PRIVATE_PHOTO_STORAGE_CONFIRMED and LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED and local_ready('LOCAL_QWEN') and IMAGE_LIMIT>=16

# EXEC06 payments. Text shown to a customer who pays by bank transfer (account holder, account, bank). Empty = blocked.
BANK_INSTRUCTIONS=os.getenv('STORY_BANK_INSTRUCTIONS','')[:500]
# Test-deployment switch: lets an admin mark a SANDBOX invoice paid. Never a real payment.
PAYMENT_SANDBOX=os.getenv('STORY_PAYMENT_SANDBOX')=='1'
