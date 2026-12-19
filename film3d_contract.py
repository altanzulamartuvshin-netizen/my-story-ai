"""Local 3-D previsualization contract. No network, voice guessing or release."""
import hashlib
import json
import math
import re
import wave
from array import array
from pathlib import Path

FPS = 8
SIZE = (640, 360)
ROLES = ('girl', 'mother', 'rabbit')
ACTIONS = ('intro','want','wrong','confused','rabbit_arrives','guess','hug_rabbit',
           'breathe_ask','handoff','walk','wait_play','bedtime','hug_mother','ending')
EXPRESSIONS = ('happy', 'upset', 'confused', 'calm')
def digest(data): return hashlib.sha256(data).hexdigest()
def canonical(data): return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',',':'))+'\n').encode()
def require(ok, message):
    if not ok: raise ValueError(message)
def local_bytes(path, maximum):
    p=Path(path)
    require(not p.is_symlink() and p.is_file() and 0 < p.stat().st_size <= maximum, 'Invalid local file')
    data=p.read_bytes()
    require(0 < len(data) <= maximum, 'Invalid file length')
    return data

def validate(plan):
    require(isinstance(plan,dict) and set(plan)=={'schema','mode','local_only','release_allowed','reference_reviewed','cast','shots','dialogue_sha256'}, 'Invalid plan keys')
    require(plan['schema']==1 and plan['mode']=='PROCEDURAL_3D_PREVIS' and plan['local_only'] is True and plan['release_allowed'] is False, 'Preview only')
    require(type(plan['reference_reviewed']) is bool, 'Reference status required')
    cast=plan['cast']
    require(isinstance(cast,dict) and set(cast)==set(ROLES), 'Explicit three-role cast required')
    for role, profile in cast.items():
        require(isinstance(profile,dict) and set(profile)=={'profile','reference_status'},'Explicit profile required')
        require(profile['profile']==role+'_stylized_v1', 'Unsupported profile')
        require(profile['reference_status'] in ('synthetic','user_reviewed_art','unverified_reference'), 'Reference status')
    require(not plan['reference_reviewed'] or all(cast[r]['reference_status']=='user_reviewed_art' for r in ('girl','mother')), 'Human reference review incomplete')
    shots=plan['shots']
    require(isinstance(shots,list) and 1 <= len(shots) <= 20, 'Invalid shot count')
    lines=[];frames=0
    for i, shot in enumerate(shots):
        require(isinstance(shot,dict) and set(shot)=={'id','action','frames','lines','caption'}, 'Invalid shot')
        require(shot['id']==i+1 and shot['action'] in ACTIONS,'Invalid shot order/action')
        n=shot['frames']; require(type(n) is int and FPS*2 <= n <= FPS*30,'Invalid shot duration')
        require(isinstance(shot['caption'],str) and len(shot['caption'])<=240,'Caption')
        require(isinstance(shot['lines'],list) and len(shot['lines'])<=6,'Invalid shot lines')
        last=0
        for line in shot['lines']:
            require(isinstance(line,dict) and set(line)=={'id','role','text','start','end'},'Invalid line')
            require(line['id']==len(lines)+1 and line['role'] in ROLES,'Unknown actor or line order')
            require(isinstance(line['text'],str) and 0<len(line['text'])<=350,'Line text invalid')
            st,en=line['start'],line['end']
            require(type(st) is int and type(en) is int and last<=st<en<=n,'Overlapping or out-of-range lines')
            last=en;lines.append({'id':line['id'],'role':line['role'],'text':line['text']})
        frames+=n
    require(0<frames<=FPS*360,'Preview frame budget exceeded')
    require(plan['dialogue_sha256']==digest(canonical(lines)), 'Dialogue changed')
    return {'frames':frames,'lines':len(lines),'shots':len(shots),'release_allowed':False,
            'identity_verified':False,'reference_reviewed':plan['reference_reviewed']}

def bind_dialogue(plan, source):
    """Bind to separately supplied manuscript/approved dialogue, not self-asserted count."""
    validate(plan)
    actual=[{k:l[k] for k in ('id','role','text')} for shot in plan['shots'] for l in shot['lines']]
    require(isinstance(source,list) and actual==source, 'Approved dialogue omitted, changed or reordered')
    return digest(canonical(source))

def pcm_envelope(path, fps=FPS):
    """Actual PCM-energy synchrony, not language or phoneme alignment."""
    require(type(fps) is int and 1<=fps<=60, 'Invalid fps')
    local_bytes(path, 10_000_000)
    with wave.open(str(path),'rb') as wav:
        rate=wav.getframerate(); channels=wav.getnchannels(); count=wav.getnframes()
        require(wav.getsampwidth()==2 and channels==1 and 8000<=rate<=48000 and 0<count<=rate*60,'Expected mono 16-bit PCM WAV')
        samples=array('h',wav.readframes(count))
    require(len(samples)==count, 'Truncated PCM')
    import sys
    if sys.byteorder!='little': samples.byteswap()
    values=[]
    for i in range(math.ceil(count/rate*fps)):
        window=samples[int(i*rate/fps):int((i+1)*rate/fps)]
        values.append(math.sqrt(sum(x*x for x in window)/max(1,len(window))))
    peak=max(values);require(peak>100, 'Silent audio')
    return [round(min(1,max(0,(v/peak-.07)/.72)),4) for v in values]

def speech_at(shot, frame):
    """Silent rehearsal uses pacing guides, never misrepresented as recorded audio."""
    for line in shot['lines']:
        if line['start']<=frame<line['end']:
            return line['role'], .18+.60*abs(math.sin((frame-line['start'])*1.91))
    return None, 0

# Explicit timed mouth shapes are accepted only when bound to the exact WAV.
# These are control poses, not an automatic Mongolian speech recognizer.
VISEME_SHAPES={'X':(0.0,.045,.012),'A':(.12,.045,.012),'B':(.28,.056,.022),
    'C':(.50,.066,.035),'D':(.90,.062,.061),'E':(.65,.035,.050),
    'F':(.55,.025,.037),'G':(.35,.070,.020),'H':(.75,.050,.048)}
def viseme_frames(spec, wav, frame_count):
    require(isinstance(spec,dict) and set(spec)=={'schema','method','audio_sha256','mouthCues'},'Invalid viseme spec')
    require(spec['schema']==1 and spec['method'] in ('manual','phonetic','qa_fixture'),'Unknown viseme source')
    require(spec['audio_sha256']==digest(local_bytes(wav,10_000_000)),'Viseme/audio hash mismatch')
    with wave.open(str(wav),'rb') as w: duration=w.getnframes()/w.getframerate()
    require(frame_count==math.ceil(duration*FPS),'Viseme video duration mismatch')
    cues=spec['mouthCues'];require(isinstance(cues,list) and 0<len(cues)<=500,'Invalid viseme count')
    prev=0;valid=[]
    for q in cues:
        require(isinstance(q,dict) and set(q)=={'start','end','value'},'Invalid mouth cue')
        a,b,v=q['start'],q['end'],q['value']
        require(type(a) in (float,int) and type(b) in (float,int) and math.isfinite(a) and math.isfinite(b) and 0<=prev<=a<b<=duration+.015,'Overlapping or out-of-range viseme')
        require(isinstance(v,str) and v in VISEME_SHAPES,'Unknown mouth shape')
        valid.append((a,b,v));prev=b
    result=[]
    for i in range(frame_count):
        t=(i+.5)/FPS
        result.append(next((v for a,b,v in valid if a<=t<b),'X'))
    require(len(set(result)-{'X'})>=2,'Need two visible speech shapes')
    return result
