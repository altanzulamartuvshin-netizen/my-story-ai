"""Private 24 fps preview mux. Refuse mismatched renders, input changes and overwrites."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from film24_dialogue import assemble


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root, verified):
    plan=json.loads((root/'plan.json').read_bytes())
    lines=json.loads((root/'draft_lines.json').read_bytes())
    motion,pcm,report=assemble(plan,lines,root/'voices')
    receipt=json.loads((root/'draft24_receipt.json').read_bytes())
    if json.loads((verified/'receipt.json').read_bytes())!=report:
        raise ValueError('voice inputs changed')
    if any(receipt.get(k)!=v for k,v in report.items()) or receipt['plan_sha256']!=sha(root/'plan.json'):
        raise ValueError('draft changed since render')
    trace=json.loads((root/'trace.json').read_bytes())
    if trace['mode']!='DRAFT_24FPS_PHONETIC' or len(trace['frames'])!=len(motion):
        raise ValueError('wrong trace')
    if (root/'frames').is_symlink():
        raise ValueError('unsafe frames path')
    for i,(expected,row) in enumerate(zip(motion,trace['frames'])):
        if row['frame']!=i or any(row[k]!=v for k,v in expected.items()):
            raise ValueError('speaker or cue mismatch at frame %s'%i)
        img=root/'frames'/('%05d.png'%i)
        if img.is_symlink() or not img.is_file():
            raise ValueError('missing frame')
        with img.open('rb') as f:
            hdr=f.read(24)
        if hdr[:8]!=b'\x89PNG\r\n\x1a\n' or hdr[16:24]!=bytes.fromhex('0000078000000438'):
            raise ValueError('frame must be 1920x1080 PNG')
    if (root/'mix.f32').stat().st_size!=len(motion)*2000*8:
        raise ValueError('invalid stereo mix duration')
    mix=json.loads((root/'mix.json').read_bytes())
    if mix!={'pcm':report['pcm_sha256'],'mix':sha(root/'mix.f32'),'sub':sha(root/'mn.ass')}:
        raise ValueError('unbound mix')
    return report


def export(root,verified,output):
    report=verify(root,verified)
    if output.exists() or output.is_symlink() or output.suffix.lower()!='.mp4':
        raise ValueError('use a new mp4 destination')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        dst=Path(tmp)/'draft.mp4'
        seconds=report['frames']/24
        subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-framerate','24',
            '-i',str(root/'frames'/'%05d.png'),'-f','f32le','-ar','48000','-ac','2','-i',str(root/'mix.f32'),
            '-i',str(root/'mn.ass'),'-map','0:v','-map','1:a','-map','2:s','-t',str(seconds),
            '-vf',f'fade=t=in:d=0.3,fade=t=out:st={seconds-.45}:d=0.45,scale=out_color_matrix=bt709,format=yuv420p',
            '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
            '-c:v','libx264','-preset','fast','-crf','15','-threads','6','-c:a','aac','-ar','48000',
            '-b:a','192k','-c:s','mov_text','-metadata:s:s:0','language=mon','-metadata:s:a:0','language=mon',
            '-movflags','+faststart',str(dst)],check=True)
        info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(dst)]))
        v,a,s=info['streams']
        if (v['codec_name'],v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']))!=(
                'h264',1920,1080,'24/1',report['frames']):
            raise ValueError('video delivery')
        if a['codec_name']!='aac' or int(a['sample_rate'])!=48000 or abs(float(a['duration'])-seconds)>.025 or s['codec_name']!='mov_text':
            raise ValueError('audio or subtitle delivery')
        os.link(dst,output)
    return report


if __name__=='__main__':
    args=argparse.ArgumentParser()
    for key in ('root','verified','output'):
        args.add_argument(key,type=Path)
    opt=args.parse_args()
    print(export(opt.root,opt.verified,opt.output)['frames'])
