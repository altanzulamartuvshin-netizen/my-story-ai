// Local-only integration. The ASGI test adapter runs in-process with no listener.
// All requests are intercepted, and the only WAV input is synthetic Flite speech.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {randomBytes,createHash} from 'node:crypto'
import {audioBridge} from '../cloudflare/audio_bridge.mjs'
import {prepareDraft,sampleSpeech} from '../cloudflare/dialogue_client.mjs'

const secret=randomBytes(32).toString('hex')
const env={STORY_AUDIO_TOKEN:secret}
const base='https://operator.test'
const adapter=String.raw`
import os,json,sys
from fastapi.testclient import TestClient
import story_audio_api as service
q=json.load(sys.stdin)
os.environ["STORY_AUDIO_TOKEN"]=q['key']
with TestClient(service.app) as c:
    assert c.get('/healthz').json()=={'ready':True}
    os.environ["STORY_AUDIO_TOKEN"]=''
    assert c.get('/healthz').status_code==503
    os.environ["STORY_AUDIO_TOKEN"]=q['key']
    assert c.post('/v6/audio',data=b'{}',headers={'Authorization':'Bearer invalid'}).status_code==401
    h={'Authorization':q['authorization'],'Content-Type':'application/json'}
    assert service.gate.acquire(False)
    try: assert c.post('/v6/audio',content=b'{}',headers=h).status_code==429
    finally: service.gate.release()
    r=c.post('/v6/audio',content=q['body'].encode(),headers=h)
    print(json.dumps([r.status_code,r.json()]))
`
let count=0, upstream=0
const auth=()=>new Response(null,{status:200})
globalThis.fetch=async (url,init)=>{
 if(url==='/api/v6/audio'){
  count++
  const headers={...init.headers,origin:base,'content-length':String(Buffer.byteLength(init.body))}
  return audioBridge(new Request(base+url,{...init,headers}),env,auth)
 }
 assert.equal(url,'https://my-story-v6-audio.onrender.com/v6/audio')
 assert.equal(init.redirect,'manual')
 upstream++
 const input=JSON.stringify({key:secret,authorization:init.headers.authorization,body:init.body})
 const result=execFileSync('python',['-c',adapter],{input,timeout:80000,maxBuffer:3000000,encoding:'utf8'})
 const [status,data]=JSON.parse(result)
 assert(!result.includes(secret))
 return Response.json(data,{status})
}
function post(body){
 return fetch('/api/v6/audio',{method:'POST',headers:{'x-story-operator':'v6','content-type':'application/json'},body:JSON.stringify(body)})
}
const text=await post({op:'text',text:'2 туулай'})
assert.equal(text.status,200)
assert.match((await text.json()).normalized,/хоёр/i)
const pcm=execFileSync('ffmpeg',['-nostdin','-v','error','-f','lavfi','-i','flite=text=One little rabbit walks across the green garden','-ac','1','-ar','24000','-f','s16le','-'])
const wav=Buffer.concat([Buffer.from('524946460000000057415645666d74201000000001000100c05d000080bb0000020010006461746100000000','hex'),pcm])
wav.writeUInt32LE(wav.length-8,4)
wav.writeUInt32LE(pcm.length,40)
await assert.rejects(prepareDraft(wav),/CONSENT_REQUIRED/)
assert.equal(count,1)
const draft=await prepareDraft(wav,{consent:true})
assert.equal(draft.release_allowed,false)
assert.equal(draft.frames.length,Math.ceil(pcm.length/2000))
const cues=await post({op:'cues',wav:wav.toString('base64')})
assert.equal(cues.status,200)
const original=await cues.json()
assert.equal(original.spec.audio_sha256,createHash('sha256').update(wav).digest('hex'))
assert(!('wav' in original))
assert.equal((await sampleSpeech(wav,original.spec,30)).length,Math.ceil(pcm.length/1600))
assert.equal(count,3)
assert.equal(upstream,3)
console.log('Synthetic integration OK: text, prepare, cues, 401, 429, 503, consent, 24/30fps',draft.frames.length,draft.spec.mouthCues.length)
