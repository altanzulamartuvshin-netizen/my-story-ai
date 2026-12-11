// Opt-in operator-only imported audio order exercise. No customer identity, AI or payment.
import {orderStore} from './order_queue.mjs';
import {privateMediaFetch} from './private_media.mjs';
const root='/api/sandbox/audio-orders';
const customer={role:'customer',id:'3'.repeat(32)}, admin={role:'admin',id:'4'.repeat(32)}, worker={role:'worker',id:'5'.repeat(32)};
const pinned={readalong:{bytes:1669069,sha256:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76'},narration:{bytes:5760044,sha256:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09'},video:{bytes:33700804,sha256:'5aaf9e98604146d7021b84bcef2f576dc2d82eb5dcaf5d8bdfa0403023b60f2c'}};
const audio=['readalong','narration'];
const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"};
const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{...headers,'Content-Type':'application/json; charset=utf-8'}});
const error=(code,status)=>json({error:code},status);
const view=(order,status=200)=>json({...order,imported_preview:true,personalized:false},status);
const receipt=async()=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(['OPERATOR_IMPORTED_AUDIO_ORDER_V1',...audio.map(id=>[id,pinned[id].bytes,pinned[id].sha256])])))),x=>x.toString(16).padStart(2,'0')).join('');
function exactManifest(raw){
 if(typeof raw!=='string'||raw.length>2048)return false;
 const m=JSON.parse(raw);return m?.schema===1&&m.mode==='PRIVATE_IMPORTED_PREVIEW'&&m.release_allowed===false&&Object.keys(m.assets??{}).sort().join(',')==='narration,readalong,video'&&Object.keys(pinned).every(id=>m.assets[id]?.bytes===pinned[id].bytes&&m.assets[id].sha256===pinned[id].sha256&&Object.keys(m.assets[id]).sort().join(',')==='bytes,sha256');
}
async function input(req){
 if(req.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json')return {error:415};
 const reader=req.body?.getReader();if(!reader)return {error:400};const buffer=new Uint8Array(256);let length=0;
 try{while(true){const {value,done}=await reader.read();if(done)break;if(length+value.byteLength>buffer.length){await reader.cancel();return {error:413};}buffer.set(value,length);length+=value.byteLength;}
 const b=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(buffer.subarray(0,length)));
 return b&&typeof b==='object'&&Object.keys(b).join(',')==='slot'&&Number.isInteger(b.slot)&&b.slot>=1&&b.slot<=10?{slot:b.slot}:{error:400};
 }catch{return {error:400};}finally{reader.releaseLock();}
}
export async function sandboxAudioFetch(request,env,data,previewHandler){
 const url=new URL(request.url),path=url.pathname;
 if(path!==root&&!path.startsWith(root+'/'))return null;
 if(url.protocol!=='https:')return error('HTTPS_REQUIRED',403);
 const authorization=request.headers.get('Authorization')||'';
 const gate=await previewHandler(new Request(new URL('/api/health',url),{headers:{Authorization:authorization}}),env,data);if(gate.status!==200)return gate;
 if(env?.ORDER_SANDBOX_ENABLED!=='1'||env.AUDIO_ORDER_SANDBOX_ENABLED!=='1'||env.MEDIA_AUDIO_PREVIEW_ENABLED!=='1'||env.MEDIA_PREVIEW_ENABLED!=='0'||!env.ORDER_DB||!env.MEDIA_BUCKET)return error('SANDBOX_DISABLED',503);
 if(url.search)return error('NOT_FOUND',404);
 try{
  if(!exactManifest(env.MEDIA_PREVIEW_MANIFEST))return error('FIXTURE_UNAVAILABLE',503);
  const store=orderStore(env.ORDER_DB,{catalog:data.catalog,sandboxEnabled:true});
  const sha=await receipt();
  const media=(id,method,range=false)=>{const h=new Headers({Authorization:authorization});if(range)for(const name of ['Range','If-Range'])if(request.headers.has(name))h.set(name,request.headers.get(name));return privateMediaFetch(new Request(new URL('/api/private-media/'+id,url),{method,headers:h}),env,data,previewHandler);};
  if(path===root){
   if(request.method!=='POST')return error('METHOD_NOT_ALLOWED',405);
   if(request.headers.get('Origin')!==url.origin)return error('ORIGIN_REQUIRED',403);
   const body=await input(request);if(body.error)return error('INVALID_INPUT',body.error);
   const checks=await Promise.all(audio.map(id=>media(id,'HEAD')));if(checks.some((r,i)=>r.status!==200||Number(r.headers.get('Content-Length'))!==pinned[audio[i]].bytes))return error('FIXTURE_UNAVAILABLE',503);
   let order=await store.create(customer,body.slot.toString(16).padStart(32,'0'),'audio');
   if(order.state==='AWAITING_SANDBOX_AUTH')await store.authorize(admin,order.id,true);
   if(['AWAITING_SANDBOX_AUTH','QUEUED','RUNNING'].includes(order.state)){
    const claim=await store.claim(worker,order.id);
    if(claim){const done=await store.complete(worker,claim.id,claim.claim_token,sha);if(done)return view(done,201);}
   }
   order=await store.get(customer,order.id);
   if(order.state==='ASSEMBLED_TEST')return await store.assembly(customer,order.id)===sha?view(order):error('ARTIFACT_CHANGED',409);
   if(order.state==='INTERRUPTED')return error('RECONCILIATION_REQUIRED',409);
   return view(order,202);
  }
  const [id,asset,...rest]=path.slice(root.length+1).split('/');
  if(!/^[a-f0-9]{32}$/.test(id)||rest.length||(asset!==undefined&&!audio.includes(asset)))return error('NOT_FOUND',404);
  if(!(asset?['GET','HEAD']:['GET']).includes(request.method))return error('METHOD_NOT_ALLOWED',405);
  const order=await store.get(customer,id);if(!order||order.package_id!=='audio')return error('NOT_FOUND',404);
  if(!asset)return view(order);
  if(order.state!=='ASSEMBLED_TEST')return error('ARTIFACT_NOT_READY',409);
  if(await store.assembly(customer,id)!==sha)return error('ARTIFACT_CHANGED',409);
  return await media(asset,request.method,true);
 }catch{return error('SANDBOX_UNAVAILABLE',503);}
}
