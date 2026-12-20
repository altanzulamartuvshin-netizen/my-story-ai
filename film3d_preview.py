"""Local-only immutable film previsualization packaging; never releases customer media."""
import argparse
import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
import film3d_contract as c

MAX_VIDEO=64*1024*1024
def run(cmd, timeout=300):
    return subprocess.run(cmd,check=True,capture_output=True,timeout=timeout).stdout
def write_new(path, payload):
    with path.open('xb') as f: f.write(payload)
def stamp(seconds):
    cs=round(seconds*100)
    return f'{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}'
def ass_text(txt):
    return txt.replace('\\','／').replace('{','（').replace('}','）').replace('\r',' ').replace('\n',' ')
def subtitles(plan):
    header='''[Script Info]
ScriptType: v4.00+
PlayResX: 640
PlayResY: 360
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,17,&H00FFFFFF,&H00FFFFFF,&H003F323A,&H80544249,0,0,0,0,100,100,0,0,3,2,0,2,23,23,18,1
Style: Title,DejaVu Sans,21,&H00FFFFFF,&H00FFFFFF,&H003F323A,&H90544249,-1,0,0,0,100,100,0,0,3,3,0,8,24,24,14,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    time=0; rows=[]
    names={'girl':'Охин','mother':'Ээж','rabbit':'Туулай'}
    for shot in plan['shots']:
        for line in shot['lines']:
            rows.append(f"Dialogue: 0,{stamp((time+line['start'])/c.FPS)},{stamp((time+line['end'])/c.FPS)},Default,,0,0,0,,{names[line['role']]}: {ass_text(line['text'])}")
        if shot['caption']:
            rows.append(f"Dialogue: 0,{stamp(time/c.FPS)},{stamp((time+shot['frames'])/c.FPS)},Title,,0,0,0,,{ass_text(shot['caption'])}")
        time+=shot['frames']
    return (header+'\n'.join(rows)+'\n').encode()
def load_plan(root):
    c.require(not root.is_symlink() and root.is_dir(), 'Local work directory required')
    raw=c.local_bytes(root/'plan.json',100_000)
    plan=json.loads(raw);return raw, plan, c.validate(plan)
def package(root, *, audition=False, reviewed=None):
    root=Path(root).absolute()
    c.require(not root.is_symlink(), 'Local work directory required')
    full_path=root/'reviewed_voice'
    full_requested=reviewed is not None
    c.require(not (audition and full_requested), 'Audition cannot be combined with full reviewed audio')
    c.require(full_requested or not (full_path.exists() or full_path.is_symlink()),
              'Full audio requires its currently approved voice job; cannot downgrade to silent preview')
    raw,plan,info=load_plan(root)
    c.require(not (root/'preview').exists() and not (root/'preview').is_symlink(), 'Preview immutable')
    frame_root=root/'frames';c.require(frame_root.is_dir() and not frame_root.is_symlink(),'Missing frames')
    trace=json.loads(c.local_bytes(root/'trace.json',3_000_000))
    frames=trace['frames'];expected=info['frames']
    c.require(len(frames)==expected and len(list(frame_root.glob('*.png')))==expected,'Incomplete render')
    for i,p in enumerate(frames):
        c.require(p['frame']==i and all(k in p for k in ('girl_position','mother_position','rabbit_position','mouth_energy')), 'Missing actor trace')
        c.local_bytes(frame_root/f'{i:05d}.png',3_000_000)
    counts={}
    for p in frames: counts[p['shot']]=counts.get(p['shot'],0)+1
    c.require(counts=={s['id']:s['frames'] for s in plan['shots']}, 'Shot coverage mismatch')
    wav=None
    full_audio=None
    staged_timing=None
    source_hash=None
    if not audition:
        approved=json.loads(c.local_bytes(root/'approved_dialogue.json',100_000))
        source_hash=c.bind_dialogue(plan,approved)
    if audition:
        c.require(len(plan['shots'])==len(plan['shots'][0]['lines'])==1 and trace['mode'] in ('AUDIO_ENVELOPE_AUDITION','TIMED_VISEME_AUDITION'),'Single voice audition only')
        wav=root/'audition.wav';env=c.pcm_envelope(wav)
        c.require(len(env)==expected, 'PCM/animation duration mismatch')
        if trace['mode']=='TIMED_VISEME_AUDITION':
            spec=json.loads(c.local_bytes(root/'visemes.json',100_000))
            shapes=c.viseme_frames(spec,wav,expected)
            c.require(all(p.get('viseme')==v and abs(p['mouth_energy']-c.VISEME_SHAPES[v][0])<.0002 for p,v in zip(frames,shapes)), 'Viseme/animation timing mismatch')
        else:
            c.require(not (root/'visemes.json').exists() and all(abs(p['mouth_energy']-v)<.0002 for p,v in zip(frames,env)), 'PCM/animation timing mismatch')
        c.require(all(p['speaker']==plan['shots'][0]['lines'][0]['role'] for p in frames), 'Actor mismatch')
    elif full_requested:
        c.require(trace['mode']==c.FULL_V5_AUDIO_MODE and not (root/'envelope.json').exists()
                  and not (root/'visemes.json').exists(), 'Reviewed full-audio render trace required')
        c.require(isinstance(reviewed,dict) and set(reviewed)=={'order','voice_job','role_map','cues'},
                  'Current approved voice job, roles and cues required')
        staged_timing,full_audio=c.load_full_audio(root,plan)
        from film3d_full_audio import compile_timeline
        rebuilt_timing,rebuilt_wav=compile_timeline(plan,approved,**reviewed)
        c.require(staged_timing==rebuilt_timing and full_audio==rebuilt_wav,
                  'Staged audio or timing differs from the currently approved utterances')
        shot_order=(shot['id'] for shot in plan['shots'] for _ in range(shot['frames']))
        c.require(all(p['shot']==shot_id and p.get('speaker')==v['speaker'] and p.get('viseme')==v['viseme']
                  and abs(p['mouth_energy']-c.VISEME_SHAPES[v['viseme']][0])<.0002
                  for p,v,shot_id in zip(frames,staged_timing['frames'],shot_order)),
                  'Reviewed voice/animation timing mismatch')
    else:
        c.require(trace['mode']=='SILENT_PACING_PREVIS' and not (root/'envelope.json').exists(),'Silent preview expected')
        offset=0
        for shot in plan['shots']:
            for i in range(shot['frames']):
                person,energy=c.speech_at(shot,i)
                p=frames[offset+i]
                c.require(p['speaker']==person and abs(p['mouth_energy']-energy)<.0002,'Dialogue/animation timing mismatch')
            offset+=shot['frames']
    with tempfile.TemporaryDirectory(dir=root,prefix='.pack-') as stage:
        d=Path(stage);video=d/'motion.mp4'
        ff=['ffmpeg','-nostdin','-v','error','-n','-framerate',str(c.FPS),'-i',str(frame_root/'%05d.png')]
        audio_present=audition or full_requested
        if full_requested:
            wav=d/'verified_full_audio.wav'
            write_new(wav,full_audio)
        if audio_present:
            ff+=['-i',str(wav),'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','128k']
        if audition:
            ff+=['-vf','fps=24']
        else:
            write_new(d/'subtitles.ass',subtitles(plan))
            # No shell interpolation, controlled path (path is not part of filter script).
            ff+=['-vf','subtitles=subtitles.ass,fps=24']
        if not audio_present: ff+=['-an']
        ff+=['-pix_fmt','yuv420p','-c:v','libx264','-crf','20','-threads','2','-movflags','+faststart',str(video)]
        subprocess.run(ff,check=True,capture_output=True,cwd=d,timeout=600)
        meta=json.loads(run(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_name,codec_type,width,height,nb_read_frames,duration:format=duration','-of','json',str(video)],timeout=120))
        streams=meta['streams'];vv=[s for s in streams if s['codec_type']=='video'];aa=[s for s in streams if s['codec_type']=='audio']
        c.require(len(vv)==1 and len(aa)==int(audio_present) and vv[0]['codec_name']=='h264' and (vv[0]['width'],vv[0]['height'])==c.SIZE,'Invalid output streams')
        c.require(int(vv[0]['nb_read_frames'])==expected*3 and abs(float(vv[0]['duration'])-expected/c.FPS)<.06,'Invalid frame count/duration')
        if audio_present: c.require(aa[0]['codec_name']=='aac' and abs(float(aa[0]['duration'])-expected/c.FPS)<1/c.FPS+.05,'Audio/video duration mismatch')
        payload=c.local_bytes(video,MAX_VIDEO)
        report={'schema':1,'mode':trace['mode'],'state':'LOCAL_PREVIEW_NOT_RELEASED','plan_sha256':c.digest(raw),
            'dialogue_sha256':plan['dialogue_sha256'],'source_dialogue_sha256':source_hash,'coverage':info,'renderer':trace['renderer'],'video_frames':expected*3,
            'unique_render_frames':expected,'render_fps':c.FPS,'delivery_fps':24,'duration_s':expected/c.FPS,
            'video_sha256':c.digest(payload),'video_bytes':len(payload),'audio_present':audio_present,
            'audio_sha256':c.digest(wav.read_bytes()) if audio_present else None,
            'sync_method':'REVIEWED_AUDIO_TIMED_VISEMES_NOT_LANGUAGE_VERIFIED' if full_requested else 'EXTERNAL_TIMED_VISEMES_NOT_LANGUAGE_VERIFIED' if trace['mode']=='TIMED_VISEME_AUDITION' else 'PCM_ENERGY_ONLY_NOT_PHONEME' if audition else 'SILENT_PACING_ONLY',
            'photo_to_mesh':False,'identity_verified':False,'voice_approved':False,'release_allowed':False,'paid_calls':0}
        if full_requested:
            # Evidence only: this preview never casts an approval decision or enables release.
            report['reviewed_voice_binding_sha256']=staged_timing['voice_binding_sha256']
            report['reviewed_voice_timing_sha256']=c.digest(c.canonical(staged_timing))
        dest=root/'preview';pending=d/'preview';pending.mkdir(mode=0o700)
        shutil.move(video,pending/'motion.mp4');write_new(pending/'report.json',c.canonical(report))
        pending.rename(dest)
    return report

def preview(root):
    root=Path(root)
    c.require(not root.is_symlink() and root.is_dir() and not (root/'preview').is_symlink(),'Invalid preview')
    data=c.local_bytes(root/'preview'/'report.json',16_000)
    report=json.loads(data)
    c.require(report.get('state')=='LOCAL_PREVIEW_NOT_RELEASED' and report.get('release_allowed') is False and report.get('identity_verified') is False, 'Release forbidden')
    video=c.local_bytes(root/'preview'/'motion.mp4',MAX_VIDEO)
    c.require(c.digest(video)==report.get('video_sha256') and len(video)==report.get('video_bytes'),'Preview bytes changed')
    return report,video

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root',type=Path);ap.add_argument('--audition',action='store_true')
    ap.add_argument('--private-local-only',required=True,action='store_true')
    ap.add_argument('--reviewed-order',type=Path);ap.add_argument('--voice-job',type=Path)
    ap.add_argument('--role-map',type=Path);ap.add_argument('--cue-map',type=Path)
    a=ap.parse_args()
    files=(a.reviewed_order,a.voice_job,a.role_map,a.cue_map)
    reviewed=None
    if any(files):
        if not all(files) or a.audition: ap.error('Full reviewed audio requires all four flags without --audition')
        from film3d_full_audio import load_json
        reviewed={'order':load_json(a.reviewed_order),'voice_job':a.voice_job,
                  'role_map':load_json(a.role_map),'cues':load_json(a.cue_map)}
    print(json.dumps(package(a.root,audition=a.audition,reviewed=reviewed),ensure_ascii=False))
