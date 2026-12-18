"""Revision-bound private audiobook and locally animated film, not a 3D rig.

The user authorizes only approved spoken text to ElevenLabs; no image, idea,
cast record, metadata or source photo leaves the device. Motion uses a pinned,
operator-verified offline Wan runtime, not a hosted fallback.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import config
import engine
import private_photo_cast as pc
import private_photo_story as ps
import story_voice_contract as vc
import story_voice_render as vr
from eleven_turbo_batch import RATE, wav_bytes
from studio_media import probe, stream, ffmpeg, MAX_CLIP

FPS=24
FRAME_SAMPLES=RATE//FPS
MAX_SHOT_FRAMES=240
MAX_SHOTS=120
MAX_FILM_BYTES=128*1024*1024
MAX_TOTAL_SAMPLES=RATE*900


def credit_ceiling():
    value=os.getenv('STORY_PRIVATE_ELEVEN_CHAR_CEILING','')
    return int(value) if value.isascii() and value.isdigit() and len(value)<=7 and 0<int(value)<=1000000 else 0


def voice_enabled():
    return (pc.storage_ready() and credit_ceiling()>0 and os.getenv('STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED')=='1'
            and bool(os.getenv('ELEVENLABS_API_KEY','').strip()) and bool(shutil.which('ffmpeg')))


def motion_config():
    if not pc.storage_ready() or os.getenv('STORY_PRIVATE_WAN_OFFLINE_CONFIRMED')!='1' or not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        raise ValueError('Локал Wan тохиргоо идэвхгүй.')
    keys=('REPO','REVISION','PYTHON','WEIGHTS','RECEIPT')
    vals={k:os.getenv('STORY_PRIVATE_WAN_'+k,'') for k in keys}
    if not all(vals.values()) or not re.fullmatch(r'[a-f0-9]{40}',vals['REVISION']):
        raise ValueError('Wan-ийн баталсан commit, локал weights, Python, receipt шаардлагатай.')
    repo=Path(vals['REPO']).resolve(strict=True);python=Path(vals['PYTHON']).resolve(strict=True)
    weights=Path(vals['WEIGHTS']).resolve(strict=True);receipt=Path(vals['RECEIPT']).resolve(strict=True)
    if not (repo/'generate.py').is_file() or not python.is_file() or not weights.is_dir() or not receipt.is_file() or not 0<receipt.stat().st_size<=65536:
        raise ValueError('Wan-ийн локал файлууд дутуу.')
    actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True,timeout=15).strip()
    if actual!=vals['REVISION'] or subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],timeout=15):
        raise ValueError('Wan-ийн баталгаажуулсан код өөрчлөгдсөн.')
    return repo,python,weights,'wan2.2-ti2v-5b:'+actual+':'+engine.digest(receipt.read_bytes())


def status():
    return {'voice_enabled':voice_enabled(),'motion_configured':bool(pc.storage_ready() and os.getenv('STORY_PRIVATE_WAN_OFFLINE_CONFIRMED')=='1'),
            'voice_model':vc.MODEL,'motion_model':'Wan2.2 TI2V-5B local',
            'lip_sync_verified':False,'commercial_release_allowed':False}


def invalidate(c,pid,*,film_only=False):
    if film_only:c.execute('DELETE FROM photo_story_movie WHERE project_id=?',(pid,))
    c.execute('DELETE FROM '+('photo_story_film_shots' if film_only else 'photo_story_media')+' WHERE project_id=?',(pid,))


def source(d):
    return [d['plan']['title'],*[p['text'] for p in d['plan']['pages']]]


def roles(d):
    return {'narrator':'Өгүүлэгч',**{'p_'+x['id']:x['label'] for x in d['cast']}}


def verify_assignments(d,assignments):
    if not isinstance(assignments,list) or len(assignments)!=len(source(d)):
        raise ValueError('Хавтас болон бүх хуудасны яриаг бүрэн холбох шаардлагатай.')
    names=roles(d);used=set()
    for page,(text,parts) in enumerate(zip(source(d),assignments)):
        allowed={'narrator',*['p_'+x for x in ps.page_data(d,page)['character_ids']]}
        if not isinstance(parts,list) or not parts or len(parts)>16:
            raise ValueError('Хуудасны ярианы мөр дутуу.')
        if page==0 and (len(parts)!=1 or not isinstance(parts[0],dict) or parts[0].get('role')!='narrator'):
            raise ValueError('Хавтсыг өгүүлэгч уншина.')
        for part in parts:
            if not isinstance(part,dict) or set(part)!={'role','text'} or not isinstance(part['role'],str) or part['role'] not in allowed or part['role'] not in names:
                raise ValueError('Тухайн үзэгдэлд байхгүй эсвэл тодорхойгүй яригч.')
            vc.require_text(part['text'],vc.MAX_UTTERANCE+20)
            if len(part['text'].strip())>vc.MAX_UTTERANCE:
                raise ValueError('Урт мөрийг хуваана уу.')
            used.add(part['role'])
        if ''.join(p['text'] for p in parts)!=text:
            raise ValueError('Яриа эх зохиолыг үг, тэмдэг бүрээр бүтэн хамрах ёстой.')
    return used


def suggest(c,u,pid,body):
    d=ps.approved_record(c,u,pid);ps.expected(d,body,('confirm_local_text',))
    if body['confirm_local_text'] is not True:raise ValueError('Локал AI саналын зөвшөөрөл шаардлагатай.')
    # All text stays local. No voice ID or inferred identity is returned.
    schema=ps.schema_object({'pages':ps.arr(ps.schema_object({
        'number':{'type':'integer','minimum':0,'maximum':len(source(d))-1},
        'parts':ps.arr(ps.schema_object({'role':{'type':'string','enum':list(roles(d))},
                                          'text':ps.text_schema(150)}),1,16)}),len(source(d)))})
    data=[{'page':i,'text':t,'allowed_roles':['narrator',*['p_'+x for x in ps.page_data(d,i)['character_ids']]]} for i,t in enumerate(source(d))]
    msg=[{'role':'system','content':'Split the exact Mongolian manuscript into short contiguous fragments without changing any character, space or punctuation. Assign quoted direct speech to its actual speaker only when evident; narration and speech attribution to narrator. Cover is narrator. No invented dialogue, no absent character, never guess ambiguous speakers: the user reviews all lines. Return every ordered page, JSON only.'},
         {'role':'user','content':json.dumps({'roles':roles(d),'pages':data},ensure_ascii=False)}]
    raw,_=ps.local_text(pc.id_new(),msg,schema)
    if not isinstance(raw,dict) or set(raw)!={'pages'} or not isinstance(raw['pages'],list) or len(raw['pages'])!=len(data):raise ValueError('AI санал дутуу.')
    for i,p in enumerate(raw['pages']):
        if not isinstance(p,dict) or set(p)!={'number','parts'} or type(p['number']) is not int or p['number']!=i:raise ValueError('AI саналын хуудас буруу.')
    parts=[p['parts'] for p in raw['pages']];verify_assignments(d,parts)
    return {'assignments':parts}


def binding(d,contract):
    return pc.hash_json({'revision':d['revision'],'plan_sha256':d['plan_sha256'],'cast_sha256':d['cast_sha256'],
                         'audit_sha256':d['audit_sha256'],'contract':contract})


def setup(c,u,pid,body):
    d=ps.approved_record(c,u,pid);ps.expected(d,body,('assignments','voices','pronunciations','voice_effects','replace_binding'))
    used=verify_assignments(d,body['assignments'])
    if not isinstance(body['voices'],dict) or set(body['voices'])!=used:raise ValueError('Яригч бүрд тусдаа батлах ElevenLabs voice ID шаардлагатай.')
    contract=vc.compile_contract(source(d)[0],source(d)[1:],body['assignments'],body['voices'],1,
                                 body['pronunciations'],body['voice_effects'])
    b=binding(d,contract);old=c.execute('SELECT * FROM photo_story_media WHERE project_id=?',(pid,)).fetchone()
    if body['replace_binding']!=(old['binding'] if old else None):raise ValueError('Дууны хувилбар өөрчлөгдсөн.')
    if old and old['binding']==b:return view(c,u,pid)
    if c.execute("SELECT 1 FROM photo_story_voice_attempts WHERE project_id=? AND state='RESERVED'",(pid,)).fetchone():
        raise ValueError('Тодорхойгүй төлбөртэй дуудлага байна. Оператор шалгана уу.')
    invalidate(c,pid)
    c.execute('INSERT INTO photo_story_media(project_id,revision,plan_sha256,contract_json,binding) VALUES (?,?,?,?,?)',
              (pid,d['revision'],d['plan_sha256'],json.dumps(contract,ensure_ascii=False),b))
    return view(c,u,pid)


def record(c,u,pid):
    d=ps.approved_record(c,u,pid)
    r=c.execute('SELECT * FROM photo_story_media WHERE project_id=?',(pid,)).fetchone()
    if not r:raise ValueError('Эх зохиолын яриа, хоолойг тохируулна уу.')
    m=dict(r);m['contract']=vc.validate(json.loads(m.pop('contract_json')))
    if (m['revision']!=d['revision'] or m['plan_sha256']!=d['plan_sha256'] or m['binding']!=binding(d,m['contract'])
        or m['contract']['source_sha256']!=vc.sha(source(d))):
        raise ValueError('Дууны хувилбар хуучирсан.')
    verify_assignments(d,[[{'role':x['role'],'text':x['text']} for x in p['lines']] for p in m['contract']['pages']])
    return d,m


def check(m,body,keys=()):
    if not isinstance(body,dict) or set(body)!={'binding',*keys} or body['binding']!=m['binding']:
        raise ValueError('Дууны хувилбар өөрчлөгдсөн.')


def lines(m):
    return {x['id']:x for x in vc.utterances(m['contract'])}


def first(m):
    out={}
    for i,l in lines(m).items():out.setdefault(l['role'],i)
    return set(out.values())


def approve(c,u,pid,body):
    _,m=record(c,u,pid);check(m,body,('exact_speakers','text_only_consent','existing_credits','characters'))
    if any(body[x] is not True for x in ('exact_speakers','text_only_consent','existing_credits')) or type(body['characters']) is not int or body['characters']!=sum(len(x['spoken']) for x in lines(m).values()):
        raise ValueError('Яригч, зөвхөн унших текст илгээх зөвшөөрөл, кредит ба тэмдэгтийн тоог батална уу.')
    c.execute('UPDATE photo_story_media SET approved=1,consent=1 WHERE project_id=?',(pid,))
    return view(c,u,pid)


def voice_rows(c,pid,m):
    rows={};expected=lines(m)
    for r in c.execute('SELECT * FROM photo_story_voice_lines WHERE project_id=? ORDER BY line',(pid,)):
        if r['line'] not in expected or r['binding']!=m['binding']:raise ValueError('Дууны холболт зөрсөн.')
        attempt=c.execute('SELECT chars,state FROM photo_story_voice_attempts WHERE project_id=? AND binding=? AND line=?',
                          (pid,m['binding'],r['line'])).fetchone()
        if not attempt or attempt['chars']!=len(expected[r['line']]['spoken']) or attempt['state']!=r['state']:
            raise ValueError('Дууны дуудлагын бүртгэл зөрсөн.')
        if r['state']=='COMPLETE':
            if engine.digest(r['wav'])!=r['sha256']:raise ValueError('Дууны файл өөрчлөгдсөн.')
            vr.validate_wav(r['wav'])
        elif r['state']!='RESERVED' or r['wav'] is not None or r['sha256'] is not None or r['reviewed']:raise ValueError('Дууны төлөв буруу.')
        rows[r['line']]=r
    return rows


def auditions_ready(m,rows):
    return all(i in rows and rows[i]['state']=='COMPLETE' and rows[i]['reviewed']==1 for i in first(m))


def render_line(c,u,pid,i,body):
    _,m=record(c,u,pid);check(m,body,('confirm_existing_credits',))
    rows=voice_rows(c,pid,m);l=lines(m).get(i)
    if (not l or not voice_enabled() or not m['approved'] or not m['consent'] or body['confirm_existing_credits'] is not True):
        raise ValueError('ElevenLabs v4 тохиргоо, баталгаа эсвэл кредитийн зөвшөөрөл дутуу.')
    if (i in rows or c.execute("SELECT 1 FROM photo_story_voice_attempts WHERE project_id=? AND (state='RESERVED' OR (binding=? AND line=?))",(pid,m['binding'],i)).fetchone()):
        raise ValueError('Дуу аль хэдийн үүссэн эсвэл тодорхойгүй хүсэлт байна. Автомат дахин оролдохгүй.')
    if i not in first(m) and not auditions_ready(m,rows):raise ValueError('Яригч бүрийн эхний дээжийг сонсож батална уу.')
    vr.effect_preflight(m['contract'])
    if c.execute('UPDATE photo_story_voice_meter SET attempted_chars=attempted_chars+? WHERE id=1 AND attempted_chars+?<=?',
                 (len(l['spoken']),len(l['spoken']),credit_ceiling())).rowcount!=1:
        raise ValueError('Операторын баталсан тэмдэгтийн дээд хязгаар хүрсэн. Хүсэлт илгээгээгүй.')
    c.execute("INSERT INTO photo_story_voice_lines(project_id,line,binding,state) VALUES (?,?,?,'RESERVED')",(pid,i,m['binding']))
    c.execute("INSERT INTO photo_story_voice_attempts VALUES (?,?,?,?,'RESERVED')",(pid,m['binding'],i,len(l['spoken'])))
    c.commit() # durable before outbound paid request, even if provider times out
    try:
        raw=vr.normalize_mp3(vr._provider(l,os.environ['ELEVENLABS_API_KEY']),l.get('voice_effect'))
        vr.validate_wav(raw)
    except Exception:
        raise ValueError('Дуу үүсгэлт тодорхойгүй. Кредитийг оператор шалгана; автоматаар дахин дуудахгүй.') from None
    if c.execute("UPDATE photo_story_voice_lines SET state='COMPLETE',wav=?,sha256=? WHERE project_id=? AND line=? AND binding=? AND state='RESERVED'",
                 (raw,engine.digest(raw),pid,i,m['binding'])).rowcount!=1:raise ValueError('Дууны хувилбар солигдсон.')
    c.execute("UPDATE photo_story_voice_attempts SET state='COMPLETE' WHERE project_id=? AND binding=? AND line=?",(pid,m['binding'],i))
    return view(c,u,pid)


def review_line(c,u,pid,i,body):
    _,m=record(c,u,pid);check(m,body,('sha256','text_match','speaker_match'))
    r=voice_rows(c,pid,m).get(i)
    if not r or r['state']!='COMPLETE' or r['sha256']!=body['sha256'] or body['text_match'] is not True or body['speaker_match'] is not True:
        raise ValueError('Яг энэ дууны текст, хоолойг сонсож батална уу.')
    c.execute('UPDATE photo_story_voice_lines SET reviewed=1 WHERE project_id=? AND line=?',(pid,i))
    return view(c,u,pid)


def line_audio(c,u,pid,i):
    _,m=record(c,u,pid);r=voice_rows(c,pid,m).get(i)
    if not r or r['state']!='COMPLETE':raise ValueError('Дуу бэлэн биш.')
    return r['wav']


def tracks(c,u,pid):
    d,m=record(c,u,pid);rows=voice_rows(c,pid,m);ls=lines(m)
    if not m['approved'] or not m['consent'] or set(rows)!=set(ls) or any(r['state']!='COMPLETE' or r['reviewed']!=1 for r in rows.values()):
        raise ValueError('Бүх яриаг сонсож, эх зохиол болон яригчтай тулган батална уу.')
    book=[];film=[];timeline=[];offset=0
    for i,l in ls.items():
        r=rows[i];pcm=vr.validate_wav(r['wav']);n=len(pcm)//2
        if offset+n>MAX_TOTAL_SAMPLES:raise ValueError('Дууны нийт урт хязгаараас хэтэрсэн.')
        book.append(pcm);film.append(pcm if l['role']!='narrator' else bytes(len(pcm)))
        timeline.append({**l,'start_sample':offset,'end_sample':offset+n,'audio_sha256':r['sha256']});offset+=n
    return d,m,b''.join(book),b''.join(film),timeline


def audiobook(c,u,pid):
    _,_,pcm,_,_=tracks(c,u,pid)
    return vr._encode(pcm)[1]


def shots(c,u,pid):
    d,m,_,film,timeline=tracks(c,u,pid)
    if not any(l['role']=='p_'+d['intake']['hero_id'] for l in timeline):
        raise ValueError('Кинонд гол дүр өөрөө ярих мөр шаардлагатай. Зохиол, яриагаа хянаж засна уу.')
    arts={i:ps.art(c,u,pid,d,i,approved=True) for i in range(len(source(d)))}
    rows=[];previous=0
    for l in timeline:
        p=ps.page_data(d,l['page'])
        end=(l['end_sample']+FRAME_SAMPLES-1)//FRAME_SAMPLES
        while previous<end:
            count=min(MAX_SHOT_FRAMES,end-previous)
            kind='VISUAL_ACTION' if l['role']=='narrator' else 'DIALOGUE'
            actor=roles(d)[l['role']]
            row={'shot':len(rows)+1,'page':l['page'],'line':l['id'],'role':l['role'],'kind':kind,
                 'start_frame':previous,'frames':count,'generate_frames':4*((count-1+3)//4)+1,
                 'image_sha256':arts[l['page']]['sha256'],'audio_sha256':l['audio_sha256'],
                 'action':p['action'],'actor':actor,'spoken':l['spoken'] if kind=='DIALOGUE' else ''}
            row['binding']=pc.hash_json({'media':m['binding'],**row})
            rows.append(row);previous+=count
            if len(rows)>MAX_SHOTS:raise ValueError('120 хөдөлгөөнт үзэгдлийн хязгаар. Агуулгыг таслахгүй; богино мөр, зохиолоо дахин хянах шаардлагатай.')
    return d,m,film,rows,arts


def film_rows(c,pid,plan):
    expected={x['shot']:x for x in plan};out={}
    for r in c.execute('SELECT * FROM photo_story_film_shots WHERE project_id=? ORDER BY shot',(pid,)):
        if r['shot'] not in expected or r['binding']!=expected[r['shot']]['binding']:raise ValueError('Киноны эх өөрчлөгдсөн.')
        if r['state']=='COMPLETE':
            if not isinstance(r['video'],bytes) or engine.digest(r['video'])!=r['sha256']:raise ValueError('Киноны кадр өөрчлөгдсөн.')
        elif r['state'] not in ('RUNNING','FAILED') or r['video'] is not None or r['sha256'] is not None or r['reviewed']:raise ValueError('Киноны төлөв буруу.')
        out[r['shot']]=r
    if len({r['renderer_id'] for r in out.values()})>1:raise ValueError('Киноны локал модель солигдсон.')
    return out


def local_motion(image,prompt,frames,seed,output,settings):
    repo,python,weights,_=settings
    subprocess.run([str(python),str(repo/'generate.py'),'--task','ti2v-5B','--size','1280*704','--ckpt_dir',str(weights),
                    '--offload_model','True','--convert_model_dtype','--t5_cpu','--image',str(image),
                    '--prompt',prompt,'--frame_num',str(frames),'--base_seed',str(seed),'--save_file',str(output)],
                   cwd=repo,check=True,timeout=3600,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                   env={**{k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('API_KEY','TOKEN','SECRET','PASSWORD'))},'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_HUB_DISABLE_TELEMETRY':'1'})


def moving_clip(path):
    # Reject exactly/factually frozen reference videos. This cannot certify
    # natural body motion or lip sync; those still require a human review.
    raw=subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe','-f','mov','-i',str(path),
                        '-map','0:v:0','-an','-vf','scale=48:48,format=gray','-f','rawvideo','pipe:1'],
                       capture_output=True,check=True,timeout=60).stdout
    n=48*48
    if len(raw)<2*n or len(raw)%n or len(raw)>241*n:raise ValueError('Invalid motion sample')
    first=raw[:n]
    if max(sum(abs(a-b) for a,b in zip(first,raw[i:i+n]))/n for i in range(n,len(raw),n))<0.5:
        raise ValueError('Frozen clip; real motion required')


def render_shot(c,u,pid,i,body):
    d,m,_,plan,arts=shots(c,u,pid);check(m,body,('shot_binding','confirm_local_motion'))
    if not 1<=i<=len(plan) or body['shot_binding']!=plan[i-1]['binding'] or body['confirm_local_motion'] is not True:raise ValueError('Киноны үзэгдлийн баталгаа буруу.')
    r=plan[i-1];existing=film_rows(c,pid,plan)
    if i in existing or any(x['state']=='RUNNING' for x in existing.values()):raise ValueError('Үзэгдэл бэлэн эсвэл өмнөх inference тодорхойгүй.')
    settings=motion_config()
    if any(x['renderer_id']!=settings[3] for x in existing.values()):
        raise ValueError('Киноны локал inference хувилбар солигдсон.')
    c.execute("INSERT INTO photo_story_film_shots(project_id,shot,binding,state,renderer_id) VALUES (?,?,?,'RUNNING',?)",(pid,i,r['binding'],settings[3]));c.commit()
    try:
        with tempfile.TemporaryDirectory(prefix='cast-render-',dir=config.DATA) as temp:
            root=Path(temp);image=root/'reference.png';image.write_bytes(arts[r['page']]['data'])
            raw=root/'raw.mp4';out=root/'shot.mp4'
            # Only exact approved scene image and local visual direction.
            motion=(' Animate actual three-dimensional-looking character movement, not camera-only zoom. '
                    'Maintain reference identities, glasses, hair, clothes, ages and number of subjects. No extra character, no text. '
                    +('Show the visible action without anyone narrating.' if r['kind']=='VISUAL_ACTION' else 'Only the specified character speaks and gestures; other characters listen. Speaker: '+r['actor']+'. Words: '+r['spoken'])+
                    ' Scene action: '+r['action'])
            with engine.LOCK:
                import gc
                import providers
                providers._LOCAL_CACHE.clear();gc.collect()
                try:
                    import torch
                    if torch.cuda.is_available():torch.cuda.empty_cache()
                except ImportError:pass
                local_motion(image,motion,r['generate_frames'],int(r['binding'][:8],16),raw,settings)
            if not raw.is_file() or raw.is_symlink() or not 0<raw.stat().st_size<=MAX_CLIP:raise ValueError('Invalid generated clip')
            v=stream(probe(raw,True),'video')
            if v.get('avg_frame_rate')!='24/1' or not all(1<=int(v[k])<=4096 for k in ('width','height')) or not r['frames']<=int(v.get('nb_read_frames','0'))<=r['generate_frames']:raise ValueError('Motion duration mismatch')
            ffmpeg('-protocol_whitelist','file,pipe','-f','mov','-i',raw,'-map','0:v:0','-an','-sn','-dn','-vf',
                   'scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1',
                   '-frames:v',r['frames'],'-map_metadata','-1','-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p',out)
            if int(stream(probe(out,True),'video')['nb_read_frames'])!=r['frames'] or not 0<out.stat().st_size<=MAX_CLIP:raise ValueError('Shot incomplete')
            moving_clip(out)
            data=out.read_bytes()
            if sum(len(x['video']) for x in existing.values() if x['video'] is not None)+len(data)>MAX_FILM_BYTES:
                raise ValueError('Киноны нийт хэмжээ хязгаараас хэтэрсэн.')
    except Exception:
        c.execute("UPDATE photo_story_film_shots SET state='FAILED' WHERE project_id=? AND shot=? AND binding=? AND state='RUNNING'",(pid,i,r['binding']))
        c.commit()
        raise ValueError('Локал хөдөлгөөнт дүрслэл бүтэлгүй. Шалгаад энэ үзэгдлийг гараар дахин үүсгэж болно.') from None
    c.execute("UPDATE photo_story_film_shots SET state='COMPLETE',video=?,sha256=? WHERE project_id=? AND shot=? AND binding=? AND state='RUNNING'",
              (data,engine.digest(data),pid,i,r['binding']))
    return view(c,u,pid)


def review_shot(c,u,pid,i,body):
    _,m,_,plan,_=shots(c,u,pid);check(m,body,('sha256','action_match','identity_match','speaker_match','safe'))
    r=film_rows(c,pid,plan).get(i)
    if not r or r['state']!='COMPLETE' or body['sha256']!=r['sha256'] or any(body[x] is not True for x in ('action_match','identity_match','speaker_match','safe')):
        raise ValueError('Үзэгдлийн үйлдэл, дүр, яригч, аюулгүй байдлыг шалгана уу.')
    c.execute('UPDATE photo_story_film_shots SET reviewed=1 WHERE project_id=? AND shot=?',(pid,i))
    return view(c,u,pid)


def shot_video(c,u,pid,i):
    _,_,film,plan,_=shots(c,u,pid);r=film_rows(c,pid,plan).get(i)
    if not r or r['state']!='COMPLETE':raise ValueError('Үзэгдэл бэлэн биш.')
    # Review actual synchronized audio and picture, not silent clips only.
    shot=plan[i-1];start=shot['start_frame']*FRAME_SAMPLES*2;length=shot['frames']*FRAME_SAMPLES*2
    pcm=film[start:start+length].ljust(length,b'\0')
    with tempfile.TemporaryDirectory(prefix='cast-render-',dir=config.DATA) as temp:
        root=Path(temp);video=root/'picture.mp4';audio=root/'sound.wav';out=root/'preview.mp4'
        video.write_bytes(r['video']);audio.write_bytes(wav_bytes(pcm))
        ffmpeg('-protocol_whitelist','file,pipe','-f','mov','-i',video,'-i',audio,'-map','0:v:0','-map','1:a:0',
               '-c:v','copy','-c:a','aac','-map_metadata','-1','-movflags','+faststart',out)
        if not 0<out.stat().st_size<=MAX_CLIP:raise ValueError('Үзэгдлийн урьдчилсан файл томдсон.')
        return out.read_bytes()


def reset_shot(c,u,pid,i,body):
    _,m,_,plan,_=shots(c,u,pid);check(m,body,('sha256',))
    r=film_rows(c,pid,plan).get(i)
    if not r or r['state'] not in ('COMPLETE','FAILED') or r['sha256']!=body['sha256']:raise ValueError('Зөвхөн дууссан эсвэл баттай бүтэлгүйтсэн үзэгдлийг дахин үүсгэнэ.')
    c.execute('DELETE FROM photo_story_movie WHERE project_id=?',(pid,))
    c.execute('DELETE FROM photo_story_film_shots WHERE project_id=? AND shot=?',(pid,i))
    return view(c,u,pid)


def movie_inputs(c,u,pid):
    _,m,pcm,plan,_=shots(c,u,pid);rs=film_rows(c,pid,plan)
    if set(rs)!={x['shot'] for x in plan} or any(x['state']!='COMPLETE' or x['reviewed']!=1 for x in rs.values()):
        raise ValueError('Бүх хөдөлгөөнт үзэгдлийг батлаагүй.')
    if sum(len(r['video']) for r in rs.values())>MAX_FILM_BYTES:raise ValueError('Киноны хэмжээ хязгаараас хэтэрсэн.')
    b=pc.hash_json({'policy':'PRIVATE_PHOTO_FILM_V1','media':m['binding'],'film_audio_sha256':engine.digest(pcm),
                    'shots':[{'binding':p['binding'],'sha256':rs[p['shot']]['sha256'],'renderer':rs[p['shot']]['renderer_id']} for p in plan]})
    return m,pcm,plan,rs,b


def movie_record(c,u,pid):
    m,_,_,_,b=movie_inputs(c,u,pid)
    r=c.execute('SELECT * FROM photo_story_movie WHERE project_id=?',(pid,)).fetchone()
    if not r or r['binding']!=b or engine.digest(r['video'])!=r['sha256']:raise ValueError('Бүтэн кино угсрах эсвэл дахин батлах шаардлагатай.')
    return m,r


def assemble_movie(c,u,pid,body):
    m,pcm,plan,rs,b=movie_inputs(c,u,pid);check(m,body,('confirm_assemble',))
    if body['confirm_assemble'] is not True:raise ValueError('Бүтэн кино угсрахыг батална уу.')
    if c.execute('SELECT 1 FROM photo_story_movie WHERE project_id=?',(pid,)).fetchone():
        movie_record(c,u,pid);return view(c,u,pid)
    with tempfile.TemporaryDirectory(prefix='cast-render-',dir=config.DATA) as temp:
        root=Path(temp);names=[]
        for i,r in rs.items():
            name=f'shot-{i:04}.mp4';(root/name).write_bytes(r['video']);names.append(name)
        playlist=root/'list.txt';playlist.write_text(''.join("file '"+n+"'\n" for n in names),encoding='ascii')
        audio=root/'dialogue.wav';audio.write_bytes(wav_bytes(pcm))
        out=root/'film.mp4'
        ffmpeg('-protocol_whitelist','file,pipe','-f','concat','-safe','1','-i',playlist,'-i',audio,
               '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-map_metadata','-1','-movflags','+faststart',out)
        info=probe(out,True);v=stream(info,'video');a=stream(info,'audio')
        if (int(v['nb_read_frames'])!=sum(x['frames'] for x in plan) or abs(float(v['duration'])-float(a['duration']))>0.05
            or abs(float(a['duration'])-len(pcm)/2/RATE)>0.05 or not 0<out.stat().st_size<=MAX_FILM_BYTES):
            raise ValueError('Киноны бүтэн үргэлжлэх хугацаа, дуу дүрсний синк буруу.')
        data=out.read_bytes()
    c.execute('INSERT INTO photo_story_movie(project_id,binding,video,sha256) VALUES (?,?,?,?)',(pid,b,data,engine.digest(data)))
    return view(c,u,pid)


def movie(c,u,pid,*,preview=False):
    _,r=movie_record(c,u,pid)
    if not preview and r['approved']!=1:raise ValueError('Бүтэн киноны санаа, шалтгаан, төгсгөлийг үзэж батална уу.')
    return r['video']


def approve_movie(c,u,pid,body):
    m,r=movie_record(c,u,pid);checks=('idea_complete','cause_clear','ending_complete','visual_continuity','voices_correct','safe')
    check(m,body,('sha256',*checks))
    if body['sha256']!=r['sha256'] or any(body[k] is not True for k in checks):raise ValueError('Бүтэн киноны агуулга, харилцан яриа, төгсгөлийг батлаагүй.')
    c.execute('UPDATE photo_story_movie SET approved=1 WHERE project_id=?',(pid,))
    return view(c,u,pid)


def view(c,u,pid):
    d=ps.approved_record(c,u,pid)
    if not c.execute('SELECT 1 FROM photo_story_media WHERE project_id=?',(pid,)).fetchone():
        return {'status':'NOT_CONFIGURED','roles':roles(d)}
    d,m=record(c,u,pid);ls=lines(m);rs=voice_rows(c,pid,m)
    audio_ready=bool(m['approved'] and m['consent'] and set(rs)==set(ls) and all(r['state']=='COMPLETE' and r['reviewed']==1 for r in rs.values()))
    result={'status':'CONFIGURED','roles':roles(d),'binding':m['binding'],'contract':m['contract'],'approved':bool(m['approved'] and m['consent']),
            'characters':sum(len(l['spoken']) for l in ls.values()),'audition_lines':sorted(first(m)),'auditions_ready':auditions_ready(m,rs),
            'lines':[{'line':r['line'],'state':r['state'],'sha256':r['sha256'],'reviewed':bool(r['reviewed'])} for r in rs.values()],
            'audio_ready':audio_ready,'shots':[],'movie_ready':False,'movie_assemble_ready':False,'movie_preview_sha256':None,'film_blocker':None,'lip_sync_verified':False}
    if audio_ready:
        try:
            _,_,_,plan,_=shots(c,u,pid);vs=film_rows(c,pid,plan)
            result['shots']=[{**p,'state':vs[p['shot']]['state'] if p['shot'] in vs else 'PENDING',
                'sha256':vs[p['shot']]['sha256'] if p['shot'] in vs else None,'reviewed':bool(vs[p['shot']]['reviewed']) if p['shot'] in vs else False} for p in plan]
            result['movie_assemble_ready']=set(vs)=={p['shot'] for p in plan} and all(r['state']=='COMPLETE' and r['reviewed']==1 for r in vs.values())
            if result['movie_assemble_ready'] and c.execute('SELECT 1 FROM photo_story_movie WHERE project_id=?',(pid,)).fetchone():
                _,final=movie_record(c,u,pid);result['movie_preview_sha256']=final['sha256'];result['movie_ready']=bool(final['approved'])
        except ValueError as exc:result['film_blocker']=str(exc)
    return result
