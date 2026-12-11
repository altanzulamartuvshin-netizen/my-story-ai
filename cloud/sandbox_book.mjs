// Operator-only synthetic book exercise; no customer auth, payments, uploads or AI.
import {orderStore} from './order_queue.mjs';
const root='/api/sandbox/book-orders';
const customer={role:'customer',id:'0'.repeat(32)}, admin={role:'admin',id:'1'.repeat(32)}, worker={role:'worker',id:'2'.repeat(32)};
const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"};
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{...headers,'Content-Type':'application/json; charset=utf-8'}});
const error=(code,status)=>json({error:code},status);
const validId=id=>/^[a-f0-9]{32}$/.test(id);
async function artifact(data){
  const s=data?.epubBase64;
  if(data?.fixture?.origin!=='MANUALLY_EDITED_SYNTHETIC'||typeof s!=='string'||s.length>1000000||!s.startsWith('UEsDB'))throw Error('FIXTURE');
  const raw=atob(s);
  if(raw.slice(0,4)!=='PK\x03\x04'||btoa(raw)!==s)throw Error('FIXTURE');
  const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
  const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
  return {bytes,sha};
}
async function input(req){
  if(req.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json')return {error:415};
  const reader=req.body?.getReader();if(!reader)return {error:400};
  let size=0;const pieces=[];
  try{
    while(true){const {value,done}=await reader.read();if(done)break;size+=value.byteLength;if(size>1024){await reader.cancel();return {error:413};}pieces.push(value);}
    const bytes=new Uint8Array(size);let offset=0;for(const piece of pieces){bytes.set(piece,offset);offset+=piece.length;}
    const b=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    if(!b||typeof b!=='object'||Object.keys(b).join(',')!=='slot'||!Number.isInteger(b.slot)||b.slot<1||b.slot>10)return {error:400};
    return {slot:b.slot};
  }catch{return {error:400};}finally{reader.releaseLock();}
}
export async function sandboxFetch(request,env,data,previewHandler){
  const url=new URL(request.url), path=url.pathname;
  if(path!==root&&!path.startsWith(root+'/'))return previewHandler(request,env,data);
  if(url.protocol!=='https:')return error('HTTPS_REQUIRED',403);
  // Reuse the existing preview's actual auth gate. All sandbox roles below are
  // fixed fictional test identities, never derived from client input.
  const probe=new Request(new URL('/api/health',url),{headers:{Authorization:request.headers.get('Authorization')||''}});
  const gate=await previewHandler(probe,env,data);
  if(gate.status!==200)return gate;
  if(env?.ORDER_SANDBOX_ENABLED!=='1'||!env.ORDER_DB)return error('SANDBOX_DISABLED',503);
  try{
    const store=orderStore(env.ORDER_DB,{catalog:data.catalog,sandboxEnabled:true});
    if(path===root){
      if(request.method!=='POST')return error('METHOD_NOT_ALLOWED',405);
      if(request.headers.get('Origin')!==url.origin)return error('ORIGIN_REQUIRED',403);
      const body=await input(request);if(body.error)return error('INVALID_INPUT',body.error);
      let book;try{book=await artifact(data);}catch{return error('FIXTURE_UNAVAILABLE',503);}
      const key=body.slot.toString(16).padStart(32,'0');
      let order=await store.create(customer,key,'book');
      if(order.state==='AWAITING_SANDBOX_AUTH')await store.authorize(admin,order.id,true);
      if(['AWAITING_SANDBOX_AUTH','QUEUED','RUNNING'].includes(order.state)){
        const claim=await store.claim(worker,order.id);
        if(claim){const done=await store.complete(worker,claim.id,claim.claim_token,book.sha);if(done)return json(done,201);}
      }
      order=await store.get(customer,order.id);
      if(order.state==='ASSEMBLED_TEST')return await store.assembly(customer,order.id)===book.sha?json(order):error('ARTIFACT_CHANGED',409);
      if(order.state==='INTERRUPTED')return error('RECONCILIATION_REQUIRED',409);
      return json(order,202);
    }
    const parts=path.slice(root.length+1).split('/');
    if(!validId(parts[0])||parts.length>2||(parts.length===2&&parts[1]!=='epub'))return error('NOT_FOUND',404);
    if(request.method!=='GET')return error('METHOD_NOT_ALLOWED',405);
    const order=await store.get(customer,parts[0]);
    if(!order||order.package_id!=='book')return error('NOT_FOUND',404);
    if(parts.length===1)return json(order);
    if(order.state!=='ASSEMBLED_TEST')return error('ARTIFACT_NOT_READY',409);
    let book;try{book=await artifact(data);}catch{return error('FIXTURE_UNAVAILABLE',503);}
    if(await store.assembly(customer,order.id)!==book.sha)return error('ARTIFACT_CHANGED',409);
    return new Response(book.bytes,{headers:{...headers,'Content-Type':'application/epub+zip','Content-Disposition':'attachment; filename="synthetic-preview.epub"'}});
  }catch{return error('SANDBOX_UNAVAILABLE',503);}
}
