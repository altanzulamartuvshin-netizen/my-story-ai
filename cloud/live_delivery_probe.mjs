// Read-only, fail-closed probe for the existing private synthetic sandbox.
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
export const ORIGIN='https://my-story-ai-sandbox.altanzulamartuvshin.workers.dev';
const BOOK='/api/sandbox/book-orders/',AUDIO='/api/sandbox/audio-orders/',MEDIA='/api/private-media/';
const specs={book:{bytes:18743,sha:'1fffc74e9458ede75a889666e9f130dba3d51ac1de79ff03b9616bff7f906261',type:'application/epub+zip'},readalong:{bytes:1669069,sha:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76',type:'application/epub+zip'},narration:{bytes:5760044,sha:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09',type:'audio/wav'}};
const sha=b=>createHash('sha256').update(b).digest('hex');
const require=(ok,code)=>{if(!ok)throw Error(code);};
const id=v=>typeof v==='string'&&/^[a-f0-9]{32}$/.test(v);
async function bounded(response,limit,code){
 if(!response.body)return Buffer.alloc(0);
 const reader=response.body.getReader(),parts=[];let length=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>limit){await reader.cancel();throw Error(code+'_SIZE');}parts.push(Buffer.from(value));}return Buffer.concat(parts,length);}
 catch(e){if(e.message===code+'_SIZE')throw e;throw Error(code+'_READ');}finally{reader.releaseLock();}
}
export async function probe({phase,key,bookOrder,audioOrder,transport=fetch}){
 require(['book','audio'].includes(phase),'PHASE_REQUIRED');
 require(typeof key==='string'&&/^[!-~]{32,128}$/.test(key),'KEY_REQUIRED');
 require(id(bookOrder)&&(phase==='book'||id(audioOrder)&&audioOrder!==bookOrder),'ORDER_ID_REQUIRED');
 const auth='Basic '+Buffer.from('preview:'+key).toString('base64'),checks=[];let requests=0;
 async function request(path,code,status,{anonymous=false,method='GET',range,limit=65536}={}){
  const url=new URL(path,ORIGIN);require(url.origin===ORIGIN&&!url.search&&!url.hash,'TARGET_INVALID');
  const headers={...(anonymous?{}:{Authorization:auth}),...(range?{Range:range}:{})};
  requests++;let r;
  try{r=await transport(url.href,{method,headers,redirect:'manual',signal:AbortSignal.timeout(15000)});}catch{throw Error('NETWORK_UNAVAILABLE');}
  if(r.status>=300&&r.status<400){await r.body?.cancel();throw Error('REDIRECT');}
  if(r.status!==status){await r.body?.cancel();throw Error(code+'_HTTP_'+r.status);}
  require(/(?:^|,|\s)no-store(?:$|,|\s)/i.test(r.headers.get('Cache-Control')||''),code+'_CACHE');
  const bytes=await bounded(r,limit,code);return {bytes,headers:r.headers};
 }
 async function json(path,code){const r=await request(path,code,200);try{return JSON.parse(r.bytes);}catch{throw Error(code+'_JSON');}}
 async function deny(path,code,status=401,anonymous=true){await request(path,code,status,{anonymous});checks.push(code);}
 async function exact(path,code,s){const r=await request(path,code,200,{limit:s.bytes});require(r.headers.get('Content-Type')?.split(';')[0]===s.type,code+'_TYPE');require(r.bytes.length===s.bytes&&sha(r.bytes)===s.sha,code+'_HASH');checks.push(code);return r.bytes;}
 async function order(path,code,pkg,expectedId){const v=await json(path,code);require(v.id===expectedId&&v.package_id===pkg&&v.state==='ASSEMBLED_TEST'&&v.mode==='SYNTHETIC_TEST'&&v.checkout_enabled===false&&v.release_allowed===false,code+'_STATE');if(pkg==='audio')require(v.personalized===false&&v.imported_preview===true,code+'_SCOPE');checks.push(code);}
 await deny('/api/health','ANONYMOUS_HEALTH');
 const health=await json('/api/health','HEALTH');require(health.status==='PRIVATE_PREVIEW'&&health.pages===13&&['generation_enabled','checkout_enabled','photo_upload_enabled','production_ready'].every(k=>health[k]===false),'HEALTH_SCOPE');checks.push('HEALTH');
 const catalog=await json('/api/packages','CATALOG');require(catalog.checkout_enabled===false&&catalog.currency==='MNT'&&catalog.catalog_version==='2026-12-10-v1'&&catalog.packages?.length===3&&Object.entries({book:19900,audio:25900,animation:39900}).every(([id,price])=>catalog.packages.some(p=>p.id===id&&p.price_mnt===price)),'CATALOG_SCOPE');checks.push('CATALOG');
 await deny('/download/book.epub','ANONYMOUS_BOOK');await exact('/download/book.epub','BOOK_EPUB',specs.book);
 await deny(BOOK+bookOrder+'/epub','ANONYMOUS_BOOK_ORDER');await order(BOOK+bookOrder,'BOOK_ORDER','book',bookOrder);await exact(BOOK+bookOrder+'/epub','BOOK_ORDER_EPUB',specs.book);
 if(phase==='book'){
  await deny(MEDIA+'narration','AUDIO_DISABLED',503,false);await deny(MEDIA+'video','VIDEO_DISABLED',503,false);
  await deny(AUDIO+bookOrder,'AUDIO_ORDER_DISABLED',503,false);
 }else{
  await deny(MEDIA+'video','VIDEO_DISABLED',404,false);await deny(AUDIO+bookOrder,'CROSS_PACKAGE_DENIED',404,false);
  await order(AUDIO+audioOrder,'AUDIO_ORDER','audio',audioOrder);
  for(const asset of ['readalong','narration']){
   const path=AUDIO+audioOrder+'/'+asset,code=asset.toUpperCase(),s=specs[asset];
   await deny(path,'ANONYMOUS_'+code);const bytes=await exact(path,code,s);
   const head=await request(path,code+'_HEAD',200,{method:'HEAD',limit:0});require(+head.headers.get('Content-Length')===s.bytes&&head.bytes.length===0,code+'_HEAD_LENGTH');checks.push(code+'_HEAD');
   if(asset==='narration'){const part=await request(path,'NARRATION_RANGE',206,{range:'bytes=24-63',limit:40});require(part.headers.get('Content-Range')==='bytes 24-63/'+s.bytes&&part.bytes.equals(bytes.subarray(24,64)),'NARRATION_RANGE_BYTES');checks.push('NARRATION_RANGE');}
  }
 }
 return {status:'PASS',scope:phase==='book'?'PRIVATE_BOOK_DELIVERY':'PRIVATE_AUDIO_ORDER_DELIVERY',checks,requests,mutations:0,production_ready:false};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 try{const result=await probe({phase:process.argv[2],key:process.env.PREVIEW_KEY,bookOrder:process.env.STORY_BOOK_ORDER_ID,audioOrder:process.env.STORY_AUDIO_ORDER_ID});console.log(JSON.stringify(result,null,2));}
 catch(e){console.error(JSON.stringify({status:'BLOCKED_OR_FAIL',reason:/^[A-Z0-9_]{1,100}$/.test(e.message)?e.message:'UNEXPECTED_ERROR',production_ready:false}));process.exitCode=1;}
}
