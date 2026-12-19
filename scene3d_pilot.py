"""Local-only fixed 3D scene renderer and immutable operator preview.
No model service, user images, order mutation, external input or release path.
"""
import argparse
import html
import io
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
import scene3d_contract as c
import colab_pilot_import as legacy
from studio_media import command, local_file

ROOT=Path(__file__).resolve().parent
KEYS=('start.png','handoff.png','end.png')
NAMES=(*KEYS,'trace.json','motion.mp4')
MAX={**{n:8*1024*1024 for n in KEYS},'trace.json':65536,'motion.mp4':32*1024*1024}
REVIEW='review.json'
REPORT='report.json'
CRITERIA={'cast_continuity':'Хоёр дүр бүх кадрт тогтвортой, алга болохгүй',
          'initial_owner':'Эхэнд туулай бөмбөгийг барьж, үнэгийн сарвуу хоосон',
          'transfer':'Хоёр дүр сарвуугаа сунгаж бөмбөг дамжуулна',
          'final_owner':'Төгсгөлд үнэг бөмбөгийг барьж, туулайн сарвуу хоосон',
          'motion_quality':'Сарвуу, бөмбөгийн хөдөлгөөн тасралтгүй; хүүхдэд зохимжтой'}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def raw(path,limit):return local_file(path,limit).read_bytes()
def read_json(path,limit):return json.loads(raw(path,limit))
def write(path,obj):
    with Path(path).open('xb') as out:out.write(c.canonical(obj))

def check_job(root):
    root=Path(root);require(not root.is_symlink() and root.is_dir(),'Local job directory required')
    src=raw(root/'job.json',8192);j=json.loads(src)
    require(isinstance(j,dict) and src==c.canonical(c.job(j.get('job_id'))),'Fixed fictional job contract required')
    return root,j,src

def validate_trace(data):
    require(isinstance(data,dict) and set(data)=={'schema','frames','engine','device'} and data['schema']==3 and
      data['device']=='CPU' and isinstance(data['engine'],str) and bool(re.fullmatch(r'[0-9.]{3,20}',data['engine'])),'Invalid trace runtime')
    frames=data['frames'];require(isinstance(frames,list) and len(frames)==c.FRAMES,'Incomplete scene trace')
    for f,item in enumerate(frames):
        require(isinstance(item,dict) and set(item)=={'pose','visible_geometry'} and item['pose']==c.pose(f),'Changed scene timeline')
        c.check_pose(item['pose'])
        vis=item['visible_geometry']
        require(isinstance(vis,dict) and set(vis)==set(c.ENTITIES) and all(v is True for v in vis.values()),'Missing entity geometry')
    return {'geometry_checked_frames':len(frames),'all_actor_and_prop_geometry_visible':True,'owner_start':'rabbit','owner_end':'fox'}

def verify_keyframe_binding(path,stage):
    # Lossy H264 decoded frame vs exact PNG. Prevent unrelated/partial clip.
    diffs={}
    for n,frame in zip(KEYS,c.KEYFRAMES):
        decoded=command(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe',
            '-f','mov','-i',str(path),'-vf',f"select=eq(n\\,{frame})",'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'])
        with Image.open(io.BytesIO(decoded)) as a,Image.open(stage/n) as b:
            require(a.size==b.size==c.SIZE,'Decoded frame size mismatch')
            value=round(sum(ImageStat.Stat(ImageChops.difference(a.convert('RGB'),b.convert('RGB'))).mean)/3,3)
            require(value<=8.0,'Video keyframe does not match still')
            diffs[n]=value
    return diffs

