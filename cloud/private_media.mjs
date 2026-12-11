// Read-only operator preview for previously validated imported media, not customer delivery.
const prefix='/api/private-media/';
const types={readalong:['application/epub+zip','naran-readalong.epub'],narration:['audio/wav','naran-narration.wav'],video:['video/mp4','naran-vector-preview.mp4']};
const safeHeaders={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"};
const err=(status,code,extra={})=>new Response(JSON.stringify({error:code}),{status,headers:{...safeHeaders,'Content-Type':'application/json; charset=utf-8',...extra}});
function metadata(env){
  const full=env?.MEDIA_PREVIEW_ENABLED==='1',audio=env?.MEDIA_AUDIO_PREVIEW_ENABLED==='1';
  // Mutually exclusive operator scopes; default closed and never infer scope from the request.
  if(full===audio||!env.MEDIA_BUCKET||typeof env.MEDIA_PREVIEW_MANIFEST!=='string'||env.MEDIA_PREVIEW_MANIFEST.length>2048)throw Error('DISABLED');
  const m=JSON.parse(env.MEDIA_PREVIEW_MANIFEST);
  if(!m||m.schema!==1||m.mode!=='PRIVATE_IMPORTED_PREVIEW'||m.release_allowed!==false||!m.assets||Object.keys(m.assets).sort().join(',')!=='narration,readalong,video')throw Error('MANIFEST');
  for(const v of Object.values(m.assets))if(!v||Object.keys(v).sort().join(',')!=='bytes,sha256'||typeof v.sha256!=='string'||!/^[a-f0-9]{64}$/.test(v.sha256)||!Number.isSafeInteger(v.bytes)||v.bytes<1||v.bytes>64*1024*1024)throw Error('ASSET');
  return {assets:m.assets,audio};
}
function byteRange(value,size){
  if(!value)return null;
  const m=/^bytes=(\d*)-(\d*)$/.exec(value);if(!m||(!m[1]&&!m[2]))throw Error('RANGE');
  let start,end;
  if(!m[1]){const suffix=Number(m[2]);if(!Number.isSafeInteger(suffix)||suffix<=0)throw Error('RANGE');start=Math.max(0,size-suffix);end=size-1;}
  else{start=Number(m[1]);end=m[2]?Number(m[2]):size-1;if(!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||start>=size||end<start)throw Error('RANGE');end=Math.min(end,size-1);}
  return {offset:start,length:end-start+1};
}
function matches(object,spec,key){
  const sum=object?.checksums?.sha256;
  return object?.key===key&&object.size===spec.bytes&&sum instanceof ArrayBuffer&&sum.byteLength===32&&Array.from(new Uint8Array(sum),x=>x.toString(16).padStart(2,'0')).join('')===spec.sha256;
}
export async function privateMediaFetch(request,env,data,previewHandler){
  const url=new URL(request.url);
  if(!url.pathname.startsWith(prefix))return null;
  if(url.protocol!=='https:')return err(403,'HTTPS_REQUIRED');
  const gate=await previewHandler(new Request(new URL('/api/health',url),{headers:{Authorization:request.headers.get('Authorization')||''}}),env,data);
  if(gate.status!==200)return gate;
  if(!['GET','HEAD'].includes(request.method))return err(405,'METHOD_NOT_ALLOWED',{Allow:'GET, HEAD'});
  const id=url.pathname.slice(prefix.length);if(!Object.hasOwn(types,id)||url.search)return err(404,'NOT_FOUND');
  try{
    const {assets,audio}=metadata(env);
    if(audio&&id==='video')return err(404,'NOT_FOUND');
    const spec=assets[id];const key='private-preview/'+spec.sha256+'/'+id;
    let range=null;
    // Without a verified If-Range validator, use a full response rather than partial stale bytes.
    if(request.method==='GET'&&!request.headers.has('If-Range'))try{range=byteRange(request.headers.get('Range'),spec.bytes);}catch{return err(416,'RANGE_NOT_SATISFIABLE',{'Content-Range':'bytes */'+spec.bytes});}
    const object=request.method==='HEAD'?await env.MEDIA_BUCKET.head(key):await env.MEDIA_BUCKET.get(key,range?{range}:{});
    if(!matches(object,spec,key)||request.method==='GET'&&!object.body){if(object?.body)await object.body.cancel();return err(503,'MEDIA_UNAVAILABLE');}
    if(range&&(object.range?.offset!==range.offset||object.range?.length!==range.length)){await object.body.cancel();return err(503,'MEDIA_UNAVAILABLE');}
    const headers={...safeHeaders,'Content-Type':types[id][0],'Content-Disposition':(id==='readalong'?'attachment':'inline')+'; filename="'+types[id][1]+'"','Accept-Ranges':'bytes','Content-Length':String(range?range.length:spec.bytes)};
    if(range)headers['Content-Range']='bytes '+range.offset+'-'+(range.offset+range.length-1)+'/'+spec.bytes;
    return new Response(request.method==='HEAD'?null:object.body,{status:range?206:200,headers});
  }catch{return err(503,'MEDIA_UNAVAILABLE');}
}
