import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import { createHash, randomBytes } from 'node:crypto';
import JSZip from './vendor/jszip.cjs';

const base='https://story.test';
const path='/api/sandbox/book-orders';
const key=randomBytes(32).toString('hex');
const auth='Basic '+Buffer.from('preview:'+key).toString('base64');
const hash=b=>createHash('sha256').update(b).digest('hex');
const dbAdapter=db=>({prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})});
const make=(p,{method='GET',authorization=auth,slot,origin=base}={})=>new Request(base+p,{method,headers:{...(authorization?{Authorization:authorization}:{}),...(method==='POST'?{Origin:origin,'Content-Type':'application/json'}:{})},...(slot===undefined?{}:{body:JSON.stringify({slot})})});

test('both full build modes have the exact same 13-page EPUB and real preview auth; sandbox persists 10 orders',async t=>{
  const root=mkdtempSync(join(tmpdir(),'story-full-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  const standard=join(root,'standard'), sandbox=join(root,'sandbox');
  execFileSync('python3',['cloud/build_preview.py',standard]);
  execFileSync('python3',['cloud/build_preview.py',sandbox,'--order-sandbox']);
  const expected=readFileSync(join(standard,'example.epub'));
  assert.deepEqual(readFileSync(join(sandbox,'example.epub')),expected);
  const zip=await JSZip.loadAsync(expected,{checkCRC32:true});
  assert.equal(await zip.file('mimetype').async('string'),'application/epub+zip');
  const opf=await zip.file('EPUB/package.opf').async('string');
  assert.equal((opf.match(/<itemref\b/g)||[]).length,13);
  for(let i=0;i<13;i++){
    const n=String(i).padStart(2,'0');
    assert.ok(zip.file('EPUB/image-'+n+'.svg'));
    assert.ok(zip.file('EPUB/page-'+n+'.xhtml'));
  }
  const normal=(await import(pathToFileURL(join(standard,'entry.mjs')).href)).default;
  const app=(await import(pathToFileURL(join(sandbox,'entry.mjs')).href)).default;
  const dbPath=join(root,'orders.sqlite');
  const db=new DatabaseSync(dbPath);db.exec(readFileSync('cloud/order_queue.sql','utf8'));
  const other=new DatabaseSync(dbPath);
  let closed=false;t.after(()=>{if(!closed){db.close();other.close();}});
  const env={PREVIEW_KEY:key,ORDER_SANDBOX_ENABLED:'1',ORDER_DB:dbAdapter(db)};
  const env2={...env,ORDER_DB:dbAdapter(other)};
  for(const entry of [normal,app]){
    for(const p of ['/','/reader','/api/health','/api/packages','/download/book.epub']){
      assert.equal((await entry.fetch(make(p,{authorization:''}),env)).status,401,p);
      assert.equal((await entry.fetch(make(p,{authorization:'Basic wrong'}),env)).status,401,p);
      assert.equal((await entry.fetch(make(p),{})).status,503,p);
      const r=await entry.fetch(make(p),env);assert.equal(r.status,200,p);assert.match(r.headers.get('Cache-Control'),/no-store/);
    }
    const book=await entry.fetch(make('/download/book.epub'),env);
    assert.deepEqual(Buffer.from(await book.arrayBuffer()),expected);
    const reader=await (await entry.fetch(make('/reader'),env)).text();
    const payload=JSON.parse(reader.match(/<script id="bookData" type="application\/json">(.*?)<\/script>/s)[1]);
    assert.equal(payload.pages.length,13);
    for(let i=0;i<13;i++)assert.equal(decodeURIComponent(payload.pages[i].src.slice('data:image/svg+xml,'.length)),await zip.file('EPUB/image-'+String(i).padStart(2,'0')+'.svg').async('string'));
  }
  assert.equal((await normal.fetch(make('/api/private-media/video'),env)).status,404);
  assert.equal((await app.fetch(make('/api/private-media/video'),env)).status,503);
  assert.equal((await app.fetch(make('/api/private-media/video',{authorization:''}),env)).status,401);
  assert.equal((await normal.fetch(make(path,{method:'POST',slot:1}),env)).status,405);
  assert.equal((await app.fetch(make(path,{method:'POST',slot:1}),{...env,ORDER_SANDBOX_ENABLED:'0'})).status,503);
  assert.equal((await app.fetch(make(path,{method:'POST',slot:1,authorization:''}),env)).status,401);
  assert.equal((await app.fetch(make(path,{method:'POST',slot:1,origin:'https://wrong.test'}),env)).status,403);
  assert.equal(db.prepare('SELECT count(*) AS n FROM cloud_test_orders').get().n,0);
  const start=performance.now();
  const results=await Promise.all(Array.from({length:20},(_,i)=>app.fetch(make(path,{method:'POST',slot:(i%10)+1}),i%2?env:env2)));
  for(const r of results)assert.ok([200,201,202].includes(r.status),String(r.status));
  const orders=await Promise.all(results.map(r=>r.json()));
  assert.equal(new Set(orders.map(o=>o.id)).size,10);
  for(const row of db.prepare('SELECT * FROM cloud_test_orders').all()){
    assert.equal(row.state,'ASSEMBLED_TEST');assert.equal(row.manifest_sha256,hash(expected));
    const r=await app.fetch(make(path+'/'+row.id+'/epub'),env2);assert.equal(r.status,200);assert.deepEqual(Buffer.from(await r.arrayBuffer()),expected);
    assert.equal((await app.fetch(make(path+'/'+row.id+'/epub',{authorization:''}),env2)).status,401);
  }
  const elapsed=performance.now()-start;
  db.close();other.close();closed=true;
  const restarted=new DatabaseSync(dbPath);t.after(()=>restarted.close());
  const saved=await app.fetch(make(path,{method:'POST',slot:1}),{...env,ORDER_DB:dbAdapter(restarted)});
  assert.equal(saved.status,200);assert.equal((await saved.json()).id,orders[0].id);
  assert.equal(restarted.prepare('SELECT count(*) AS n FROM cloud_test_orders').get().n,10);
  console.log(JSON.stringify({scope:'Node Worker entry with real SQLite adapter; not D1 deployment',pages:13,bytes:expected.length,sha256:hash(expected),requests:20,unique_orders:10,local_elapsed_ms:Math.round(elapsed*100)/100,provider_calls:0}));
});
