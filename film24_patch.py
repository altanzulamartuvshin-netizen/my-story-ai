"""Insert selected native 24 fps draft shots into a verified private MP4.

The receipt must come from the original private source, with the trusted
base movie digest and plan digest recorded before the renderer is changed.
The movie retains its audio and subtitles. No network or release action.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from film24_dialogue import assemble
from film24_qa import delivery
from film24_timing import check_pair
from film24_export import sha


def read(path):
    return json.loads(path.read_bytes())


def spans(plan, ids):
    if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids):
        raise ValueError('empty or invalid shot selection')
    if ids!=sorted(set(ids)) or ids[0]<1 or ids[-1]>len(plan['shots']):
        raise ValueError('unknown or unordered selection')
    offsets=[]
    offset=0
    for index,shot in enumerate(plan['shots'],1):
        if shot['id']!=index or type(shot['frames'])!=int or shot['frames']<1:
            raise ValueError('bad scene')
        stop=offset+shot['frames']
        if index in ids:
            offsets.append((index,offset,stop))
        offset=stop
    return offsets


def verify(root, base, trusted, script):
    if base.is_symlink() or sha(base)!=trusted['movie_sha256']:
        raise ValueError('base movie differs')
    plan=read(root/'plan.json')
    motion,_,report=assemble(plan,read(root/'draft_lines.json'),root/'voices')
    if sha(root/'plan.json')!=trusted['plan_sha256'] or report!=trusted['receipt']:
        raise ValueError('base plan or voice changed')
    state=read(root/'draft24_receipt.json')
    selected=spans(plan,state['shots'])
    expected=dict(report,mode='DRAFT_24FPS_PATCH',shots=state['shots'],
                  renderer_sha256=sha(script),plan_sha256=trusted['plan_sha256'],
                  blender=state['blender'])
    trace=read(root/'trace.json')
    if state!=expected or trace['mode']!=expected['mode'] or trace['renderer']!=state['blender']:
        raise ValueError('wrong patch renderer or state')
    if (root/'frames').is_symlink():
        raise ValueError('unsafe directory')
    rows=iter(trace['frames'])
    for shot,start,stop in selected:
        for frame in range(start,stop):
            row=next(rows,None)
            if not row or row['frame']!=frame or row['shot']!=shot or any(
                    row[k]!=v for k,v in motion[frame].items()):
                raise ValueError('motion changed or missing')
            if not 0<=row['headroom_px']<1080:
                raise ValueError('hair outside frame')
            path=root/'frames'/('%05d.png'%frame)
            if not path.is_file() or path.is_symlink():
                raise ValueError('missing frame')
            with path.open('rb') as f:
                head=f.read(24)
            if head[:8]!=bytes.fromhex('89504e470d0a1a0a') or head[16:]!=bytes.fromhex('0000078000000438'):
                raise ValueError('PNG resolution')
    if next(rows,None) is not None:
        raise ValueError('extra trace entries')
    return selected,report['frames']


def stream_hash(path,stream):
    return subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(path),
        '-map','0:'+stream+':0','-c','copy','-f','hash','-hash','sha256','-']).strip()


def render(root,base,trusted,script,output):
    if output.exists() or output.is_symlink() or output.suffix!='.mp4':
        raise ValueError('new .mp4 destination required')
    edits,total=verify(root,base,read(trusted),script)
    delivery(base,total)
    args=['ffmpeg','-v','error','-xerror','-nostdin','-i',str(base)]
    filters=['[0:v]settb=1/24,setpts=N[v0]']
    for idx,(_,start,stop) in enumerate(edits,1):
        args+=['-framerate','24','-start_number',str(start),'-start_number_range','1',
               '-i',str(root/'frames'/'%05d.png')]
        filters.append(f'[{idx}:v]trim=end_frame={stop-start},settb=1/24,setpts=N+{start},'
                       f'scale=out_color_matrix=bt709,format=yuv420p[p{idx}]')
        filters.append(f"[v{idx-1}][p{idx}]overlay=eof_action=pass:repeatlast=0:"
                       f"enable='between(n,{start},{stop-1})'[v{idx}]")
    with TemporaryDirectory(dir=output.parent) as tmp:
        dest=Path(tmp)/'patch.mp4'
        subprocess.run(args+['-filter_complex_threads','3','-filter_complex',';'.join(filters),
            '-map',f'[v{len(edits)}]','-map','0:a:0','-map','0:s:0',
            '-r:v','24','-fps_mode:v','cfr','-c:v','libx264','-preset','fast','-crf','14','-threads','6',
            '-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709',
            '-colorspace','bt709','-c:a','copy','-c:s','copy','-movflags','+faststart',str(dest)],check=True)
        delivery(dest,total)
        check_pair(base,dest,total)
        for stream in ('a','s'):
            if stream_hash(base,stream)!=stream_hash(dest,stream):
                raise ValueError('audio or subtitle changed')
        os.link(dest,output)
    return dict(release_allowed=False,edits=edits,frames=total,movie_sha256=sha(output))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('root','base','trusted','script','output'):
        parser.add_argument(arg,type=Path)
    print(json.dumps(render(**vars(parser.parse_args()))))
