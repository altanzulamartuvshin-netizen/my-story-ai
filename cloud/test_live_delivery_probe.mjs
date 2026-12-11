import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {probe,ORIGIN} from './live_delivery_probe.mjs';
const build=process.env.STORY_PROBE_BUILD;
const fixtures=process.env.STORY_OPERATOR_FIXTURES;
const key='test-only-012345678901234567890123456789';
const hash=b=>createHash('sha256').update(b).digest('hex');
const manifest={schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets:{readalong:{bytes:1669069,sha256:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76'},narration:{bytes:5760044,sha256:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09'},video:{bytes:33700804,sha256:'5aaf9e98604146d7021b84bcef2f576dc2d82eb5dcaf5d8bdfa0403023b60f2c'}}};
async function setup(t,audio=false){
 const app=(await import(pathToFileURL(join(build,'entry.mjs')).href)).default;
 const db=new DatabaseSync(':memory:');t.after(()=>db.close());db.exec(readFileSync(process.env.STORY_PROBE_SCHEMA,'utf8'));
 const objects=new Map();
 if(audio)for(const [id,file] of [['readalong','readalong.epub'],['narration','narration.wav']]){
  const b=readFileSync(join(fixtures,file));assert.equal(hash(b),manifest.assets[id].sha256);objects.set('private-preview/'+hash(b)+'/'+id,b);
 }
 const meta=k=>{const b=objects.get(k);return b?{key:k,size:b.length,checksums:{sha256:Uint8Array.from(createHash('sha256').update(b).digest()).buffer}}:null;};
 const env={PREVIEW_KEY:key,ORDER_SANDBOX_ENABLED:'1',MEDIA_PREVIEW_ENABLED:'0',MEDIA_AUDIO_PREVIEW_ENABLED:audio?'1':'0',AUDIO_ORDER_SANDBOX_ENABLED:audio?'1':'0',MEDIA_PREVIEW_MANIFEST:JSON.stringify(manifest),MEDIA_BUCKET:{async head(k){return meta(k);},async get(k,{range}={}){const h=meta(k);if(!h)return null;const b=objects.get(k);return {...h,range,body:new Blob([range?b.subarray(range.offset,range.offset+range.length):b]).stream()};}},ORDER_DB:{prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})}};
 const auth='Basic '+Buffer.from('preview:'+key).toString('base64');
 const create=async id=>{const r=await app.fetch(new Request(ORIGIN+'/api/sandbox/'+id+'-orders',{method:'POST',headers:{Authorization:auth,Origin:ORIGIN,'Content-Type':'application/json'},body:'{"slot":1}'}),env);assert.equal(r.status,201);return (await r.json()).id;};
 const bookOrder=await create('book'),audioOrder=audio?await create('audio'):undefined;
 const calls=[];const transport=async (url,opts)=>{assert.equal(new URL(url).origin,ORIGIN);assert.ok(['GET','HEAD'].includes(opts.method));assert.equal(opts.redirect,'manual');calls.push(opts.method);return app.fetch(new Request(url,opts),env);};
 return {transport,bookOrder,audioOrder,objects,calls,count:()=>db.prepare('SELECT count(*) n FROM cloud_test_orders').get().n};
}
test('book phase checks real generated handler, auth, catalog and existing exact EPUB; no writes',{skip:!build},async t=>{const f=await setup(t);const r=await probe({phase:'book',key,bookOrder:f.bookOrder,transport:f.transport});assert.equal(r.status,'PASS');assert.equal(r.scope,'PRIVATE_BOOK_DELIVERY');assert.equal(f.count(),1);assert.equal(r.requests,f.calls.length);assert.ok(r.checks.includes('BOOK_ORDER_EPUB'));});
test('audio phase checks both archived assets and range via actual generated handler; no writes',{skip:!build||!fixtures},async t=>{const f=await setup(t,true);const r=await probe({phase:'audio',key,bookOrder:f.bookOrder,audioOrder:f.audioOrder,transport:f.transport});assert.equal(r.status,'PASS');assert.equal(r.scope,'PRIVATE_AUDIO_ORDER_DELIVERY');assert.equal(f.count(),2);assert.ok(r.checks.includes('NARRATION_RANGE'));});
test('missing key or invalid order id rejected before network',async()=>{let calls=0;const transport=async()=>{calls++;throw Error('unexpected');};await assert.rejects(probe({phase:'book',key:'short',transport}),/KEY_REQUIRED/);await assert.rejects(probe({phase:'audio',key,audioOrder:'../x',transport}),/ORDER_ID_REQUIRED/);assert.equal(calls,0);});
test('redirect fails closed and cannot transmit key elsewhere',async()=>{let calls=0;await assert.rejects(probe({phase:'book',key,bookOrder:'a'.repeat(32),transport:async()=>{calls++;return new Response(null,{status:302,headers:{Location:'https://other.test'}});}}),/REDIRECT/);assert.equal(calls,1);});
test('anonymous access unexpectedly allowed fails before any authenticated request',async()=>{let calls=0;await assert.rejects(probe({phase:'book',key,bookOrder:'a'.repeat(32),transport:async(_,o)=>{calls++;assert.equal(o.headers.Authorization,undefined);return new Response('oops');}}),/ANONYMOUS/);assert.equal(calls,1);});
test('corrupt exact asset fails and redacted transport errors never leak credentials',{skip:!build||!fixtures},async t=>{const f=await setup(t,true);const target=[...f.objects.keys()].find(k=>k.endsWith('/narration'));f.objects.set(target,Buffer.alloc(5760044));await assert.rejects(probe({phase:'audio',key,bookOrder:f.bookOrder,audioOrder:f.audioOrder,transport:f.transport}),/NARRATION/);await assert.rejects(probe({phase:'book',key,bookOrder:f.bookOrder,transport:async()=>{throw Error(key);}}),e=>e.message==='NETWORK_UNAVAILABLE'&&!e.message.includes(key));});
