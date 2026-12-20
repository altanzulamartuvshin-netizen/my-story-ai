import json
from pathlib import Path
import subprocess
import shutil
import pytest
from film24_patch import spans,render,verify,read
from film24_export import sha
from film24_dialogue import digest,canonical,assemble
from test_film24_export import draft


def test_spans():
    plan={'shots':[dict(id=i+1,frames=n) for i,n in enumerate([48,80,103,48])]}
    assert spans(plan,[1,3])==[(1,0,48),(3,128,231)]
    for ids in ([],[0],[True],[1,1],[2,1],[5],None):
        with pytest.raises(ValueError):
            spans(plan,ids)


@pytest.fixture()
def patch(draft):
    p=draft
    plan=read(p/'plan.json')
    plan['shots'].insert(0,dict(id=1,frames=6,lines=[]))
    plan['shots'][1]['id']=2
    plan['shots'].append(dict(id=3,frames=6,lines=[]))
    (p/'plan.json').write_bytes(canonical(plan))
    motion,_,receipt=assemble(plan,read(p/'draft_lines.json'),p/'voices')
    base=p/'base.mp4'
    base.write_bytes(b'movie')
    script=p/'scene.py'
    script.write_bytes(b'pass')
    meta=dict(movie_sha256=sha(base),plan_sha256=sha(p/'plan.json'),receipt=receipt)
    state=dict(receipt,plan_sha256=meta['plan_sha256'],blender='test',shots=[2],
               mode='DRAFT_24FPS_PATCH',renderer_sha256=sha(script))
    (p/'draft24_receipt.json').write_bytes(canonical(state))
    rows=[]
    for i in range(6,30):
        rows.append(dict(frame=i,shot=2,headroom_px=45,**motion[i]))
        if i>=24:
            shutil.copy(p/'frames/00001.png',p/'frames'/('%05d.png'%i))
    (p/'trace.json').write_bytes(canonical(dict(mode=state['mode'],renderer='test',frames=rows)))
    return p,base,meta,script


@pytest.mark.parametrize('change',['movie','script','missing','headroom','audio','speaker','order','extra'])
def test_guard(patch,change):
    p,base,meta,script=patch
    assert verify(*patch)==([(2,6,30)],36)
    trace=read(p/'trace.json')
    rows=trace['frames']
    if change=='movie':base.write_bytes(b'other')
    if change=='script':script.write_bytes(b'other')
    if change=='missing':rows.pop()
    if change=='headroom':rows[1]['headroom_px']=-1
    if change=='audio':meta['receipt']['pcm_sha256']='other'
    if change=='speaker':rows[2]['speaker']='mother'
    if change=='order':rows.reverse()
    if change=='extra':rows.append(rows[-1])
    (p/'trace.json').write_bytes(canonical(trace))
    with pytest.raises(ValueError):
        verify(*patch)


@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='requires ffmpeg and ffprobe')
def test_mux_edges(patch):
    p,base,meta,script=patch
    subtitles=p/'test.srt'
    subtitles.write_text("1\n00:00:00,000 --> 00:00:01,200\nSample\n")
    cmd=['ffmpeg','-v','error','-y','-nostdin']
    subprocess.run(cmd+['-f','lavfi','-i','color=c=black:s=1920x1080:r=24:d=1.5',
        '-f','lavfi','-i','anullsrc=r=48000:cl=stereo:d=1.5','-i',str(subtitles),
        '-c:v','libx264','-preset','ultrafast','-c:a','aac','-c:s','mov_text',str(base)],check=True)
    meta['movie_sha256']=sha(base)
    manifest=p/'base.json'
    manifest.write_bytes(canonical(meta))
    subprocess.run(cmd+['-f','lavfi','-i','color=c=white:s=1920x1080:r=24:d=1',
        '-start_number','6',str(p/'frames/%05d.png')],check=True)
    output=p/'result.mp4'
    render(p,base,manifest,script,output)
    pixels=subprocess.check_output(cmd+['-i',str(output),'-vf','scale=1:1','-pix_fmt','gray','-f','rawvideo','-'])
    assert [v>128 for v in pixels]==[False]*6+[True]*24+[False]*6
    with pytest.raises(ValueError,match='destination'):
        render(p,base,manifest,script,output)
