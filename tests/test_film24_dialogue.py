from array import array
import sys
import wave
import pytest
from film24_dialogue import assemble, canonical, digest


def test_three_speakers_and_rejections(tmp_path):
    lines = [dict(id=i,role=r,text=r) for i,r in enumerate(['girl','mother','rabbit'],1)]
    shot = dict(id=1,frames=96,lines=[dict(**l,start=i*32,end=i*32+24) for i,l in enumerate(lines)])
    plan = dict(local_only=True,release_allowed=False,shots=[shot],dialogue_sha256=digest(canonical(lines)))
    for i in range(1,4):
        stem = tmp_path/('%02d'%i)
        wav = stem.with_suffix('.wav')
        values = array('h',[0]*4000 + [1000*i,-1000*i]*10000)
        if sys.byteorder!='little':
            values.byteswap()
        with wave.open(str(wav),'wb') as w:
            w.setparams((1,2,24000,0,'NONE','not compressed'))
            w.writeframes(values.tobytes())
        spec = dict(schema=1,method='manual',audio_sha256=digest(wav.read_bytes()),
                    mouthCues=[dict(start=0,end=.5,value='D'),dict(start=.5,end=1,value='F')])
        stem.with_suffix('.json').write_bytes(canonical(spec))
    frames,pcm,report = assemble(plan,lines,tmp_path)
    assert not report['release_allowed'] and len(pcm)==192000
    for i,line in enumerate(lines):
        k=i*32
        assert frames[k]['viseme']=='X'
        assert frames[k+5]==dict(speaker=line['role'],viseme='D')
        assert frames[k+22]['viseme']=='F'
        assert frames[k+25]==dict(speaker=None,viseme='X')
        assert not any(pcm[(k+24)*2000:(k+32)*2000])
    with pytest.raises(ValueError):
        assemble(dict(plan,release_allowed=True),lines,tmp_path)
    shot['lines'][1]['start']=2
    with pytest.raises(ValueError):
        assemble(plan,lines,tmp_path)
    shot['lines'][1]['start']=32
    (tmp_path/'01.wav').write_bytes((tmp_path/'02.wav').read_bytes())
    with pytest.raises(ValueError):
        assemble(plan,lines,tmp_path)
