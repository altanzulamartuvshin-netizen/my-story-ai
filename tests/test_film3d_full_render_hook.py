import copy
import json

import pytest
from PIL import Image

import film3d_contract as film
import film3d_preview as preview
from film3d_full_audio import compile_timeline, write_timeline
from tests.test_film3d_full_audio import reviewed


def staged(tmp, reviewed):
    plan, approved, order, voice_job, role_map, cues = reviewed
    args=dict(order=order,voice_job=voice_job,role_map=role_map,cues=cues)
    timing,wav = compile_timeline(plan,approved,**args)
    root=tmp/'private-film'
    root.mkdir(mode=0o700)
    write_timeline(root/'reviewed_voice',timing,wav)
    (root/'plan.json').write_bytes(film.canonical(plan))
    (root/'approved_dialogue.json').write_bytes(film.canonical(approved))
    return root,plan,timing,args


def test_full_staged_input_rejects_wav_tamper_and_speaking_in_silence(reviewed,tmp_path):
    root,plan,timing,_=staged(tmp_path,reviewed)
    out=root/'reviewed_voice'
    assert film.load_full_audio(root,plan)[0]==timing
    wav=out/'film_audio.wav'
    original=wav.read_bytes()
    wav.write_bytes(original+b'bad')
    with pytest.raises(ValueError,match='bytes changed'):
        film.load_full_audio(root,plan)
    wav.write_bytes(original)
    timings=out/'film_audio_timing.json'
    timing['frames'][0]={'speaker':'girl','viseme':'D'}
    timings.write_bytes(film.canonical(timing))
    with pytest.raises(ValueError,match='during silence'):
        film.load_full_audio(root,plan)


def test_reviewed_full_package_rechecks_gate_and_muxes_all_slots(reviewed,tmp_path):
    root,plan,timing,args=staged(tmp_path,reviewed)
    with pytest.raises(ValueError,match='cannot downgrade'):
        preview.package(root)
    with pytest.raises(ValueError,match='cannot be combined'):
        preview.package(root,audition=True,reviewed=args)
    frames=root/'frames';frames.mkdir()
    # Deliberately reuse a synthetic tiny placeholder rather than render an
    # entire Blender film; this exercises the real package/mux with V5 timing.
    still=b''
    from io import BytesIO
    with BytesIO() as f:
        Image.new('RGB',film.SIZE,(158,122,178)).save(f,format='PNG')
        still=f.getvalue()
    trace=[]; index=0
    for shot in plan['shots']:
        for _ in range(shot['frames']):
            (frames/f'{index:05d}.png').write_bytes(still)
            cue=timing['frames'][index]
            trace.append(dict(frame=index,shot=shot['id'],speaker=cue['speaker'],viseme=cue['viseme'],
                         mouth_energy=film.VISEME_SHAPES[cue['viseme']][0],girl_position=[0,0,0],
                         mother_position=[1,0,0],rabbit_position=[0,1,0]))
            index+=1
    trace_path=root/'trace.json'
    def write_trace(rows):
        trace_path.write_text(json.dumps({'frames':rows,'mode':film.FULL_V5_AUDIO_MODE,'renderer':'synthetic-fixture'}))
    changed=copy.deepcopy(trace);changed[4]['speaker']='rabbit';write_trace(changed)
    with pytest.raises(ValueError,match='voice/animation timing mismatch'):
        preview.package(root,reviewed=args)
    changed=copy.deepcopy(trace)
    changed[0]['shot'],changed[24]['shot']=changed[24]['shot'],changed[0]['shot']
    write_trace(changed)
    with pytest.raises(ValueError,match='voice/animation timing mismatch'):
        preview.package(root,reviewed=args)
    write_trace(trace)
    bad_args=copy.deepcopy(args)
    bad_args['order']['plan']['pages'][0]['text']='Changed.'
    with pytest.raises(ValueError,match='Current reviewed'):
        preview.package(root,reviewed=bad_args)
    assert not (root/'preview').exists()
    report=preview.package(root,reviewed=args)
    assert report['audio_present'] is True
    assert report['audio_sha256']==timing['mixed_wav_sha256']
    assert report['voice_approved'] is report['release_allowed'] is False
    assert report['video_frames']==3*len(trace)
    assert report['coverage']['lines']==20 and report['coverage']['shots']==14
    assert preview.preview(root)[0]==report
