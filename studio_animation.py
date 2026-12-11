"""Private cloud-GPU animation batch, from approved page images and narration to MP4.
No external API, public release, payment, original photo upload or voice generation.
A server operator must verify model artifacts, rights and compute budget separately.
"""
import argparse
import fcntl
import hashlib
import io
import json
import os
import re
import subprocess
import time
import wave
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from studio_media import assemble, local_file, probe, sha256, stream, MAX_BOOK, MAX_AUDIO, MAX_CLIP, NS

MAX_IMAGE = 16 * 1024 * 1024
MAX_FRAMES = 241  # bounded candidate; long inference has not been benchmarked
RATE, FPS = 24000, 24


def raw(path, limit):
    return local_file(path, limit).read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, limit, expected):
    data = raw(path, limit)
    if digest(data) != expected:
        raise ValueError('Input hash mismatch')
    return data


def plan(book, source, manifest):
    source = Path(source)
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Private input directory required')
    if not isinstance(manifest, dict) or set(manifest) != {'schema','mode','book_sha256','pages'} or type(manifest['schema']) is not int or manifest['schema'] != 1 or manifest['mode'] not in ('SYNTHETIC_TEST','OPERATOR_PREVIEW_ONLY'):
        raise ValueError('Private preview manifest required')
    book_data = checked(book, MAX_BOOK, manifest['book_sha256'])
    with zipfile.ZipFile(io.BytesIO(book_data)) as z:
        if z.getinfo('mimetype').file_size != 20 or z.read('mimetype') != b'application/epub+zip' or z.getinfo('EPUB/package.opf').file_size > 1_000_000:
            raise ValueError('Invalid EPUB')
        spine = ET.fromstring(z.read('EPUB/package.opf')).find(NS+'spine')
        if spine is None or len(spine.findall(NS+'itemref')) != 13:
            raise ValueError('13 ordered pages required')
    pages = manifest['pages']
    if not isinstance(pages,list) or len(pages)!=13:
        raise ValueError('13 ordered scenes required')
    rows=[]; samples=frames=0
    for i,p in enumerate(pages):
        if not isinstance(p,dict) or set(p)!={'page','image_sha256','audio_sha256','motion'} or type(p['page']) is not int or p['page']!=i:
            raise ValueError('Scene schema or order mismatch')
        if not isinstance(p['motion'],str) or not 1<=len(p['motion'].strip())<=500 or len(p['motion'])>500 or any(ord(c)<32 for c in p['motion']):
            raise ValueError('Motion prompt invalid')
        stem=f'page-{i:02}'
        png=checked(source/(stem+'.png'),MAX_IMAGE,p['image_sha256'])
        if png[:8]!=b'\x89PNG\r\n\x1a\n' or png[12:16]!=b'IHDR' or not all(1<=int.from_bytes(png[j:j+4],'big')<=4096 for j in (16,20)):
            raise ValueError('Bounded PNG reference required')
        audio=checked(source/(stem+'.wav'),MAX_AUDIO,p['audio_sha256'])
        with wave.open(io.BytesIO(audio),'rb') as w:
            n=w.getnframes()
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,RATE,'NONE') or n<RATE//4 or n>RATE*10 or len(w.readframes(n))!=2*n:
                raise ValueError('Expected complete mono 24 kHz PCM, 0.25-10 seconds')
        end=(samples+n+999)//1000
        needed=end-frames
        # Wan requires 4n+1 frames. Use the cumulative narration schedule.
        generated=4*((max(0,needed-1)+3)//4)+1
        if not 1<=needed<=generated<=MAX_FRAMES:
            raise ValueError('Scene length exceeds configured inference bound')
        rows.append({**p,'samples':n,'required_frames':needed,'generate_frames':generated,'seed':int(p['image_sha256'][:8],16)+i})
        samples+=n;frames=end
    return rows


def wan_args(python, script, weights, image, motion, frames, seed, output):
    if type(frames) is not int or not 1<=frames<=MAX_FRAMES or (frames-1)%4:
        raise ValueError('Wan frame count must be 4n+1')
    return [str(python),str(script),'--task','ti2v-5B','--size','1280*704','--ckpt_dir',str(weights),
            '--offload_model','True','--convert_model_dtype','--t5_cpu','--image',str(image),
            '--prompt',motion,'--frame_num',str(frames),'--base_seed',str(seed),'--save_file',str(output)]


def save(path, obj):
    payload=json.dumps(obj,sort_keys=True,ensure_ascii=False).encode('utf8')
    tmp=path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def snapshot(path, data):
    if path.exists() or path.is_symlink():
        if raw(path,len(data))!=data: raise ValueError('Staged input changed')
    else:
        with path.open('xb') as f: f.write(data)


def run(book, source, manifest, job, render, renderer_id):
    """One private Linux job; completed scenes reused, unknown render outcome held.
    render is a trusted server-side callable, never selected by a customer.
    """
    start=time.monotonic()
    rows=plan(book,source,manifest)
    source,job=Path(source),Path(job)
    if not isinstance(renderer_id,str) or not 1<=len(renderer_id)<=200:
        raise ValueError('Renderer identity required')
    identity=digest(json.dumps([manifest,renderer_id],sort_keys=True,ensure_ascii=False).encode('utf8'))
    job.mkdir(mode=0o700,exist_ok=True)
    if job.is_symlink() or job.stat().st_mode & 0o077 or job.stat().st_uid!=os.getuid():
        raise ValueError('Job directory must be private and operator-owned')
    fd=os.open(job/'lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state_path=job/'state.json'
        staged=job/'inputs'; staged.mkdir(mode=0o700,exist_ok=True)
        snapshot(staged/'book.epub',checked(book,MAX_BOOK,manifest['book_sha256']))
        for r in rows:
            stem=f"page-{r['page']:02}"
            for ext,limit,key in [('.png',MAX_IMAGE,'image_sha256'),('.wav',MAX_AUDIO,'audio_sha256')]:
                snapshot(staged/(stem+ext),checked(source/(stem+ext),limit,r[key]))
        if state_path.exists():
            state=json.loads(raw(state_path,65536))
            if state['identity']!=identity: raise ValueError('Conflicting resume')
        else:
            state={'schema':1,'identity':identity,'renderer_id':renderer_id,'scenes':[{'state':'PENDING'} for _ in rows]}
            save(state_path,state)
        if any(s['state']=='RUNNING' for s in state['scenes']):
            raise RuntimeError('Unknown render outcome; reconcile before retry')
        for r,s in zip(rows,state['scenes'],strict=True):
            stem=f"page-{r['page']:02}";clip=staged/(stem+'.mp4')
            if s['state']=='DONE':
                if sha256(local_file(clip,MAX_CLIP))!=s['sha256']:raise ValueError('Completed clip changed')
                continue
            if s['state']!='PENDING' or clip.exists() or clip.is_symlink():raise RuntimeError('Unexpected render state')
            s['state']='RUNNING';save(state_path,state)
            motion=r['motion']+' Preserve the reference character face, hair, clothing, age and proportions; no morphing or new characters.'
            render(staged/(stem+'.png'),motion,r['generate_frames'],r['seed'],clip)
            v=stream(probe(local_file(clip,MAX_CLIP),True),'video')
            if v.get('avg_frame_rate')!='24/1' or not r['required_frames']<=int(v.get('nb_read_frames','0'))<=r['generate_frames'] or not all(1<=int(v[k])<=4096 for k in ('width','height')):
                raise ValueError('Generated clip format or duration mismatch')
            s.update(state='DONE',sha256=sha256(clip));save(state_path,state)
        delivery=job/'delivery'
        if 'result' in state:
            result=state['result']
            for name,h in result['artifacts'].items():
                if sha256(local_file(delivery/name,MAX_BOOK if name=='narration.mp3' else MAX_CLIP*13))!=h:raise ValueError('Delivery changed')
            return result
        if delivery.exists():raise RuntimeError('Unknown assembly outcome; reconcile before retry')
        media={'schema':1,'mode':manifest['mode'],'package_id':'animation','book_sha256':manifest['book_sha256'],
               'pages':[{'page':r['page'],'audio_sha256':r['audio_sha256'],'video_sha256':s['sha256']} for r,s in zip(rows,state['scenes'],strict=True)]}
        result=assemble(staged/'book.epub',staged,media,delivery)
        result.update(renderer_id=renderer_id,identity=identity,quality_review_required=True,release_allowed=False,pipeline_elapsed_ms=round((time.monotonic()-start)*1000,2))
        state['result']=result;save(state_path,state)
        return result
    finally:os.close(fd)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('book',type=Path);p.add_argument('source',type=Path);p.add_argument('manifest',type=Path);p.add_argument('job',type=Path)
    p.add_argument('--execute',action='store_true');p.add_argument('--wan-repo',type=Path);p.add_argument('--wan-revision');p.add_argument('--python',type=Path);p.add_argument('--weights',type=Path);p.add_argument('--weights-receipt',type=Path)
    p.add_argument('--scene-timeout',type=int,default=900)
    a=p.parse_args();m=json.loads(raw(a.manifest,65536));rows=plan(a.book,a.source,m)
    if not a.execute:
        print(json.dumps({'mode':'PLAN_ONLY','scenes':[{k:r[k] for k in ('page','required_frames','generate_frames')} for r in rows],'release_allowed':False}));return
    if os.environ.get('STORY_ANIMATION_FREE_COMPUTE_CONFIRMED')!='1' or m['mode']!='OPERATOR_PREVIEW_ONLY' or not all([a.wan_repo,a.wan_revision,a.python,a.weights,a.weights_receipt]) or not 1<=a.scene_timeout<=3600:
        raise SystemExit('Execution blocked: operator-approved private preview and verified compute required')
    repo=a.wan_repo.resolve(strict=True);py=a.python.resolve(strict=True);weights=a.weights.resolve(strict=True)
    rev=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True,timeout=15).strip()
    if rev!=a.wan_revision or not re.fullmatch('[a-f0-9]{40}',rev) or subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],timeout=15):raise SystemExit('Unpinned or dirty Wan source')
    # The private operator receipt must describe the reviewed weights and runtime.
    # Its hash binds resume identity; this is not independent license or billing proof.
    receipt=raw(a.weights_receipt,65536)
    renderer_id='wan2.2-ti2v-5b:'+rev+':'+digest(receipt)
    def render(image,motion,frames,seed,output):
        subprocess.run(wan_args(py,repo/'generate.py',weights,image.resolve(),motion,frames,seed,output.resolve()),cwd=repo,check=True,timeout=a.scene_timeout,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    print(json.dumps(run(a.book,a.source,m,a.job,render,renderer_id)))


if __name__=='__main__': main()
