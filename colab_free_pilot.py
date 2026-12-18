"""Interactive Colab batch pilot: public models and a fixed fictional bunny ONLY.

No web server, tunnel, customer input, DB access, API keys, paid endpoints, or
fallback billing. Results are untrusted preview evidence, not release assets.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import time
import zipfile
from pathlib import Path

IMAGE_MODEL = 'stabilityai/stable-diffusion-xl-base-1.0'
VIDEO_MODEL = 'stabilityai/stable-video-diffusion-img2vid-xt'
PROMPT = ('Original 3D animated family-film style, a single little white rabbit '
          'with a teal scarf and large expressive brown eyes sitting beside '
          'a yellow toy ball in a sunny garden, beautiful soft lighting, '
          'rounded sculpted forms, clean composition, no text, no other character.')
EDIT_PROMPT = PROMPT + ' The rabbit looks happily toward the yellow ball.'
SEED = 40261
DIFFUSERS_VERSION = '0.36.0'
NAMES = ('job.json', 'reference.png', 'scene.png', 'image-receipt.json',
         'motion.mp4', 'video-receipt.json')
MAX_BYTES = {'job.json':4096, 'image-receipt.json':8192, 'video-receipt.json':8192,
             'reference.png':8*1024*1024, 'scene.png':8*1024*1024,
             'motion.mp4':32*1024*1024}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return sha(Path(path).read_bytes())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def job(job_id):
    if not isinstance(job_id,str) or not re.fullmatch(r'[a-f0-9]{32}',job_id):
        raise ValueError('Expected locally generated random pilot job ID')
    return dict(schema=1, job_id=job_id, mode='FICTIONAL_GPU_PILOT',
                image_model=IMAGE_MODEL, video_model=VIDEO_MODEL, seed=SEED,
                image_size=[768,448], video_size=[768,448], video_frames=25,
                video_fps=7, image_steps=18, video_steps=20,
                prompt_sha256=sha(PROMPT.encode()), edit_prompt_sha256=sha(EDIT_PROMPT.encode()),
                customer_data_allowed=False, release_allowed=False)


def write_json(path, obj):
    with Path(path).open('xb') as f:
        f.write(canonical(obj))


def read_job(root):
    raw=(root/'job.json').read_bytes()
    payload=json.loads(raw)
    if not isinstance(payload,dict) or raw!=canonical(job(payload.get('job_id'))):
        raise ValueError('Invalid pilot job, custom inputs not permitted')
    return payload


def get_runtime():
    os.environ.update(HF_HUB_DISABLE_TELEMETRY='1', HF_HUB_DISABLE_IMPLICIT_TOKEN='1')
    import torch
    if importlib.metadata.version('diffusers') != DIFFUSERS_VERSION:
        raise RuntimeError('Install the specified Diffusers version in the free notebook')
    if not torch.cuda.is_available():
        raise RuntimeError('Stop: free CUDA GPU unavailable; no paid fallback')
    device=torch.cuda.get_device_properties(0)
    if device.total_memory < 10*1024**3:
        raise RuntimeError('Stop: insufficient GPU memory')
    torch.cuda.reset_peak_memory_stats()
    return torch, device


def revision(model):
    from huggingface_hub import HfApi
    rev=HfApi().model_info(model,token=False).sha
    if not re.fullmatch(r'[a-f0-9]{40}',rev or ''):
        raise ValueError('Model revision could not be resolved')
    return rev


def receipt(root, model, rev, torch, device, began, files):
    torch.cuda.synchronize()
    return dict(schema=1, job_sha256=file_sha(root/'job.json'), model=model, revision=rev,
                diffusers=DIFFUSERS_VERSION, torch=str(torch.__version__), dtype='float16',
                gpu=device.name, gpu_total_mib=device.total_memory//2**20,
                peak_allocated_mib=round(torch.cuda.max_memory_allocated()/2**20),
                elapsed_ms=round((time.monotonic()-began)*1000),
                artifacts={n:file_sha(root/n) for n in files}, mode='UNVERIFIED_GPU_PREVIEW')


def image(root):
    read_job(root)
    if any((root/n).exists() for n in NAMES[1:4]):raise FileExistsError('Use a new job or reconcile existing output')
    torch,device=get_runtime()
    from diffusers import StableDiffusionXLPipeline, AutoPipelineForImage2Image
    from PIL import Image
    began=time.monotonic(); rev=revision(IMAGE_MODEL)
    print('Resolved image revision:',rev,'GPU:',device.name,flush=True)
    pipe=StableDiffusionXLPipeline.from_pretrained(IMAGE_MODEL, revision=rev, variant='fp16',
                                                 torch_dtype=torch.float16, use_safetensors=True, token=False)
    pipe.enable_model_cpu_offload()
    pipe.enable_vae_tiling()
    with torch.inference_mode():
        first=pipe(prompt=PROMPT, width=768,height=448, num_inference_steps=18,
                   generator=torch.Generator('cpu').manual_seed(SEED)).images[0]
        first.convert('RGB').save(root/'reference.png')
        edit=AutoPipelineForImage2Image.from_pipe(pipe)
        second=edit(prompt=EDIT_PROMPT,image=first,strength=0.32,num_inference_steps=18,
                    generator=torch.Generator('cpu').manual_seed(SEED+1)).images[0]
        second.convert('RGB').save(root/'scene.png')
    r=receipt(root,IMAGE_MODEL,rev,torch,device,began,('reference.png','scene.png'))
    write_json(root/'image-receipt.json',r); print(json.dumps(r,indent=2),flush=True)


def video(root):
    read_job(root)
    if any((root/n).exists() for n in NAMES[4:]):raise FileExistsError('Use a new job or reconcile existing output')
    r=json.loads((root/'image-receipt.json').read_bytes())
    if r['job_sha256']!=file_sha(root/'job.json') or r['artifacts']!={n:file_sha(root/n) for n in ('reference.png','scene.png')}:
        raise ValueError('Video source hash mismatch')
    torch,device=get_runtime()
    from diffusers import StableVideoDiffusionPipeline
    from diffusers.utils import export_to_video
    from PIL import Image
    began=time.monotonic();rev=revision(VIDEO_MODEL)
    print('Resolved video revision:',rev,'GPU:',device.name,flush=True)
    pipe=StableVideoDiffusionPipeline.from_pretrained(VIDEO_MODEL, revision=rev, variant='fp16',
                                                    torch_dtype=torch.float16, use_safetensors=True, token=False)
    pipe.enable_model_cpu_offload()
    pipe.unet.enable_forward_chunking()
    with Image.open(root/'scene.png') as source:
        img=source.convert('RGB')
        if img.size!=(768,448):raise ValueError('Unexpected input dimensions')
    with torch.inference_mode():
        frames=pipe(img,width=768,height=448,num_frames=25, num_inference_steps=20,
                    fps=7,motion_bucket_id=100,noise_aug_strength=.02,
                    decode_chunk_size=2,generator=torch.Generator('cpu').manual_seed(SEED+2)).frames[0]
    if len(frames)!=25:raise ValueError('Model did not return 25 frames')
    export_to_video(frames,str(root/'motion.mp4'),fps=7)
    r=receipt(root,VIDEO_MODEL,rev,torch,device,began,('scene.png','motion.mp4'))
    write_json(root/'video-receipt.json',r); print(json.dumps(r,indent=2),flush=True)


def bundle(root, output):
    read_job(root)
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_STORED) as z:
        for name in NAMES:
            p=root/name
            if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=MAX_BYTES[name]:
                raise ValueError('Missing or oversized artifact: '+name)
            z.write(p,name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    p=sub.add_parser('prepare');p.add_argument('root',type=Path);p.add_argument('job_id',help='Random job ID issued by My Story AI')
    for name in ('image','video','bundle'):
        p=sub.add_parser(name);p.add_argument('root',type=Path)
        if name=='bundle':p.add_argument('output',type=Path)
    a=parser.parse_args()
    if a.action=='prepare':
        a.root.mkdir(mode=0o700,parents=True,exist_ok=False);write_json(a.root/'job.json',job(a.job_id))
        print('Prepared fictional job',a.job_id)
    elif a.action=='bundle':bundle(a.root,a.output)
    else:globals()[a.action](a.root)


if __name__=='__main__':main()
