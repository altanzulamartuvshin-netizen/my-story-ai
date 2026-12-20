import {audioBridge} from '../cloudflare/audio_bridge.mjs'
import assert from 'node:assert/strict'
const env={STORY_AUDIO_TOKEN:'X'.repeat(40)}
let n=0
global.fetch=async(url,opts)=>{n++;assert.equal(opts.redirect,'manual');assert.equal(opts.headers.authorization,'Bearer '+env.STORY_AUDIO_TOKEN);return Response.json({normalized:'Туулай'})}
function req(path='/api/v6/audio',origin='https://preview.test'){return new Request('https://preview.test'+path,{method:'POST',headers:{origin,'x-story-operator':'v6','content-type':'application/json','content-length':String(Buffer.byteLength(JSON.stringify({op:'text',text:'Туулай'})))},body:JSON.stringify({op:'text',text:'Туулай'})})}
let auth=()=>new Response()
assert.equal(await audioBridge(req('/'),env,auth),null)
assert.equal((await audioBridge(req(),env,()=>new Response(null,{status:401}))).status,401)
assert.equal((await audioBridge(req(),{},auth)).status,503)
assert.equal((await audioBridge(req(undefined,'https://wrong.test'),env,auth)).status,403)
assert.equal(n,0)
assert.equal((await (await audioBridge(req(),env,auth)).json()).normalized,'Туулай')
assert.equal(n,1)

global.fetch=async()=>new Response(null,{status:302,headers:{Location:'https://wrong.test/'}})
assert.equal((await audioBridge(req(),env,auth)).status,502)


import {createHash} from 'node:crypto'
const wav=Buffer.alloc(48044);
wav.write('RIFF');wav.writeUInt32LE(48036,4);wav.write('WAVEfmt ',8);wav.writeUInt32LE(16,16);
wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);wav.writeUInt32LE(24000,24);wav.writeUInt32LE(48000,28);
wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(48000,40);
for(let k=4000;k<24000;k++)wav.writeInt16LE(k%2?1500:-1500,44+k*2);
const encoded=wav.toString('base64')
let attempts=0
const call=(op='text',size=null)=>{
 const body=JSON.stringify(op==='text'?{op,text:'sample'}:{op,wav:encoded})
 const headers={'x-story-operator':'v6','content-type':'application/json','content-length':size??String(Buffer.byteLength(body))}
 return audioBridge(new Request('https://preview.test/api/v6/audio',{method:'POST',headers,body}),env,auth)
}
let response
global.fetch=async()=>{attempts++;return Response.json(response)}
for(const length of ['1','-2','NaN','1.5','2100001','0','100']){
 assert.equal((await call('text',length)).status,413)
}
assert.equal(attempts,0)
response={normalized:'sample',debug:env.STORY_AUDIO_TOKEN}
assert.deepEqual(await (await call()).json(),{normalized:'sample'})
response.normalized=env.STORY_AUDIO_TOKEN
assert.equal((await call()).status,502)
response={normalized:'sample',extra:'X'.repeat(2300000)}
assert.equal((await call()).status,502)
const cue={start:0,end:.5,value:'D',debug:env.STORY_AUDIO_TOKEN}
const ok={release_allowed:false,spec:{schema:1,method:'phonetic',audio_sha256:createHash('sha256').update(wav).digest('hex'),mouthCues:[cue]},
 speech:[[0,.5]],frames:8,input_lufs:-15,output_lufs:-18,wav:encoded,internal:'private'}
response=ok
const result=await call('prepare')
assert.equal(result.status,200)
assert.equal(result.headers.get('cache-control'),'no-store')
const safe=await result.json()
assert.equal(safe.internal,undefined)
assert.equal(safe.spec.mouthCues[0].debug,undefined)
assert.equal(safe.wav,ok.wav)
assert.equal((await (await call('cues')).json()).wav,undefined)
for(const extra of [{wav:'UklGRg=='},{spec:{...ok.spec,audio_sha256:'0'.repeat(64)}},{release_allowed:true},{frames:241},{speech:[[-1,1]]},{output_lufs:null},
 {spec:{...ok.spec,mouthCues:[cue,cue]}},{spec:{...ok.spec,mouthCues:[{...cue,value:'Z'}]}}]){
 response={...ok,...extra}
 assert.equal((await call('prepare')).status,502)
}

function noLength(body){
 return audioBridge(new Request('https://preview.test/api/v6/audio',{method:'POST',
  headers:{'x-story-operator':'v6','content-type':'application/json'},body}),env,auth)
}
response={normalized:'sample'}
const previous=attempts
assert.equal((await noLength(' '.repeat(2100001))).status,413)
assert.equal(attempts,previous)
assert.equal((await noLength(JSON.stringify({op:'text',text:'sample'}))).status,200)
assert.equal(attempts,previous+1)
