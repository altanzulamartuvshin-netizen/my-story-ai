import test from 'node:test';
import {Script} from 'node:vm';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { sandboxIntakeFetch } from './sandbox_intake.mjs';
import { sandboxFetch } from './sandbox_book.mjs';
import epubBase64 from './generated/synthetic-epub-data.mjs';
import { prepareRequest } from './worker.mjs';
const base='https://preview.example', auth='Basic test-only';
const profile={fictional:true,age:5,gender:'unspecified',temperament:'curious',interest:'animals'};
const catalog={catalog_version:'2026-12-10-v1',currency:'MNT',checkout_enabled:false,packages:[{id:'book',price_mnt:19900},{id:'audio',price_mnt:25900},{id:'animation',price_mnt:39900}]};
function fixture(t){
 const db=new DatabaseSync(':memory:');t.after(()=>db.close());db.exec(readFileSync(new URL('./order_queue.sql',import.meta.url),'utf8'));
 const data={catalog,fixture:{origin:'MANUALLY_EDITED_SYNTHETIC'},epubBase64};
 const env={ORDER_SANDBOX_ENABLED:'1',ORDER_DB:{prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})}};
 const gate=async req=>new Response('gate',{status:req.headers.get('Authorization')===auth?200:401});
 // Test double only for the existing auth gate; real queue and profile validation.
 const send=(path='/api/sandbox/intake',{method='POST',body={slot:1,profile},origin=base,authorization=auth,contentType='application/json',settings=env}={})=>sandboxIntakeFetch(new Request(base+path,{method,headers:{Origin:origin,'Content-Type':contentType,...(authorization?{Authorization:authorization}:{})},...(method==='POST'?{body:JSON.stringify(body)}:{})}),settings,data,gate,prepareRequest,sandboxFetch);
 return {send,db,env,count:()=>db.prepare('SELECT count(*) n FROM cloud_test_orders').get().n,data};
}
test('existing private authentication, disabled sandbox, origin, content type and bounded payload',async t=>{const {send,count,env}=fixture(t);assert.equal((await send('/sandbox',{method:'GET',authorization:''})).status,401);assert.equal((await send(undefined,{authorization:''})).status,401);assert.equal((await send(undefined,{settings:{...env,ORDER_SANDBOX_ENABLED:'0'}})).status,503);assert.equal((await send(undefined,{origin:'https://other.example'})).status,403);assert.equal((await send(undefined,{contentType:'text/plain'})).status,415);assert.equal((await send(undefined,{body:{profile,slot:1,extra:'x'.repeat(2000)}})).status,413);assert.equal(count(),0);});
test('reject real data, unknown fields, invalid age, non-fictional profile and slot before write',async t=>{const {send,count}=fixture(t);for(const body of [{slot:1,profile:{...profile,name:'x'}},{slot:1,profile:{...profile,fictional:false}},{slot:1,profile:{...profile,age:11}},{slot:1,profile:{...profile,interest:'bad'}},{slot:0,profile},{slot:11,profile},{slot:1,profile,photo:'x'},{slot:1,profile:null}])assert.equal((await send(undefined,{body})).status,400);assert.equal(count(),0);});
test('real fixture bytes, synthetic profile, existing ledger, idempotent repeat and hash-bound download',async t=>{const {send,count,data,db}=fixture(t);let res=await send();assert.equal(res.status,201);const order=await res.json();assert.equal(order.state,'ASSEMBLED_TEST');assert.equal(order.release_allowed,false);assert.equal(order.price_mnt,19900);assert.equal(order.profile_saved,false);assert.equal(order.personalized,false);res=await send();assert.equal(res.status,200);assert.equal((await res.json()).id,order.id);assert.equal(count(),1);const sha=Buffer.from(await crypto.subtle.digest('SHA-256',Buffer.from(data.epubBase64,'base64'))).toString('hex');assert.equal(db.prepare('SELECT manifest_sha256 FROM cloud_test_orders').get().manifest_sha256,sha);});
test('private UI does not accept real photo or free text, and routes remain isolated',async t=>{const {send,count}=fixture(t);const res=await send('/sandbox',{method:'GET'});assert.equal(res.status,200);assert.match(res.headers.get('Content-Security-Policy'),/connect-src 'self'/);assert.match(res.headers.get('X-Robots-Tag'),/noindex/);const html=await res.text();assert.match(html,/id="age"/);assert.match(html,/id="slot"/);assert.doesNotMatch(html,/type="file"|type="text"|localStorage/);assert.equal(await send('/other',{method:'GET'}),null);assert.equal(count(),0);});

test('rendered inline JavaScript parses before binding the submit handler',async t=>{const {send}=fixture(t);const res=await send('/sandbox',{method:'GET'});assert.equal(res.status,200);const html=await res.text();const scripts=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)];assert.equal(scripts.length,1);assert.doesNotThrow(()=>new Script(scripts[0][1]));});
