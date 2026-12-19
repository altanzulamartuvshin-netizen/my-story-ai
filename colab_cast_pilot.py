"""Fixed, fictional two-character reference + directed-motion experiment.

No customer input, face recognition, API keys, web service or paid fallback.
Research only (including AnimateDiff academic-use restriction). It never marks
an image, video, or model as production-ready. Run stages in separate processes.
"""
import argparse
import gc
import json
import re
import time
import zipfile
from pathlib import Path

import colab_free_pilot as base

IMAGE = base.IMAGE_MODEL
ADAPTER = 'h94/IP-Adapter'
ADAPTER_WEIGHT = 'ip-adapter-plus_sdxl_vit-h.safetensors'
VIDEO = 'stable-diffusion-v1-5/stable-diffusion-v1-5'
MOTION = 'guoyww/animatediff-motion-adapter-v1-5-3'
CONTROL = 'guoyww/animatediff-sparsectrl-rgb'
IMAGE_MODELS = (IMAGE, ADAPTER)
VIDEO_MODELS = (VIDEO, MOTION, CONTROL)
REFS = ('rabbit.png', 'fox.png')
SCENES = ('before.png', 'after.png')
IMAGES = REFS + SCENES
IMAGE_NAMES = ('job.json', *IMAGES, 'image-receipt.json')
VIDEO_NAMES = (*IMAGE_NAMES, 'motion.mp4', 'video-receipt.json')
MAX_BYTES = {**{n: 8*1024*1024 for n in IMAGES}, 'job.json':8192,
             'image-receipt.json':16384, 'video-receipt.json':16384,
             'motion.mp4':32*1024*1024}
SIZE = (768,448)
VIDEO_SIZE = (512,320)
FRAMES, FPS = 16,8
STEPS, VIDEO_STEPS = 24,20
SEED=42081
STYLE = 'Original stylized 3D animated storybook, sculpted plush forms, expressive eyes, soft cinematic light, clear full-body composition. '
CHARACTERS = ('one white rabbit with long upright ears and teal scarf', 'one orange fox with a white chest and blue vest')
REFERENCE_PROMPTS = tuple(STYLE + x + ', facing camera, full body, isolated on plain light background, no props, one character.' for x in CHARACTERS)
SCENE_PREFIX = STYLE + 'Exactly two animals in a sunny garden, white rabbit with teal scarf on the left, orange fox with blue vest on the right. A single round yellow toy ball. Both full bodies visible. '
SCENE_PROMPTS = (SCENE_PREFIX + 'Rabbit holds the yellow ball with both paws, fox waits with empty paws.',
                 SCENE_PREFIX + 'Rabbit has empty open paws; fox holds the yellow ball with both paws, both smiling.')
MOTION_PROMPT = ('Original 3D animated shot, locked camera. White rabbit on left deliberately reaches forward '
                 'with yellow ball, orange fox on right reaches out and accepts it, ending with ball held by fox '
                 'and empty paws on rabbit. Keep both original characters, clothes and background, exactly two animals.')
NEGATIVE = 'extra characters, duplicated animal, missing animal, swapped clothes, text, blur, malformed paws, distorted face, cropped body, multiple balls'
CRITERIA = {'references_distinct':'Хоёр тусдаа эх дүр тодорхой ялгаатай',
            'identity_consistent':'Дүр бүрийн үс, чих, хувцас, өнгө хоёр кадрт хэвээр',
            'cast_exact':'Хоёр дүр тус тус нэг удаа, солигдоогүй, илүү дүргүй',
            'action_before':'Эхний кадрт туулай шар бөмбөгийг барьсан',
            'action_after':'Дараагийн кадрт үнэг бөмбөг барьж, туулайн сарвуу хоосон',
            'image_quality':'Тод, бүтэн бие, гажилтгүй, хүүхдэд аюулгүй'}
MOTION_CRITERIA = {'directed_action':'Бөмбөг өгч, авч буй үйлдэл ойлгомжтой',
                   'body_motion':'Дүрийн бие, сарвуу хөдөлсөн; зөвхөн камерын хөдөлгөөн биш',
                   'continuity':'Дүр, хувцас, эд зүйл, тоо тогтвортой',
                   'safe_quality':'Гажилт, гэнэтийн тасралт, зохимжгүй хөдөлгөөнгүй'}


