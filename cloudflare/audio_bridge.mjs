export async function audioBridge(req,env,auth) {
 const u=new URL(req.url)
 if(u.pathname!=='/api/v6/audio')return null
 const check=await auth(new Request(u.origin+'/api/health',{headers:{authorization:req.headers.get('authorization')||''}}))
 if(check.status!==200)return check
 const reply=(data,status)=>Response.json(data,{status,headers:{'cache-control':'no-store','x-content-type-options':'nosniff'}})
 if(req.method!=='POST'||req.headers.get('x-story-operator')!=='v6'||(req.headers.has('origin')&&req.headers.get('origin')!==u.origin))return reply({error:'operator required'},403)
 if(req.headers.get('content-type')?.split(';')[0]!=='application/json')return reply({},415)
 const size=Number(req.headers.get('content-length'))
 if(!size||size>2100000)return reply({},413)
 const key=env.STORY_AUDIO_TOKEN
 if(typeof key!=='string'||key.length<32)return reply({error:'audio unconfigured'},503)
 let body
 try{ body=await req.json() }catch{return reply({},400)}
 if(!['text','prepare','cues'].includes(body?.op))return reply({},422)
 const field=body.op==='text'?'text':'wav'
 if(typeof body[field]!=='string'||!body[field].length||body[field].length>(field==='text'?1000:2099900))return reply({},422)
 try{
 const res=await fetch('https://my-story-v6-audio.onrender.com/v6/audio',{method:'POST',redirect:'manual',signal:AbortSignal.timeout(85000),headers:{'content-type':'application/json',authorization:'Bearer '+key},body:JSON.stringify({op:body.op,[field]:body[field]})})
 if(!res.ok)return reply({error:'audio upstream'},[422,429,503,504].includes(res.status)?res.status:502)
 const data=await res.json()
 if(field==='text' ? typeof data?.normalized!=='string' : data?.release_allowed!==false||!Array.isArray(data.spec?.mouthCues))throw Error()
 return reply(data,200)
 }catch{return reply({error:'audio unavailable'},502)}
}