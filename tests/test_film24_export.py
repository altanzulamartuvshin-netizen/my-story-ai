import json
import struct
import wave
import pytest
from film24_dialogue import canonical, digest, assemble
from film24_export import sha, verify


@pytest.fixture()
def draft(tmp_path):
    p=tmp_path
    (p/'voices').mkdir()
    (p/'frames').mkdir()
    lines=[dict(id=1,role='girl',text='Test')]
    shot=dict(id=1,frames=24,lines=[dict(**lines[0],start=0,end=24)])
    plan=dict(local_only=True,release_allowed=False,shots=[shot],dialogue_sha256=digest(canonical(lines)))
    (p/'plan.json').write_bytes(canonical(plan))
    (p/'draft_lines.json').write_bytes(canonical(lines))
    wav=p/'voices/01.wav'
    with wave.open(str(wav),'wb') as w:
        w.setparams((1,2,24000,0,'NONE','not compressed'))
        w.writeframes(struct.pack('<hh',3000,-3000)*12000)
    cues=dict(schema=1,method='manual',audio_sha256=sha(wav),
              mouthCues=[dict(start=0,end=.5,value='D'),dict(start=.5,end=1,value='F')])
    (p/'voices/01.json').write_bytes(canonical(cues))
    m,pcm,receipt=assemble(plan,lines,p/'voices')
    (p/'receipt.json').write_bytes(canonical(receipt))
    (p/'draft24_receipt.json').write_bytes(canonical(dict(receipt,plan_sha256=sha(p/'plan.json'))))
    trace=dict(mode=receipt['mode'],frames=[dict(frame=i,**x) for i,x in enumerate(m)])
    (p/'trace.json').write_bytes(canonical(trace))
    for i in range(24):
        (p/'frames'/('%05d.png'%i)).write_bytes(b'\x89PNG\r\n\x1a\n'+bytes(8)+struct.pack('>II',1920,1080))
    (p/'mix.f32').write_bytes(bytes(48000*8))
    (p/'mn.ass').write_bytes(b'test')
    (p/'mix.json').write_bytes(canonical(dict(pcm=digest(pcm),mix=sha(p/'mix.f32'),sub=sha(p/'mn.ass'))))
    return p


def test_export_metadata(draft):
    assert verify(draft,draft)['frames']==24


@pytest.mark.parametrize('name',['trace.json','plan.json','mn.ass','mix.f32','receipt.json','frames/00001.png'])
def test_modified_input(draft,name):
    path=draft/name
    if name=='trace.json':
        data=json.loads(path.read_bytes())
        data['frames'][12]['speaker']='mother'
        path.write_bytes(canonical(data))
    elif name=='receipt.json':
        path.write_text('{}')
    else:
        path.write_bytes(path.read_bytes()+b' ' if name=='plan.json' else b'bad')
    with pytest.raises(ValueError):
        verify(draft,draft)