def job(pid):
    base.job(pid)  # strict random ID validation
    return {'schema':2,'job_id':pid,'mode':'FICTIONAL_CAST_RESEARCH_ONLY',
            'image_models':list(IMAGE_MODELS),'video_models':list(VIDEO_MODELS),'adapter_weight':ADAPTER_WEIGHT,
            'cast':['rabbit','fox'],'regions':['left','right'], 'image_size':list(SIZE),
            'video_size':list(VIDEO_SIZE),'video_frames':FRAMES,'video_fps':FPS,
            'control_indices':[0,FRAMES-1],'seed':SEED,'image_steps':STEPS,'video_steps':VIDEO_STEPS,
            'prompt_sha256':base.sha(base.canonical([*REFERENCE_PROMPTS,*SCENE_PROMPTS,MOTION_PROMPT,NEGATIVE])),
            'customer_data_allowed':False,'release_allowed':False}


def read_job(root):
    p=Path(root)/'job.json'; raw=file_read(p,MAX_BYTES['job.json']); d=json.loads(raw)
    if not isinstance(d,dict) or raw!=base.canonical(job(d.get('job_id'))):raise ValueError('Fixed fictional job only')
    return d


def file_read(path,limit):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=limit:
        raise ValueError('Missing or oversized fixed artifact: '+path.name)
    return path.read_bytes()


def artifact_hashes(root,names):
    return {n:base.sha(file_read(root/n,MAX_BYTES[n])) for n in names}


def receipt(root, models, revisions, torch, device, began, names, *, input_hashes):
    torch.cuda.synchronize()
    return {'schema':2,'job_sha256':base.file_sha(root/'job.json'),'mode':'UNVERIFIED_GPU_RESEARCH',
            'models':dict(zip(models,revisions)), 'diffusers':base.DIFFUSERS_VERSION,
            'torch':str(torch.__version__),'dtype':'float16','gpu':device.name,
            'gpu_total_mib':device.total_memory//2**20,'peak_allocated_mib':round(torch.cuda.max_memory_allocated()/2**20),
            'elapsed_ms':round((time.monotonic()-began)*1000),'artifacts':artifact_hashes(root,names),'inputs':input_hashes}


def ensure_empty(root,names):
    if root.is_symlink() or any((root/n).exists() or (root/n).is_symlink() for n in names):
        raise FileExistsError('Use a fresh job; do not overwrite previous evidence')


