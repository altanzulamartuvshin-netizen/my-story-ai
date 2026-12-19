import copy, json, math, os, struct, threading, wave
from pathlib import Path
from unittest.mock import patch
import pytest
from PIL import Image
import requests
import film3d_contract as c
import film3d_preview as f
import config, studio

def plan():
    lines=[{'id':1,'role':'rabbit','text':'Hello.'}]
    return {'schema':1,'mode':'PROCEDURAL_3D_PREVIS','local_only':True,'release_allowed':False,'reference_reviewed':False,
        'cast':{r:{'profile':r+'_stylized_v1','reference_status':'synthetic'} for r in c.ROLES},
        'dialogue_sha256':c.digest(c.canonical(lines)),
        'shots':[{'id':1,'action':'rabbit_arrives','frames':16,'caption':'','lines':[{**lines[0],'start':2,'end':14}]}]}
@pytest.mark.parametrize('change',[
    lambda p:p.update(release_allowed=True),
    lambda p:p['cast'].pop('mother'),
    lambda p:p.update(reference_reviewed=True),
    lambda p:p['shots'][0]['lines'][0].update(role='unknown'),
    lambda p:p['shots'][0]['lines'][0].update(text='Changed'),
    lambda p:p['shots'][0]['lines'][0].update(end=17),
    lambda p:p['shots'][0].update(action='unknown'),
    lambda p:p['shots'][0].update(frames=True)])
def test_contract_rejects_incomplete_or_changed(change):
    p=plan();assert c.validate(p)['lines']==1
    change(p)
    with pytest.raises(ValueError):c.validate(p)

def test_independent_source_binding():
    p=plan();source=[{'id':1,'role':'rabbit','text':'Hello.'}]
    assert c.bind_dialogue(p,source)==p['dialogue_sha256']
    p['shots'][0]['lines'][0]['text']='Different';p['dialogue_sha256']=c.digest(c.canonical([{'id':1,'role':'rabbit','text':'Different'}]))
    with pytest.raises(ValueError,match='Approved dialogue'):c.bind_dialogue(p,source)

def test_audio_pcm_and_silence(tmp_path):
    wav=tmp_path/'a.wav'
    def generate(active):
        with wave.open(str(wav),'wb') as w:
            w.setparams((1,2,16000,0,'NONE','not compressed'))
            w.writeframes(b''.join(struct.pack('<h',int(3500*math.sin(i*.08)) if active and 4000<i<12000 else 0) for i in range(16000)))
    generate(True);e=c.pcm_envelope(wav);assert len(e)==8 and max(e)>.8 and e[0]==e[-1]==0
    generate(False)
    with pytest.raises(ValueError,match='Silent'):c.pcm_envelope(wav)

def fixture(root):
    root.mkdir(parents=True);(root/'frames').mkdir()
    p=plan();(root/'plan.json').write_bytes(c.canonical(p))
    (root/'approved_dialogue.json').write_bytes(c.canonical([{'id':1,'role':'rabbit','text':'Hello.'}]))
    trace=[]
    for i in range(16):
        person,e=c.speech_at(p['shots'][0],i)
        Image.new('RGB',c.SIZE,(100+i*5,140,125)).save(root/'frames'/f'{i:05d}.png')
        trace.append({'frame':i,'shot':1,'speaker':person,'mouth_energy':round(e,4),
            'girl_position':[0,0,0],'mother_position':[1,0,0],'rabbit_position':[.5,0,0]})
    (root/'trace.json').write_text(json.dumps({'frames':trace,'mode':'SILENT_PACING_PREVIS','renderer':'fixture'}))
def test_packaging_and_mutation(tmp_path):
    root=tmp_path/'job';fixture(root)
    missing=root/'frames'/'00003.png';b=missing.read_bytes();missing.unlink()
    with pytest.raises(ValueError,match='Incomplete'):f.package(root)
    missing.write_bytes(b)
    report=f.package(root);assert report['video_frames']==48 and report['audio_present'] is False
    assert report['identity_verified'] is False and report['release_allowed'] is False
    assert f.preview(root)[0]==report
    with pytest.raises(ValueError,match='immutable'):f.package(root)
    (root/'preview'/'motion.mp4').write_bytes(b'tampered')
    with pytest.raises(ValueError,match='changed'):f.preview(root)
def test_loopback_admin_only(tmp_path):
    data=tmp_path/'data';pid='ab'*16;root=data/'film3d-previews'/pid;fixture(root);report=f.package(root)
    env={'STORY_FILM3D_PREVIEW':'1','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1','STORY_CODESPACE_PILOT':'0','CODESPACES':'false'}
    with patch.object(config,'DATA',data),patch.dict(os.environ,env):
        studio.init();studio.create_user('filmadmin','filmadmin-password','admin');studio.create_user('filmuser','filmuser-password')
        http=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
        with patch.object(studio,'PORT',http.server_address[1]):
            worker=threading.Thread(target=http.serve_forever,daemon=True);worker.start()
            addr=f'http://127.0.0.1:{studio.PORT}';route=addr+'/api/admin/film3d-preview/'+pid
            try:
                assert requests.get(route+'/report.json',timeout=5).status_code in (401,403)
                with requests.Session() as admin, requests.Session() as user:
                    for session,name in [(admin,'filmadmin'),(user,'filmuser')]:
                        assert session.post(addr+'/api/login',json={'username':name,'password':name+'-password'},headers={'X-Story-Local':'1'},timeout=5).status_code==200
                    assert user.get(route+'/report.json',timeout=5).status_code==403
                    assert admin.get(route+'/report.json',headers={'Forwarded':'for=192.0.2.1'},timeout=5).status_code==403
                    assert admin.get(route+'/report.json',timeout=5).json()==report
                    video=admin.get(route+'/motion.mp4',timeout=5);assert video.status_code==200 and video.headers['Cache-Control']=='no-store'
                    with patch.dict(os.environ,{'STORY_FILM3D_PREVIEW':'0'}):
                        assert admin.get(route+'/report.json',timeout=5).status_code==403
            finally:
                http.shutdown();http.server_close();worker.join(timeout=5)

def test_viseme_audio_binding_and_silence(tmp_path):
    wav=tmp_path/'line.wav'
    with wave.open(str(wav),'wb') as w:
        w.setparams((1,2,16000,0,'NONE','not compressed'))
        w.writeframes(b'\x00\x01'*16000)
    spec={'schema':1,'method':'qa_fixture','audio_sha256':c.digest(wav.read_bytes()),
          'mouthCues':[{'start':.12,'end':.4,'value':'D'},{'start':.5,'end':.8,'value':'F'}]}
    poses=c.viseme_frames(spec,wav,8)
    assert poses[0]==poses[-1]=='X' and {'D','F'} <= set(poses)
    bad=copy.deepcopy(spec);bad['mouthCues'][1]['start']=.3
    with pytest.raises(ValueError,match='Overlapping'):c.viseme_frames(bad,wav,8)
    bad=copy.deepcopy(spec);bad['audio_sha256']='0'*64
    with pytest.raises(ValueError,match='hash mismatch'):c.viseme_frames(bad,wav,8)
