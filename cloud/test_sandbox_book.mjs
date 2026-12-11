import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { sandboxFetch } from './sandbox_book.mjs';
import { orderStore } from './order_queue.mjs';

const schema=readFileSync(new URL('./order_queue.sql',import.meta.url),'utf8');
const catalog={catalog_version:'2026-12-10-v1',currency:'MNT',checkout_enabled:false,packages:[{id:'book',price_mnt:19900},{id:'audio',price_mnt:25900},{id:'animation',price_mnt:39900}]};
const base='https://preview.example';
const path='/api/sandbox/book-orders';
const auth='Basic test-only';
const epubBytes=Buffer.from('UEsDBBQAAAAAAG4ei11vYassFAAAABQAAAAIAAAAbWltZXR5cGVhcHBsaWNhdGlvbi9lcHViK3ppcFBLAwQUAAAACABuHotdrJMVp5cAAADcAAAAFgAAAE1FVEEtSU5GL2NvbnRhaW5lci54bWxVjsEKwjAQRH8l5Cpt9BqSFATvXvyANd1qMMkuSSr69xaRqreBmXkzZnikKO5YaqBs5a7fysEZT7lByFjE4uZq5VyyJqih6gwJq25eE2Meyc8Jc9PvmF5r8p/oTCFqU4hYv1JMc4wdQ7taeTie9orB3+CCPfEkRcIxQNeejFYCcwwe2sJThGeu3Se6WWalckb94NV6wr0AUEsDBBQAAAAIAG4ei125mYAbMQEAADcCAAAQAAAARVBVQi9wYWNrYWdlLm9wZo2SzW6EIBSFX4WwbRS1SZsYZV5iVt0RuI43FaRwnXHevohTp901IeHnnPPlQOhOq53YFULE2fW8Lit+kp1X+lNdgCXNxZ6PRL4V4na7lWj8UM7hIpqqehezH/gz/JrCbHH4tUCBBhzhgBB6jobLzgIpo0jtzNboA+uXMGWk0QImsCkYRV3WIqWMbp8khmaHLcG18e5oBEJdEETqxB9nDhLSBPKcVDbgSkuA7NqPN8Ok3GVJ15TWZeXY57LMh9lDoHvPjSYINrZ2Nhs+NWiq5q2om6Kuz1XV5vHRiS0m92m7auIoh0MqIDsksLm/U1fOxgBDXpbrSHbizIJBVdDdQ8+V9xNqRelNRZZf1s3yqIMQd4j4BfU/SJ/q/58ptrJHxejRwQ5NrMTdidn10MTjY8hvUEsDBBQAAAAIAG4ei13s/pcqlgAAANcAAAAOAAAARVBVQi9uYXYueGh0bWxVzlEOgyAMgOGrGA5g3fawaGpfdoVdAGcVExQi3dDbD8bTXkiafv0DGlltdax2C70yIr4DiDHW8Va7fYZL27ZwZKMK6ti/hz+5jH762WvT3MH5oAgN65FQFrFMD7cJbxIQyoxQtoMbT8JNf6qc7OT03Ctxr3TuLKFdCHVldp565fXMdfkFPTkIgk6ZLCBTSJH0liBkRl9QSwMEFAAAAAgAbh6LXfBryadfAAAAcgAAAA8AAABFUFVCL3BhZ2UueGh0bWwlzEEKgCAQheGriAdwiFbGNMtO0AUKJQVNqQn19hXuHnyPHx3HIGoM5z1Lx5wngFKKKqNK1wGD1hrq/5GEzm6GkD0HS6u9GaFvhC57Mo0w0+IrP5cV6QwNIX/eBf4OvVBLAQIUAxQAAAAAAG4ei11vYassFAAAABQAAAAIAAAAAAAAAAAAAACAAQAAAABtaW1ldHlwZVBLAQIUAxQAAAAIAG4ei12skxWnlwAAANwAAAAWAAAAAAAAAAAAAACAAToAAABNRVRBLUlORi9jb250YWluZXIueG1sUEsBAhQDFAAAAAgAbh6LXbmZgBsxAQAANwIAABAAAAAAAAAAAAAAAIABBQEAAEVQVUIvcGFja2FnZS5vcGZQSwECFAMUAAAACABuHotd7P6XKpYAAADXAAAADgAAAAAAAAAAAAAAgAFkAgAARVBVQi9uYXYueGh0bWxQSwECFAMUAAAACABuHotd8GvJp18AAAByAAAADwAAAAAAAAAAAAAAgAEmAwAARVBVQi9wYWdlLnhodG1sUEsFBgAAAAAFAAUAMQEAALIDAAAAAA==','base64');
const data={catalog,fixture:{origin:'MANUALLY_EDITED_SYNTHETIC'},epubBase64:epubBytes.toString('base64')};
// Test double for the existing preview health authentication boundary.
const preview=async req=>new Response('preview',{status:req.headers.get('Authorization')===auth?200:401});
function fixture(t){
  const dir=mkdtempSync(join(tmpdir(),'story-sandbox-')), file=join(dir,'ledger.db');
  const a=new DatabaseSync(file),b=new DatabaseSync(file);a.exec(schema);
  t.after(()=>{a.close();b.close();rmSync(dir,{recursive:true,force:true});});
  const adapt=db=>({prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})});
  const env={ORDER_SANDBOX_ENABLED:'1',ORDER_DB:adapt(a)};
  const env2={...env,ORDER_DB:adapt(b)};
  const send=(p=path,{method='GET',body,origin=base,authorization=auth,settings=env,payload=data}={})=>sandboxFetch(new Request(base+p,{method,headers:{...(authorization?{Authorization:authorization}:{}),...(method==='POST'?{'Content-Type':'application/json',Origin:origin}:{})},...(body===undefined?{}:{body:JSON.stringify(body)})}),settings,payload,preview);
  return {a,env,env2,send};
}
const post=(slot,extra={})=>({method:'POST',body:{slot},...extra});
const count=db=>db.prepare('SELECT count(*) n FROM cloud_test_orders').get().n;

