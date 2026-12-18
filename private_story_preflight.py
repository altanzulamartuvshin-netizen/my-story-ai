"""Read-only real-photo pipeline readiness report. No paid calls or downloads.

This checks prerequisites only. Never treats model presence or hardware as
evidence of image, speech, story, motion, identity, or lip-sync quality.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path


def _module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def gpu_info():
    """No device serial, hostname, user or file path in the report."""
    cmd=shutil.which('nvidia-smi')
    if not cmd:return []
    try:
        p=subprocess.run([cmd,'--query-gpu=name,memory.total,memory.free','--format=csv,noheader,nounits'],
                         text=True,capture_output=True,timeout=8,check=True)
        found=[]
        for line in p.stdout.splitlines()[:16]:
            name,total,free=(x.strip() for x in line.rsplit(',',2))
            if total.isdigit() and free.isdigit():
                found.append({'name':name[:120],'total_mib':int(total),'free_mib':int(free)})
        return found
    except (OSError,ValueError,subprocess.SubprocessError):
        return []


def report(*,check_ollama=False):
    import config
    import private_photo_cast as pc
    import private_photo_story as ps
    import private_story_media as pm
    gpu=gpu_info()
    torch_present=_module('torch')
    cuda=False;bf16=False;torch_check='MISSING'
    if torch_present:
        try:
            import torch
            cuda=bool(torch.cuda.is_available())
            bf16=bool(cuda and torch.cuda.is_bf16_supported())
            torch_check='CHECKED'
        except Exception:torch_check='IMPORT_OR_RUNTIME_FAILED'
    image_path=config.LOCAL_PATHS.get('LOCAL_QWEN','')
    snapshot_configured=bool(image_path and (Path(image_path)/'model_index.json').is_file())
    diffusers_present=_module('diffusers')
    ollama='NOT_CHECKED'
    if check_ollama:
        from puzzle_library.local_runtime_preflight import check_text
        try:
            check_text()
            ollama='INSTALLED_TAG_CONFIRMED'
        except Exception:ollama='UNAVAILABLE_OR_UNVERIFIED'
    voice={
        'operator_confirmed':os.getenv('STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED')=='1',
        'key_present':bool(os.getenv('ELEVENLABS_API_KEY','').strip()),
        'character_ceiling_configured':pm.credit_ceiling()>0,
        'enabled':pm.voice_enabled(),
        'provider_balance_checked':False,
        'actual_voice_quality_verified':False,
    }
    motion_confirmed=os.getenv('STORY_PRIVATE_WAN_OFFLINE_CONFIRMED')=='1'
    wan_settings='NOT_CONFIGURED'
    if motion_confirmed:
        try:
            pm.motion_config()
            wan_settings='PINNED_LOCAL_CONFIGURATION_CHECKED'
        except Exception:wan_settings='NOT_READY'
    # Public upstream command for Wan2.2 TI2V-5B at 720p expects a nominal
    # 24-GB GPU. Drivers may report a slightly smaller usable MiB total.
    # Do not claim this threshold guarantees successful inference.
    nominal_wan_vram=any(g['total_mib']>=23000 for g in gpu)
    audio_tools=bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))
    root=config.DATA
    while not root.exists() and root!=root.parent:root=root.parent
    try:disk_gib=round(shutil.disk_usage(root).free/1024**3,1)
    except OSError:disk_gib=None
    stages={
        'storage':{'operator_protected_local_storage':pc.storage_ready()},
        'photo':{'snapshot_configured':snapshot_configured,'torch':torch_check,'torch_cuda':cuda,'bf16':bf16,
                 'diffusers':diffusers_present,'runtime_enabled':bool(pc.render_ready())},
        'text':{'operator_confirmed':ps.text_enabled(),'ollama_local_tag':ollama},
        'voice':voice,
        'motion':{'operator_confirmed':motion_confirmed,'pinned_settings':wan_settings,'nominal_24gb_gpu_detected':nominal_wan_vram},
    }
    blockers=[]
    if not pc.storage_ready():blockers.append('PRIVATE_STORAGE_AND_RIGHTS_ATTESTATION_REQUIRED')
    if not cuda or not bf16 or not diffusers_present: blockers.append('QWEN_CUDA_BF16_DEPENDENCIES_REQUIRED')
    if not snapshot_configured:blockers.append('QWEN_SNAPSHOT_REQUIRED')
    if not config.LIVE:blockers.append('LOCAL_AI_NOT_ENABLED')
    if not ps.text_enabled() or ollama!='INSTALLED_TAG_CONFIRMED':blockers.append('LOCAL_OLLAMA_AND_TEXT_ATTESTATION_REQUIRED')
    if not audio_tools:blockers.append('FFMPEG_AND_FFPROBE_REQUIRED')
    if not voice['enabled']:blockers.append('ELEVENLABS_TEXT_ONLY_OPT_IN_AND_EXISTING_CREDIT_LIMIT_REQUIRED')
    if wan_settings!='PINNED_LOCAL_CONFIGURATION_CHECKED':blockers.append('WAN_PINNED_LOCAL_RUNTIME_REQUIRED')
    if not nominal_wan_vram:blockers.append('WAN_720P_NOMINAL_24GB_GPU_NOT_DETECTED')
    return {'schema':1,'purpose':'PRIVATE_REAL_PHOTO_PREREQUISITES_ONLY','gpu':gpu,'free_disk_gib':disk_gib,
            'ffmpeg_and_ffprobe':audio_tools,'stages':stages,'blockers':blockers,
            'ready_for_operator_smoke_test':not blockers,'actual_inference_tested':False,
            'customer_photo_processed':False,'provider_requests_sent':0,'paid_actions_performed':0,
            'release_allowed':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-local-ollama',action='store_true',
                        help='Read only /api/tags on the hard-coded local Ollama endpoint')
    args=parser.parse_args()
    print(json.dumps(report(check_ollama=args.check_local_ollama),indent=2,ensure_ascii=False))


if __name__=='__main__':main()
