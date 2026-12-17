import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {handle} from './worker.mjs';
const catalog = JSON.parse(execFileSync('python', ['-c', 'import json, pricing_catalog; print(json.dumps(pricing_catalog.public_catalog()))'], {encoding:'utf8',cwd:new URL('../',import.meta.url)}));
const key='synthetic-test-key-not-a-real-secret-123';
const origin='https://story.test';
const req=(path='/',auth=true,method='GET')=>new Request(origin+path,{method,headers:auth?{Authorization:'Basic '+btoa('preview:'+key)}:{}});
const env={PREVIEW_KEY:key};
const page=async(data=catalog)=>{
 const r=await handle(req(),env,{catalog:data}); assert.equal(r.status,200); return r.text();
};
test('preview title and all three provisional prices agree with the source catalog',async()=>{
 const html=await page();assert.match(html,/<title>MY STORY HERO<\/title>/);assert.match(html,/<h1>Би өөрөө үлгэрийн баатар<\/h1>/);
 for(const price of ['9,900','19,900','39,900'])assert.ok(html.includes(`>${price}₮<`));
});
test('each upgrade is labeled and rendered from the versioned quote catalog',async()=>{
 const html=await page();
 for(const [a,b,n] of [['book','audio',10000],['audio','animation',20000],['book','animation',30000]]){
  assert.ok(html.includes(`data-upgrade="${a}:${b}"`));assert.ok(html.includes(`${n.toLocaleString('en-US')}₮`));
 }
 const other=structuredClone(catalog); other.packages[0].price_mnt=8000; other.upgrades=other.upgrades.map(q=>({...q,amount_mnt:other.packages.find(p=>p.id===q.to_package).price_mnt-other.packages.find(p=>p.id===q.from_package).price_mnt}));
 assert.ok((await page(other)).includes('11,900₮'));
});
test('private auth and disabled checkout remain enforced',async()=>{
 assert.equal((await handle(req('/',false),env,{catalog})).status,401);
 assert.equal((await handle(req(),{}, {catalog})).status,503);
 assert.equal((await handle(req('/','yes','POST'),env,{catalog})).status,405);
 const response=await handle(req('/api/health'),env,{catalog});const health=await response.json();assert.equal(health.checkout_enabled,false);assert.equal(health.production_ready,false);assert.equal(health.photo_upload_enabled,false);assert.equal(health.generation_enabled,false);assert.match(response.headers.get('Cache-Control'),/no-store/);
 const data=await (await handle(req('/api/packages'),env,{catalog})).json();assert.equal(data.checkout_enabled,false);assert.ok(data.upgrades.every(q=>q.quote_only===true));
});