test('sandbox is off by default and cannot bypass existing preview authentication',async t=>{
  const {send,a,env}=fixture(t);
  assert.equal((await send(path,post(1,{settings:{...env,ORDER_SANDBOX_ENABLED:'0'}}))).status,503);
  assert.equal((await send(path,post(1,{authorization:''}))).status,401);
  assert.equal((await send(path,post(1,{authorization:'bad'}))).status,401);
  assert.equal(count(a),0);
});
test('cross-origin, non-book, extra fields and out-of-range slots cannot write',async t=>{
  const {send,a}=fixture(t);
  assert.equal((await send(path,post(1,{origin:'https://other.example'}))).status,403);
  for(const body of [{slot:0},{slot:11},{slot:1,price_mnt:1},{slot:1,package_id:'animation'},{slot:1,photo:'fake'},null])assert.equal((await send(path,{method:'POST',body})).status,400);
  assert.equal((await send(path,{method:'POST',body:{slot:1,extra:'x'.repeat(2000)}})).status,413);
  assert.equal(count(a),0);
});
test('one private book order flows through sandbox authorization, exact claim and hash-bound EPUB download',async t=>{
  const {send,a}=fixture(t);
  const response=await send(path,post(1));assert.equal(response.status,201);
  const order=await response.json();assert.equal(order.price_mnt,19900);assert.equal(order.state,'ASSEMBLED_TEST');assert.equal(order.release_allowed,false);assert.equal(order.checkout_enabled,false);
  const detail=await send(path+'/'+order.id);assert.equal(detail.status,200);assert.equal((await detail.json()).id,order.id);
  const download=await send(path+'/'+order.id+'/epub');assert.equal(download.status,200);assert.equal(download.headers.get('Content-Type'),'application/epub+zip');assert.match(download.headers.get('Cache-Control'),/no-store/);assert.deepEqual(Buffer.from(await download.arrayBuffer()),epubBytes);
  assert.equal((await send(path+'/'+order.id+'/epub',{authorization:''})).status,401);
  const hash=Buffer.from(await crypto.subtle.digest('SHA-256',epubBytes)).toString('hex');assert.equal(a.prepare('SELECT manifest_sha256 FROM cloud_test_orders WHERE id=?').get(order.id).manifest_sha256,hash);
});
test('repeated concurrent same-slot requests cannot create or assemble a duplicate',async t=>{
  const {send,env2,a}=fixture(t);
  const [x,y]=await Promise.all([send(path,post(2)),send(path,post(2,{settings:env2}))]);
  assert.ok([200,201,202].includes(x.status));assert.ok([200,201,202].includes(y.status));
  const p=await x.json(),q=await y.json();assert.equal(p.id,q.id);assert.equal(count(a),1);
  const z=await send(path,post(2));assert.equal(z.status,200);assert.equal((await z.json()).state,'ASSEMBLED_TEST');
});
test('unrelated queued audio is never claimed by the book sandbox',async t=>{
  const {send,env,a}=fixture(t);
  const s=orderStore(env.ORDER_DB,{catalog,sandboxEnabled:true});const customer={role:'customer',id:'c'.repeat(32)},admin={role:'admin',id:'a'.repeat(32)};
  const audio=await s.create(customer,'b'.repeat(32),'audio');await s.authorize(admin,audio.id,true);
  const r=await send(path,post(3));assert.equal(r.status,201);assert.equal((await r.json()).state,'ASSEMBLED_TEST');assert.equal(a.prepare('SELECT state FROM cloud_test_orders WHERE id=?').get(audio.id).state,'QUEUED');
});
test('missing or changed EPUB never authorizes delivery or overwrites completed receipt',async t=>{
  const {send,a}=fixture(t);assert.equal((await send(path,post(1,{payload:{...data,epubBase64:'invalid'}}))).status,503);assert.equal(count(a),0);
  const r=await send(path,post(1));const {id}=await r.json();const changed=Buffer.concat([epubBytes,Buffer.from('x')]);
  assert.equal((await send(path+'/'+id+'/epub',{payload:{...data,epubBase64:changed.toString('base64')}})).status,409);
  assert.equal((await send(path,post(1,{payload:{...data,epubBase64:changed.toString('base64')}}))).status,409);
  assert.equal(count(a),1);
});
test('interrupted claims are not replayed; unknown routes and methods stay closed',async t=>{
  const {send,a}=fixture(t);const r=await send(path,post(1));const {id}=await r.json();
  // Explicitly simulate an interrupted persisted order, not a real provider failure.
  a.prepare("UPDATE cloud_test_orders SET state='INTERRUPTED',manifest_sha256=NULL WHERE id=?").run(id);
  assert.equal((await send(path,post(1))).status,409);assert.equal((await send(path+'/'+id+'/epub')).status,409);
  assert.equal((await send(path+'/unknown')).status,404);assert.equal((await send(path,{method:'DELETE'})).status,405);
});
