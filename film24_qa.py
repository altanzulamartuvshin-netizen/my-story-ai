"""Measure draft line boundaries in decoded audio. Never infer human approval."""
from array import array
import json
import math
from pathlib import Path
import subprocess
import sys
from film24_dialogue import assemble, FPS, STEP


def inspect(root):
    plan=json.loads((root/'plan.json').read_bytes())
    lines=json.loads((root/'draft_lines.json').read_bytes())
    frames,pcm,receipt=assemble(plan,lines,root/'voices')
    samples=array('h',pcm)
    if sys.byteorder!='little':
        samples.byteswap()
    rows=[]
    for slot in receipt['lines']:
        start=slot['start']
        audible=[]
        open_mouth=[]
        for i in range(start,start+slot['frames']):
            energy=math.sqrt(sum(x*x for x in samples[i*STEP:(i+1)*STEP])/STEP)
            if energy>=32768*10**(-42/20):
                audible.append(i)
            if frames[i]['viseme'] not in ('A','X'):
                open_mouth.append(i)
        if not audible or not open_mouth:
            raise ValueError('unmeasurable line %d'%slot['line'])
        begin=(open_mouth[0]-audible[0])*1000/FPS
        end=(open_mouth[-1]-audible[-1])*1000/FPS
        rows.append(dict(line=slot['line'],role=slot['role'],start_ms=round(begin,2),
                         end_ms=round(end,2),check=max(abs(begin),abs(end))>80))
    return dict(metric='first and last visible opening minus -42 dBFS RMS boundary',
                step_ms=round(1000/FPS,3),lines=rows,release_allowed=False,
                needs_human_review=True)


def delivery(movie,expected):
    """Check timing and stream properties. ffmpeg must also decode the entire file."""
    raw=subprocess.check_output(['ffprobe','-v','error','-of','json','-show_streams',str(movie)])
    streams=json.loads(raw)['streams']
    v,a=streams[:2]
    if (v['codec_name'],v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']))!=(
            'h264',1920,1080,'24/1',expected):
        raise ValueError('video delivery')
    if (a['codec_name'],int(a['sample_rate']),int(a['channels']))!=('aac',48000,2):
        raise ValueError('audio delivery')
    if any(abs(float(x['start_time']))>.02 or abs(float(x['duration'])-expected/FPS)>.025 for x in [a,v]):
        raise ValueError('stream offset')
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(movie),'-map','0:v:0',
                    '-map','0:a:0','-f','null','-'],check=True)
    return dict(fps=FPS,frames=expected,decode='complete',audio_rate=48000)


if __name__=='__main__':
    base=Path(sys.argv[1])
    result=inspect(base)
    if len(sys.argv)==3:
        n=sum(s['frames'] for s in json.loads((base/'plan.json').read_bytes())['shots'])
        result['delivery']=delivery(Path(sys.argv[2]),n)
    print(json.dumps(result,ensure_ascii=False))