def assemble(root,work,elapsed_ms):
    root,j,jraw=check_job(root);work=Path(work);dst=root/'preview'
    require(not dst.exists() and not dst.is_symlink(),'Preview immutable')
    frames=[work/f'frame-{i:03d}.png' for i in range(c.FRAMES)]
    require(set(work.glob('frame-*.png'))==set(frames),'Missing or extra rendered frames')
    for frame in frames:legacy.image_check(raw(frame,8*1024*1024),c.SIZE)
    trace=read_json(work/'trace.json',MAX['trace.json']);geometry=validate_trace(trace)
    with tempfile.TemporaryDirectory(prefix='.scene3d-',dir=root) as tmp:
        stage=Path(tmp)/'stage';stage.mkdir(mode=0o700)
        for name,index in zip(KEYS,c.KEYFRAMES):shutil.copyfile(frames[index],stage/name)
        shutil.copyfile(work/'trace.json',stage/'trace.json')
        out=stage/'motion.mp4'
        command(['ffmpeg','-nostdin','-v','error','-n','-framerate',str(c.FPS),'-start_number','0',
             '-i',str(work/'frame-%03d.png'),'-frames:v',str(c.FRAMES),'-an','-c:v','libx264','-threads','2',
             '-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out)])
        media=legacy.validate_video(out,j)
        require(media['distinct_frame_hashes']>=c.FRAMES//2,'Insufficient changing decoded frames')
        media['keyframe_rgb_mae']=verify_keyframe_binding(out,stage)
        assets={n:c.sha(raw(stage/n,MAX[n])) for n in NAMES}
        rep={'schema':3,'job_id':j['job_id'],'job_sha256':c.sha(jraw),'stage':'preview',
             'state':'LOCAL_3D_RESEARCH_PREVIEW','artifacts':assets,'renderer':'BLENDER_CYCLES_CPU',
             'renderer_version':trace['engine'],'elapsed_ms':elapsed_ms,'geometry':geometry,'media':media,
             'ai_generated':False,'identity_verified':False,'customer_data_allowed':False,'release_allowed':False,
             'paid_calls':0,'audio_present':False}
        write(stage/REPORT,rep);require(not dst.exists() and not dst.is_symlink(),'Preview immutable')
        stage.rename(dst)
    return rep

def run(root,pid,blender='blender'):
    root=Path(root).absolute();exe=shutil.which(blender)
    if not exe:raise RuntimeError('BLOCKED: Blender is not installed')
    j=c.job(pid);root.mkdir(parents=True,exist_ok=False,mode=0o700);write(root/'job.json',j)
    began=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='.scene3d-render-',dir=root) as tmp:
        with (root/'render.log').open('xb') as log:
            subprocess.run([exe,'--background','--factory-startup','--disable-autoexec','--threads','8',
                '--python-exit-code','17','--python',str(ROOT/'scene3d_blender.py'),'--',tmp],
                check=True,timeout=1800,stdout=log,stderr=subprocess.STDOUT)
        return assemble(root,tmp,round((time.monotonic()-began)*1000))

def preview_report(root):
    root,j,jraw=check_job(root);path=root/'preview';require(not path.is_symlink() and path.is_dir(),'No completed preview')
    rep=read_json(path/REPORT,65536)
    require(isinstance(rep,dict) and rep.get('schema')==3 and rep.get('job_id')==j['job_id'] and
        rep.get('job_sha256')==c.sha(jraw) and rep.get('stage')=='preview' and rep.get('state')=='LOCAL_3D_RESEARCH_PREVIEW'
        and rep.get('renderer')=='BLENDER_CYCLES_CPU' and rep.get('paid_calls')==0 and
        all(rep.get(k) is False for k in ('ai_generated','identity_verified','customer_data_allowed','release_allowed','audio_present'))
        and isinstance(rep.get('artifacts'),dict) and set(rep['artifacts'])==set(NAMES),'Invalid report')
    require(all(c.sha(raw(path/n,MAX[n]))==rep['artifacts'][n] for n in NAMES),'Asset changed')
    trace=read_json(path/'trace.json',MAX['trace.json']);require(rep.get('geometry')==validate_trace(trace) and rep.get('renderer_version')==trace['engine'],'Trace report mismatch')
    return rep

def validate_review(body,report):
    require(isinstance(body,dict) and set(body)=={'stage','report_sha256','criteria'} and body['stage']=='preview'
        and body['report_sha256']==c.sha(c.canonical(report)) and isinstance(body['criteria'],dict) and set(body['criteria'])==set(CRITERIA),'Exact report review required')
    for v in body['criteria'].values():
        require(isinstance(v,dict) and set(v)=={'pass','observation'} and type(v['pass']) is bool
          and isinstance(v['observation'],str) and 3<=len(v['observation'].strip())<=400 and not any(ord(x)<32 for x in v['observation']),'Observation required')
    return {'state':'PASS_RESEARCH_ONLY' if all(v['pass'] for v in body['criteria'].values()) else 'FAILED_QUALITY',
        'criteria':body['criteria']}

def review(root,report):
    path=Path(root)/'preview'/REVIEW
    return validate_review(read_json(path,32768),report) if path.exists() or path.is_symlink() else {'state':'REVIEW_REQUIRED','criteria':{}}

def record_review(root,body):
    rep=preview_report(root);result=validate_review(body,rep)
    write(Path(root)/'preview'/REVIEW,body)
    return result

def report_view(root):
    rep=preview_report(root);return rep|{'review':review(root,rep),'review_binding':c.sha(c.canonical(rep))}

def asset(root,name):
    require(name in NAMES and name!='trace.json','Unknown preview asset')
    rep=preview_report(root);data=raw(Path(root)/'preview'/name,MAX[name])
    require(c.sha(data)==rep['artifacts'][name],'Asset changed')
    return data

def list_jobs(store):
    store=Path(store)
    if store.is_symlink():raise ValueError('Invalid pilot store')
    if not store.is_dir():return []
    # Bounded local index. Do not read order data or display arbitrary filenames.
    jobs=[]
    for directory in sorted(store.iterdir(),key=lambda x:x.name)[:100]:
        if not re.fullmatch('[a-f0-9]{32}',directory.name) or directory.is_symlink() or not directory.is_dir():continue
        try:
            _,j,_=check_job(directory)
            if j['job_id']!=directory.name:continue
            if not (directory/'preview').exists():
                jobs.append({'job_id':directory.name,'state':'NOT_COMPLETED','frames':0});continue
            r=report_view(directory)
            jobs.append({'job_id':directory.name,'state':r['review']['state'],'frames':r['media']['video_frames']})
        except (ValueError,FileNotFoundError,KeyError,TypeError):
            jobs.append({'job_id':directory.name,'state':'INVALID_PREVIEW','frames':0})
        if len(jobs)>=20:break
    return jobs


def comparison_html(root):
    r=report_view(root);prefix='/api/admin/scene3d-pilot/'+r['job_id']+'/preview'
    labels=('Эхлэл — туулай барьсан','Дамжуулалт — хоёр сарвуу хүрсэн','Төгсгөл — үнэг барьсан')
    figs=''.join(f'<figure><img src="{prefix}/{n}" alt="{label}"><figcaption>{label}</figcaption></figure>' for n,label in zip(KEYS,labels))
    if r['review']['state']=='REVIEW_REQUIRED':
        fields=''.join(f'<fieldset data-criterion="{k}"><legend>{v}</legend><label>Үнэлгээ<select required><option value="">Сонгоно уу</option><option value="pass">Тэнцсэн</option><option value="fail">Тэнцээгүй</option></select></label><label>Харагдсан нотолгоо<textarea required minlength="3" maxlength="400" rows="2"></textarea></label></fieldset>' for k,v in CRITERIA.items())
        rows=f'<form id="cast-pilot-review" data-stage="preview" data-binding="{r["review_binding"]}">{fields}<button type="submit">Үнэлгээ хадгалах</button><p id="cast-pilot-status" role="status"></p></form><script src="/colab-cast-review.js" defer></script>'
    else:
        rows='<ul>'+''.join('<li>'+v+': '+('Тэнцсэн — ' if r['review']['criteria'][k]['pass'] else 'Тэнцээгүй — ')+html.escape(r['review']['criteria'][k]['observation'])+'</li>' for k,v in CRITERIA.items())+'</ul>'
    return (f'<!doctype html><html lang="mn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>My Story AI · 3D үйлдэл</title><link rel="stylesheet" href="/studio.css"></head><body><main class="colab-pilot-preview"><h1>3D дүрийн үйлдлийн туршилт</h1>'
       f'<p>Blender CPU · {c.FRAMES} кадр · {c.FRAMES/c.FPS:g} секунд · дуугүй. Зөвхөн зохиомол дүр, бодит зураг биш.</p><video controls playsinline src="{prefix}/motion.mp4"></video><section><h2>Үйлдлийн 3 үе</h2><div class="colab-pilot-images">{figs}</div></section>'
       f'<section><h2>Чанарын хяналт: {r["review"]["state"]}</h2>{rows}</section><p><a href="{prefix}/report.json">Техникийн тайлан</a></p><p>Бодит зурагнаас 3D дүр, lip sync, үйлчилгээний гаргалт баталгаажаагүй.</p></main></body></html>').encode()

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    a=sub.add_parser('run');a.add_argument('root',type=Path);a.add_argument('job_id')
    a=sub.add_parser('report');a.add_argument('root',type=Path)
    a=sub.add_parser('review');a.add_argument('root',type=Path);a.add_argument('review',type=Path)
    a=p.parse_args()
    result=run(a.root,a.job_id) if a.action=='run' else record_review(a.root,read_json(a.review,32768)) if a.action=='review' else report_view(a.root)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