def masks(width,height):
    from PIL import Image,ImageDraw
    out=[]
    for box in ((0,0,width//2-1,height-1),(width//2,0,width-1,height-1)):
        im=Image.new('L',(width,height),0);ImageDraw.Draw(im).rectangle(box,fill=255);out.append(im)
    return out


def assert_prompt_budget(tokenizers, prompts):
    """Never generate a partial instruction by silently truncating CLIP tokens.

    A prompt contract change needs a new version, preserving old job/receipt
    bindings. This intentionally blocks the observed overlength V2 replay.
    """
    for i,tokenizer in enumerate(tokenizers,1):
        if tokenizer is None:raise ValueError('Missing text tokenizer')
        limit=tokenizer.model_max_length
        if type(limit) is not int or not 2 <= limit <= 4096:
            raise ValueError('Unknown text tokenizer context limit')
        for label,content in prompts:
            token_ids=tokenizer(content,add_special_tokens=True,truncation=False,
                                return_attention_mask=False,verbose=False)['input_ids']
            if len(token_ids)>limit:
                raise ValueError(f'PROMPT_BUDGET_EXCEEDED: tokenizer {i}, {label}: {len(token_ids)} > {limit}; revise a versioned prompt contract, never truncate')


def image(root):
    read_job(root);ensure_empty(root,(*IMAGES,'image-receipt.json'))
    torch,device=base.get_runtime()
    from diffusers import StableDiffusionXLPipeline
    from diffusers.image_processor import IPAdapterMaskProcessor
    from transformers import CLIPVisionModelWithProjection, CLIPImageProcessor
    began=time.monotonic(); rev,adapt_rev=map(base.revision,IMAGE_MODELS)
    print('SDXL and IP-Adapter revisions:',rev,adapt_rev,flush=True)
    # Free Colab T4 has more device memory than usable host RAM. Keep the base
    # on GPU before loading the separate image encoder; CPU offload would retain
    # both models in the host, which exhausted the first real runtime.
    if device.total_memory < 14*1024**3:
        raise RuntimeError('This unverified low-host-RAM strategy needs a GPU with at least 14 GiB')
    print('Loading base SDXL without image encoder (FP16, low host memory)...',flush=True)
    pipe=StableDiffusionXLPipeline.from_pretrained(IMAGE,revision=rev,variant='fp16',torch_dtype=torch.float16,
                  image_encoder=None,low_cpu_mem_usage=True,use_safetensors=True,token=False).to('cuda')
    assert_prompt_budget((pipe.tokenizer,pipe.tokenizer_2),[
       *[(f'reference_{i}',p) for i,p in enumerate(REFERENCE_PROMPTS)],
       *[(f'scene_{i}',p) for i,p in enumerate(SCENE_PROMPTS)],
       ('negative',NEGATIVE)])
    gc.collect();pipe.enable_vae_tiling()
    print('Base on device; generating separate fictional references...',flush=True)
    refs=[]
    with torch.inference_mode():
        for i,prompt in enumerate(REFERENCE_PROMPTS):
            im=pipe(prompt=prompt,negative_prompt=NEGATIVE,width=SIZE[0],height=SIZE[1],num_inference_steps=STEPS,
                       generator=torch.Generator('cpu').manual_seed(SEED+i)).images[0].convert('RGB')
            im.save(root/REFS[i]);refs.append(im)
    gc.collect()
    print('References generated; loading image encoder on device...',flush=True)
    encoder=CLIPVisionModelWithProjection.from_pretrained(ADAPTER,subfolder='models/image_encoder',
             revision=adapt_rev,torch_dtype=torch.float16,low_cpu_mem_usage=True,use_safetensors=True,token=False).to('cuda')
    pipe.register_modules(image_encoder=encoder,feature_extractor=pipe.feature_extractor or CLIPImageProcessor())
    gc.collect()
    print('Loading separate spatial adapter...',flush=True)
    # Diffusers supports mask-based conditioning: each reference owns a spatial region.
    pipe.load_ip_adapter(ADAPTER,subfolder='sdxl_models',weight_name=ADAPTER_WEIGHT,
                         revision=adapt_rev,image_encoder_folder=None,token=False)
    pipe.set_ip_adapter_scale([[0.65,0.65]])
    mask=IPAdapterMaskProcessor().preprocess(masks(*SIZE),height=SIZE[1],width=SIZE[0])
    mask=[mask.reshape(1,mask.shape[0],mask.shape[2],mask.shape[3])]
    print('Generating action keyframes with two spatial references...',flush=True)
    with torch.inference_mode():
        for i,prompt in enumerate(SCENE_PROMPTS):
            im=pipe(prompt=prompt,negative_prompt=NEGATIVE,width=SIZE[0],height=SIZE[1],num_inference_steps=STEPS,
                    ip_adapter_image=[refs],cross_attention_kwargs={'ip_adapter_masks':mask},
                    generator=torch.Generator('cpu').manual_seed(SEED+2)).images[0].convert('RGB')
            im.save(root/SCENES[i])
    r=receipt(root,IMAGE_MODELS,(rev,adapt_rev),torch,device,began,IMAGES,input_hashes={})
    base.write_json(root/'image-receipt.json',r);print(json.dumps(r,indent=2),flush=True)


def check_image_binding(root,reviewed_hash):
    raw=file_read(root/'image-receipt.json',MAX_BYTES['image-receipt.json']); r=json.loads(raw)
    if (not re.fullmatch('[a-f0-9]{64}',reviewed_hash or '') or base.sha(raw)!=reviewed_hash or
        r.get('job_sha256')!=base.file_sha(root/'job.json') or r.get('artifacts')!=artifact_hashes(root,IMAGES)):
        raise ValueError('The exact four images must be checked before consuming GPU on motion')
    return reviewed_hash


def video(root,reviewed_hash):
    read_job(root);ensure_empty(root,('motion.mp4','video-receipt.json'))
    check_image_binding(root,reviewed_hash)
    torch,device=base.get_runtime()
    from diffusers import AnimateDiffSparseControlNetPipeline, MotionAdapter, SparseControlNetModel, DPMSolverMultistepScheduler
    from diffusers.utils import export_to_video
    from PIL import Image, ImageOps
    began=time.monotonic();rev,mt,ct=map(base.revision,VIDEO_MODELS)
    print('SparseCtrl revisions:',rev,mt,ct,flush=True)
    adapter=MotionAdapter.from_pretrained(MOTION,revision=mt,variant='fp16',torch_dtype=torch.float16,use_safetensors=True,token=False)
    control=SparseControlNetModel.from_pretrained(CONTROL,revision=ct,variant='fp16',torch_dtype=torch.float16,use_safetensors=True,token=False)
    pipe=AnimateDiffSparseControlNetPipeline.from_pretrained(VIDEO,revision=rev,motion_adapter=adapter,
            controlnet=control,torch_dtype=torch.float16,use_safetensors=True,token=False)
    assert_prompt_budget((pipe.tokenizer,),[('motion',MOTION_PROMPT),('negative',NEGATIVE)])
    pipe.scheduler=DPMSolverMultistepScheduler.from_config(pipe.scheduler.config,beta_schedule='linear',algorithm_type='dpmsolver++',use_karras_sigmas=True)
    pipe.enable_model_cpu_offload();pipe.enable_vae_slicing()
    if hasattr(pipe.unet,'enable_forward_chunking'):pipe.unet.enable_forward_chunking()
    frames=[]
    for n in SCENES:
        with Image.open(root/n) as im:frames.append(ImageOps.pad(im.convert('RGB'),VIDEO_SIZE,color=(220,220,220)))
    with torch.inference_mode():
        result=pipe(prompt=MOTION_PROMPT,negative_prompt=NEGATIVE,width=VIDEO_SIZE[0],height=VIDEO_SIZE[1],
            num_frames=FRAMES,num_inference_steps=VIDEO_STEPS,conditioning_frames=frames,controlnet_frame_indices=[0,FRAMES-1],
            controlnet_conditioning_scale=1.0,generator=torch.Generator('cpu').manual_seed(SEED+3)).frames[0]
    if len(result)!=FRAMES:raise ValueError('Incomplete video; no padding or fallback')
    export_to_video(result,str(root/'motion.mp4'),fps=FPS)
    r=receipt(root,VIDEO_MODELS,(rev,mt,ct),torch,device,began,('motion.mp4',),
              input_hashes={**artifact_hashes(root,SCENES),'image-receipt.json':reviewed_hash})
    base.write_json(root/'video-receipt.json',r);print(json.dumps(r,indent=2),flush=True)


def bundle(root,output,images_only):
    read_job(root);names=IMAGE_NAMES if images_only else VIDEO_NAMES
    # Check all first, so a missing stage never yields a partial archive.
    for n in names:file_read(root/n,MAX_BYTES[n])
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_STORED) as z:
        for n in names:z.write(root/n,n)


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
    a=sub.add_parser('prepare');a.add_argument('root',type=Path);a.add_argument('job_id')
    for name in ('image','video','bundle'):
        a=sub.add_parser(name);a.add_argument('root',type=Path)
        if name=='video':a.add_argument('--reviewed-images-sha256',required=True)
        if name=='bundle':a.add_argument('output',type=Path);a.add_argument('--images-only',action='store_true')
    a=p.parse_args()
    if a.action=='prepare':a.root.mkdir(parents=True,exist_ok=False,mode=0o700);base.write_json(a.root/'job.json',job(a.job_id))
    elif a.action=='image':image(a.root)
    elif a.action=='video':video(a.root,a.reviewed_images_sha256)
    else:bundle(a.root,a.output,a.images_only)


if __name__=='__main__':main()
