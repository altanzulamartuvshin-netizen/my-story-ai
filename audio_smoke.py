"""End-to-end check against a running private service, with a short spoken WAV."""
import base64,hashlib,json,os,sys,urllib.request,urllib.error
import film3d_contract as film

def post(data, status=200, auth=True):
    headers={'Content-Type':'application/json'}
    if auth:
        headers['Authorization']='Bearer '+os.environ['STORY_AUDIO_TOKEN']
    req=urllib.request.Request(os.getenv('STORY_AUDIO_URL','http://127.0.0.1:8791/v6/audio'),json.dumps(data).encode(),headers)
    try:
        with urllib.request.urlopen(req,timeout=90) as response:
            assert response.status==status
            return json.load(response)
    except urllib.error.HTTPError as e:
        assert e.code==status,(status,e.code)
        if status==200:
            raise

post({},401,False)
post(dict(op='cues',wav='AAAA'),422)
s=post(dict(op='text',text='Би 2 туулай харлаа.'))['normalized']
assert 'хоёр' in s
a=post(dict(op='prepare',wav=base64.b64encode(open(sys.argv[1],'rb').read()).decode()))
b=post(dict(op='cues',wav=a['wav']))
raw=base64.b64decode(a['wav'])
assert b['spec']['audio_sha256']==hashlib.sha256(raw).hexdigest()
assert not b['release_allowed']
frames=film.viseme_frames_for_pcm(b['spec'],raw,b['frames'])
print(s,round(a['input_lufs'],2),round(b['output_lufs'],2),b['speech'],len(b['spec']['mouthCues']),len(frames))
