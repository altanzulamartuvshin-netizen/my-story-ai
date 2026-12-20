// Bound the actual stream even when length is absent or stale upstream.
async function readBounded(message,limit,expected) {
 const reader=message.body?.getReader()
 if(!reader)throw Error()
 const decoder=new TextDecoder('utf-8',{fatal:true})
 let bytes=0, text=''
 try{
  for(;;){
   const {done,value}=await reader.read()
   if(done)break
   bytes+=value.byteLength
   if(bytes>limit)throw new RangeError()
   text+=decoder.decode(value,{stream:true})
  }
  if(expected!==undefined && bytes!==expected)throw new RangeError()
  return JSON.parse(text+decoder.decode())
 }catch(error){
  await reader.cancel().catch(()=>{})
  throw error
 }finally{reader.releaseLock()}
}

// Copy only fields defined by the audio API. Never pass upstream details to the UI.
async function safeResult(body,data,key) {
 const op=body.op
 if(op==='text'){
  const normalized=data?.normalized
  if(typeof normalized!=='string'||!normalized.trim()||normalized.length>16000||normalized.includes(key))throw Error()
  return {normalized}
 }
 const {spec,speech,frames,input_lufs,output_lufs}=data
 if(data.release_allowed!==false||spec?.schema!==1||spec.method!=='phonetic'||
    typeof spec.audio_sha256!=='string'||!/^[a-f0-9]{64}$/.test(spec.audio_sha256)||
    !Array.isArray(spec.mouthCues)||!spec.mouthCues.length||spec.mouthCues.length>500||
    !Number.isInteger(frames)||frames<1||frames>240||!Number.isFinite(input_lufs)||
    !Number.isFinite(output_lufs)||!Array.isArray(speech)||!speech.length||speech.length>500)throw Error()
 function timeline(items,poses){
  let last=0
  return items.map(item=>{
   const [a,b]=poses?[item.start,item.end]:item
   if(!Number.isFinite(a)||!Number.isFinite(b)||a<last||b<=a||b>30.015)throw Error()
   last=b
   if(!poses)return [a,b]
   if(typeof item.value!=='string'||!/^[A-HX]$/.test(item.value))throw Error()
   return {start:a,end:b,value:item.value}
  })
 }
 const result={release_allowed:false,speech:timeline(speech,false),frames,input_lufs,output_lufs,
  spec:{schema:1,method:'phonetic',audio_sha256:spec.audio_sha256,mouthCues:timeline(spec.mouthCues,true)}}
 const wav=op==='prepare'?data.wav:body.wav
 if(typeof wav!=='string'||wav.length>2099900||!wav.startsWith('UklG')||wav.includes(key))throw Error()
 const binary=atob(wav)
 if(binary.length<19244||binary.slice(0,4)!=='RIFF'||binary.slice(8,12)!=='WAVE')throw Error()
 const raw=new Uint8Array(binary.length)
 for(let i=0;i<raw.length;i++)raw[i]=binary.charCodeAt(i)
 const hash=await crypto.subtle.digest('SHA-256',raw)
 if(Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')!==spec.audio_sha256)throw Error()
 if(op==='prepare')result.wav=wav
 return result
}

export async function audioBridge(req,env,auth) {
 const u=new URL(req.url)
 if(u.pathname!=='/api/v6/audio')return null
 const check=await auth(new Request(u.origin+'/api/health',{headers:{authorization:req.headers.get('authorization')||''}}))
 if(check.status!==200)return check
 const reply=(data,status)=>Response.json(data,{status,headers:{'cache-control':'no-store','x-content-type-options':'nosniff'}})
 if(req.method!=='POST'||req.headers.get('x-story-operator')!=='v6'||(req.headers.has('origin')&&req.headers.get('origin')!==u.origin))return reply({error:'operator required'},403)
 if(req.headers.get('content-type')?.split(';')[0]!=='application/json')return reply({},415)
 const size=req.headers.has('content-length')?Number(req.headers.get('content-length')):undefined
 if(size!==undefined&&(!Number.isSafeInteger(size)||size<1||size>2100000))return reply({},413)
 const key=env.STORY_AUDIO_TOKEN
 if(typeof key!=='string'||key.length<32)return reply({error:'audio unconfigured'},503)
 let body
 try{body=await readBounded(req,size??2100000,size)}catch(e){return reply({},e instanceof RangeError?413:400)}
 if(!['text','prepare','cues'].includes(body?.op))return reply({},422)
 const field=body.op==='text'?'text':'wav'
 if(typeof body[field]!=='string'||!body[field].length||body[field].length>(field==='text'?1000:2099900))return reply({},422)
 try{
 const res=await fetch('https://my-story-v6-audio.onrender.com/v6/audio',{method:'POST',redirect:'manual',signal:AbortSignal.timeout(85000),headers:{'content-type':'application/json',authorization:'Bearer '+key},body:JSON.stringify({op:body.op,[field]:body[field]})})
 if(!res.ok)return reply({error:'audio upstream'},[422,429,503,504].includes(res.status)?res.status:502)
 const data=await readBounded(res,2300000)
 return reply(await safeResult(body,data,key),200)
 }catch{return reply({error:'audio unavailable'},502)}
}
