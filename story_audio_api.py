"""Private audio processor. Run behind TLS with a server-only bearer secret."""
import base64, hashlib, io, json, math, os, secrets, subprocess, tempfile, wave
from importlib.util import find_spec
from pathlib import Path
from threading import BoundedSemaphore
import numpy as np
import onnxruntime as ort
import pyloudnorm as pyln
from scipy.signal import resample_poly
from fastapi import FastAPI, Request, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from oron_tts.text import MongolianNormalizer
import film3d_contract as film

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
gate = BoundedSemaphore(1)
normalizer = MongolianNormalizer()
model = Path(find_spec("silero_vad").submodule_search_locations[0]) / "data/silero_vad.onnx"
opts = ort.SessionOptions()
opts.intra_op_num_threads = 1
vad = ort.InferenceSession(str(model), opts, providers=["CPUExecutionProvider"])
rate = 24000
meter = pyln.Meter(rate)

def intervals(x):
    y = resample_poly(x, 2, 3).astype('float32')
    state = np.zeros((2,1,128), np.float32)
    padded = np.pad(y, (64,512))
    spans = []
    for i in range(0,len(y),512):
        prob,state = vad.run(None, dict(input=padded[None,i:i+576], state=state, sr=np.array(16000,np.int64)))
        if prob.item() >= .5:
            a,b = max(0,i/16000-.08), min(len(x)/rate,(i+512)/16000+.08)
            if spans and a <= spans[-1][1]:
                spans[-1][1] = b
            else:
                spans.append([a,b])
    return spans

def process(body):
    op = body["op"]
    if op == "text":
        s = body["text"]
        if not isinstance(s,str) or not 0<len(s.strip())<=1000:
            raise ValueError
        return {"normalized":normalizer.normalize(s)}
    if op not in ("prepare","cues"):
        raise ValueError
    raw = base64.b64decode(body["wav"],validate=True)
    with wave.open(io.BytesIO(raw)) as w:
        n = w.getnframes()
        if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,rate) or not 9600<=n<=rate*30:
            raise ValueError
        x = np.frombuffer(w.readframes(n),'<i2')/32768.
        if len(x)!=n:
            raise ValueError
    before = meter.integrated_loudness(x)
    if not np.isfinite(before):
        raise ValueError
    if op=="prepare":
        gain = min(-18-before,20*math.log10(.89/np.max(abs(x))),12)
        x = x*10**(gain/20)
        buf = io.BytesIO()
        with wave.open(buf,'wb') as w:
            w.setparams((1,2,rate,0,'NONE','not compressed'))
            w.writeframes(np.rint(x*32768).astype('<i2').tobytes())
        raw = buf.getvalue()
    spans = intervals(x)
    if not spans:
        raise ValueError
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)/'line.wav'
        p.write_bytes(raw)
        out = subprocess.run(['rhubarb','-r','phonetic','-f','json','--threads','1',str(p)],
                             timeout=60,check=True,capture_output=True)
    cues = []
    for q in json.loads(out.stdout)['mouthCues']:
        for a,b in spans:
            start,end = max(a,q['start']), min(b,q['end'])
            if start<end and q['value']!='X':
                cues.append(dict(start=start,end=end,value=q['value']))
    spec = dict(schema=1,method='phonetic',audio_sha256=hashlib.sha256(raw).hexdigest(),mouthCues=cues)
    frames = film.viseme_frames_for_pcm(spec,raw,math.ceil(n/rate*film.FPS))
    result = dict(spec=spec,speech=spans,frames=len(frames),input_lufs=float(before),
                  output_lufs=float(meter.integrated_loudness(x)),release_allowed=False)
    if op=='prepare':
        result['wav']=base64.b64encode(raw).decode()
    return result

@app.post('/v6/audio')
async def audio(request: Request):
    key=os.environ.get('STORY_AUDIO_TOKEN','')
    if len(key)<32 or not secrets.compare_digest(request.headers.get('authorization','').encode(),('Bearer '+key).encode()):
        raise HTTPException(401)
    if not gate.acquire(False):
        raise HTTPException(429)
    try:
        data=bytearray()
        async for part in request.stream():
            if len(data)+len(part)>2100000:
                raise HTTPException(413)
            data.extend(part)
        try:
            result=await run_in_threadpool(process,json.loads(data))
        except (ValueError,KeyError,TypeError,EOFError,wave.Error,OverflowError,IndexError,subprocess.CalledProcessError):
            raise HTTPException(422,'Invalid text, WAV or insufficient speech shapes') from None
        except subprocess.TimeoutExpired:
            raise HTTPException(504) from None
        return JSONResponse(result,headers={'Cache-Control':'no-store'})
    finally:
        gate.release()

@app.get('/healthz')
async def health():
    if len(os.getenv('STORY_AUDIO_TOKEN','')) < 32:
        raise HTTPException(503)
    return {'ready': True}
