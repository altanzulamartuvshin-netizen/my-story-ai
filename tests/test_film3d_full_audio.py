import copy
import io
from pathlib import Path
import shutil
import subprocess
import wave

import pytest

import engine
import film3d_contract as film
from film3d_full_audio import compile_timeline, write_timeline
from story_voice_contract import compile_contract, utterances
from story_voice_render import execute, approve_auditions, assemble, approve_full_review
from tests.test_story_voice_contract import CAST


@pytest.fixture(scope='module')
def reviewed(tmp_path_factory):
    root = tmp_path_factory.mktemp('fictional-reviewed-v5')
    job = root/'voice'
    title = 'Fictional test'
    dialogue = [{'id':i+1,'role':film.ROLES[i%3],'text':f'Synthetic line {i+1}.'} for i in range(20)]
    texts = [line['text'] for line in dialogue]
    assignments = [[{'role':'narrator','text':title}]]+[[{'role':line['role'],'text':line['text']}] for line in dialogue]
    contract = compile_contract(title,texts,assignments,CAST,1)
    binding = contract['binding_sha256']
    order = {'plan':{'title':title,'pages':[{'text':s} for s in texts]},'mode':'test'}
    order['story_approval_sha256'] = engine.story_digest(order)
    order['story_voice'] = {'contract':contract,'plan_sha256':engine.story_digest(order),
                            'approved_binding':binding,'provider_text_consent_binding':binding}
    tone = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
        'sine=frequency=460:sample_rate=24000:duration=0.7','-c:a','libmp3lame','-f','mp3','pipe:1'])
    opts = {'approved_binding':binding,'consent_binding':binding,
            'approved_chars':sum(len(line['spoken']) for line in utterances(contract)),
            'key':'unused-synthetic-test','confirm_existing_credits':True,'provider':lambda line,key:tone}
    audition = execute(contract,job,**opts)
    approve_auditions(contract,job,audition['audition_sha256_by_role'])
    execute(contract,job,stage='full',**opts)
    voice_receipt = assemble(contract,job)
    review = {str(l['line']):{'audio_sha256':l['audio_sha256'],'text_match':True,'speaker_match':True}
              for l in voice_receipt['tracks']['narration']['timeline']}
    approve_full_review(contract,job,review)
    cues = {str(i+1):{'schema':1,'method':'manual','audio_sha256':review[str(i+2)]['audio_sha256'],
             'mouthCues':[{'start':.10,'end':.28,'value':'D'},{'start':.31,'end':.61,'value':'F'}]}
            for i in range(20)}
    shots=[]; cursor=0
    for n,action in enumerate(film.ACTIONS):
        count=2 if n<6 else 1
        current=dialogue[cursor:cursor+count]; cursor+=count
        shots.append({'id':n+1,'action':action,'frames':24,'caption':'',
                      'lines':[dict(line,start=2+8*k,end=9+8*k) for k,line in enumerate(current)]})
    assert cursor==20
    plan={'schema':1,'mode':'PROCEDURAL_3D_PREVIS','local_only':True,'release_allowed':False,
          'reference_reviewed':False,'cast':{r:{'profile':r+'_stylized_v1','reference_status':'synthetic'} for r in film.ROLES},
          'shots':shots,'dialogue_sha256':film.digest(film.canonical(dialogue))}
    return (plan,dialogue,order,job,{r:r for r in film.ROLES},cues)


def test_full_v5_includes_every_exact_pcm_and_keeps_gaps_silent(reviewed, tmp_path):
    before = {p.name:p.read_bytes() for p in reviewed[3].iterdir()}
    receipt,wav = compile_timeline(*reviewed)
    assert receipt['release_allowed'] is receipt['phonetics_verified'] is False
    assert len(receipt['lines'])==20 and len(receipt['frames'])==14*24
    assert receipt['mixed_wav_sha256']==film.digest(wav)
    with wave.open(io.BytesIO(wav),'rb') as handle:
        pcm=handle.readframes(handle.getnframes())
    last=0
    for line in receipt['lines']:
        a,b=line['start_sample']*2,line['end_sample']*2
        assert not any(pcm[last:a])
        exported=reviewed[3]/f"line-{line['voice_line']:03d}.wav"
        with wave.open(str(exported),'rb') as handle:
            assert pcm[a:b]==handle.readframes(handle.getnframes())
        frames=receipt['frames'][line['start_sample']//3000:(line['end_sample']+2999)//3000]
        assert {q['speaker'] for q in frames}=={line['role']}
        assert {'D','F'}<=set(q['viseme'] for q in frames)
        last=b
    assert not any(pcm[last:])
    assert {p.name:p.read_bytes() for p in reviewed[3].iterdir()}==before
    private=tmp_path/'private';private.mkdir(mode=0o700)
    destination=private/'v5'
    write_timeline(destination,receipt,wav)
    assert (destination/'film_audio.wav').read_bytes()==wav
    with pytest.raises(ValueError, match='exists'):
        write_timeline(destination,receipt,wav)


@pytest.mark.parametrize('variant,mechanism',[
    ('old_order','Current reviewed'),('changed_script','Approved dialogue'),
    ('roles','text, order or actor'),('short_slot','never trim'),('missing_cue','exactly one cue'),
    ('fake_cue','no QA fixture'),('cue_audio','Viseme/audio hash'),
])
def test_rejects_any_approval_binding_or_timing_gap(reviewed,variant,mechanism):
    plan, approved, order, job, roles, cues = copy.deepcopy(reviewed)
    if variant=='old_order': order['plan']['pages'][0]['text']='Obsolete.'
    if variant=='changed_script':
        plan['shots'][0]['lines'][0]['text']='Unapproved edit.'
        modified=copy.deepcopy(approved)
        modified[0]['text']='Unapproved edit.'
        plan['dialogue_sha256']=film.digest(film.canonical(modified))
    if variant=='roles': roles.update(girl='mother',mother='girl')
    if variant=='short_slot': plan['shots'][0]['lines'][0]['end']=4
    if variant=='missing_cue': del cues['1']
    if variant=='fake_cue': cues['1']['method']='qa_fixture'
    if variant=='cue_audio': cues['1']['audio_sha256']='0'*64
    with pytest.raises(ValueError,match=mechanism):
        compile_timeline(plan,approved,order,job,roles,cues)


def test_per_line_wav_or_listening_receipt_cannot_be_substituted(reviewed,tmp_path):
    plan, approved, order, original, roles, cues=reviewed
    job=tmp_path/'private-voice'
    shutil.copytree(original,job)
    line=job/'line-002.wav'
    exact=line.read_bytes(); line.write_bytes(exact+b'junk')
    with pytest.raises(ValueError, match='does not match'):
        compile_timeline(plan,approved,order,job,roles,cues)
    line.write_bytes(exact)
    review=job/'voice_review.json'
    review.unlink()
    with pytest.raises(ValueError):
        compile_timeline(plan,approved,order,job,roles,cues)
