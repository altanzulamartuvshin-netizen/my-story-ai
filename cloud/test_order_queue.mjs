import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { orderStore } from './order_queue.mjs';

const schema = readFileSync(new URL('./order_queue.sql', import.meta.url), 'utf8');
const catalog = { catalog_version: '2026-12-10-v1', currency: 'MNT', checkout_enabled: false,
  packages: [{id:'book',price_mnt:19900},{id:'audio',price_mnt:25900},{id:'animation',price_mnt:39900}] };
const customer = {role:'customer',id:'a'.repeat(32)}, other = {role:'customer',id:'b'.repeat(32)};
const admin = {role:'admin',id:'c'.repeat(32)}, worker = {role:'worker',id:'d'.repeat(32)};
const key = n => n.toString(16).padStart(32,'0');
const sha = 'e'.repeat(64);
function fixture(t, enabled=true) {
  const dir=mkdtempSync(join(tmpdir(),'story-queue-')), path=join(dir,'test.db');
  const a=new DatabaseSync(path), b=new DatabaseSync(path);
  a.exec(schema); a.exec('PRAGMA busy_timeout=3000'); b.exec('PRAGMA busy_timeout=3000');
  t.after(()=>{a.close();b.close();rmSync(dir,{recursive:true,force:true});});
  // D1-shaped adapter; every SQL statement executes against real SQLite.
  const adapt=db=>({prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})});
  let time=1000;
  const open=db=>orderStore(adapt(db),{catalog,sandboxEnabled:enabled,clock:()=>time});
  return {s:open(a),otherStore:open(b),advance:ms=>{time+=ms;},raw:a};
}
test('disabled store cannot create or claim work',async t=>{
  const {s}=fixture(t,false);
  await assert.rejects(s.create(customer,key(1),'book'));
  await assert.rejects(s.claim(worker));
});
test('all three prices come from canonical catalog; checkout is never enabled',async t=>{
  const {s}=fixture(t);
  const rows=await Promise.all(catalog.packages.map((p,i)=>s.create(customer,key(i+1),p.id)));
  assert.deepEqual(rows.map(r=>r.price_mnt),[19900,25900,39900]);
  assert.ok(rows.every(r=>r.state==='AWAITING_SANDBOX_AUTH' && r.mode==='SYNTHETIC_TEST'));
  await assert.rejects(s.create(customer,key(8),'arbitrary'));
  await assert.rejects(s.create(customer,key(9),'book',500));
});
test('same owner and idempotency key cannot duplicate or change a purchase',async t=>{
  const {s,otherStore,raw}=fixture(t);
  const [a,b]=await Promise.all([s.create(customer,key(1),'book'),otherStore.create(customer,key(1),'book')]);
  assert.equal(a.id,b.id); assert.equal(raw.prepare('SELECT count(*) n FROM cloud_test_orders').get().n,1);
  await assert.rejects(s.create(customer,key(1),'audio'));
  assert.notEqual((await s.create(other,key(1),'book')).id,a.id);
});
test('customers cannot read other owners or authorize payment; input is bounded',async t=>{
  const {s}=fixture(t); const r=await s.create(customer,key(1),'book');
  assert.equal(await s.get(other,r.id),null);
  await assert.rejects(s.get(admin,r.id));
  await assert.rejects(s.authorize(customer,r.id,true));
  await assert.rejects(s.authorize(admin,r.id,false));
  await assert.rejects(s.create({...customer,id:'injection'},key(2),'book'));
  assert.equal((await s.get(customer,r.id)).state,'AWAITING_SANDBOX_AUTH');
  assert.equal(await s.claim(worker),null);
});
test('one sandbox authorization and one atomic claim across two connections',async t=>{
  const {s,otherStore}=fixture(t);const r=await s.create(customer,key(1),'audio');
  const results=await Promise.all([s.authorize(admin,r.id,true),otherStore.authorize(admin,r.id,true)]);
  assert.equal(results.filter(Boolean).length,1);
  const claims=await Promise.all([s.claim(worker),otherStore.claim(worker)]);
  assert.equal(claims.filter(Boolean).length,1);
  const view=await s.get(customer,r.id);assert.equal(view.state,'RUNNING');
  assert.equal('claim_token' in view,false);
});
test('wrong worker or token cannot complete, valid claim is single-use and never commercial',async t=>{
  const {s}=fixture(t);const r=await s.create(customer,key(1),'animation');
  await s.authorize(admin,r.id,true);const j=await s.claim(worker);
  assert.equal(await s.complete({...worker,id:'f'.repeat(32)},j.id,j.claim_token,sha),null);
  assert.equal(await s.complete(worker,j.id,key(99),sha),null);
  await assert.rejects(s.complete(worker,j.id,j.claim_token,'bad'));
  const done=await s.complete(worker,j.id,j.claim_token,sha);
  assert.equal(done.state,'ASSEMBLED_TEST');assert.equal(done.release_allowed,false);
  assert.equal(await s.complete(worker,j.id,j.claim_token,sha),null);
});
test('expired claims are interrupted, never automatically repeated or published',async t=>{
  const {s,otherStore,advance}=fixture(t);const r=await s.create(customer,key(1),'book');
  await s.authorize(admin,r.id,true);const j=await s.claim(worker);advance(60000);
  assert.equal(await otherStore.complete(worker,j.id,j.claim_token,sha),null);
  assert.equal(await otherStore.claim(worker),null);
  assert.equal(await s.get(customer,r.id).then(x=>x.state),'INTERRUPTED');
  assert.equal(await s.authorize(admin,r.id,true),null);
});
test('catalog rollout preserves old idempotent receipts and prices, new orders use new quotes',async t=>{
 const {s,raw}=fixture(t);const old=await s.create(customer,key(1),'book');
 const newCatalog={...catalog,catalog_version:'2026-12-17-hero-preview-v1',packages:[{id:'book',price_mnt:9900},{id:'audio',price_mnt:19900},{id:'animation',price_mnt:39900}]};
 const db={prepare:sql=>({bind:(...args)=>({first:async()=>raw.prepare(sql).get(...args)??null})})};
 const upgraded=orderStore(db,{catalog:newCatalog,sandboxEnabled:true,clock:()=>1000});
 assert.deepEqual(await upgraded.create(customer,key(1),'book'),old);
 const fresh=await upgraded.create(customer,key(2),'book');assert.equal(fresh.price_mnt,9900);assert.equal(fresh.catalog_version,newCatalog.catalog_version);
 await assert.rejects(upgraded.create(customer,key(1),'audio'));
 raw.prepare('UPDATE cloud_test_orders SET price_mnt=1 WHERE id=?').run(old.id);
 await assert.rejects(upgraded.create(customer,key(1),'book'));
});
