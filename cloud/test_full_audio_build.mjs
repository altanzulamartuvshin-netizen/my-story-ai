import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash, randomBytes } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import { promotePrivateMedia } from './private_media_import.mjs';

// Real archived media and real generated entry/auth/SQLite. Only R2 is simulated.
const fixtureDir=process.env.STORY_OPERATOR_FIXTURES;
const files={readalong:'readalong.epub',narration:'narration.wav'};
const manifest={schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets:{
  readalong:{bytes:1669069,sha256:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76'},
  narration:{bytes:5760044,sha256:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09'},
  video:{bytes:33700804,sha256:'5aaf9e98604146d7021b84bcef2f576dc2d82eb5dcaf5d8bdfa0403023b60f2c'}
}};
const hash=b=>createHash('sha256').update(b).digest('hex');
const origin='https://story.test';
const book='/api/sandbox/book-orders',audio='/api/sandbox/audio-orders';
const adapter=db=>({prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})});

test('generated sandbox entry uses real auth, exact imported audio and separate book ledger',{skip:!fixtureDir},async t=>{
  const dir=mkdtempSync(join(tmpdir(),'story-full-audio-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const normal=join(dir,'normal'),sandbox=join(dir,'sandbox');
  execFileSync('python3',['cloud/build_preview.py',normal]);
  execFileSync('python3',['cloud/build_preview.py',sandbox,'--order-sandbox']);
  assert.equal(existsSync(join(normal,'sandbox_audio.mjs')),false);
  assert.equal(existsSync(join(sandbox,'operator_audio_import.mjs')),false);
  const base=(await import(pathToFileURL(join(normal,'entry.mjs')).href)).default;
  const app=(await import(pathToFileURL(join(sandbox,'entry.mjs')).href)).default;
  const bodies=Object.fromEntries(Object.entries(files).map(([id,name])=>[id,readFileSync(join(fixtureDir,name))]));
  const objects=new Map();
  for(const [id,b] of Object.entries(bodies)){
    assert.deepEqual({bytes:b.length,sha256:hash(b)},manifest.assets[id]);
    objects.set('mystory-staging/'+files[id],{bytes:b,checksum:null});
  }
  let reads=0,writes=0;
  function meta(key){const x=objects.get(key);return x?{key,size:x.bytes.length,etag:hash(x.bytes),checksums:{sha256:x.checksum}}:null;}
  const bucket={async head(k){reads++;return meta(k);},async get(k,{range,onlyIf}={}){reads++;const m=meta(k);if(!m||onlyIf&&m.etag!==onlyIf.etagMatches)return m;const b=objects.get(k).bytes;return {...m,range,body:new Blob([range?b.subarray(range.offset,range.offset+range.length):b]).stream()};},async put(k,b,opts){writes++;assert.equal(opts.onlyIf.get('If-None-Match'),'*');assert.equal(opts.sha256,hash(b));assert.equal(opts.storageClass,'Standard');if(objects.has(k))return null;objects.set(k,{bytes:Buffer.from(b),checksum:await crypto.subtle.digest('SHA-256',b)});return meta(k);}};
  const dbFile=join(dir,'orders.sqlite');let db=new DatabaseSync(dbFile);t.after(()=>db.close());
  db.exec(readFileSync('cloud/order_queue.sql','utf8'));
  const key=randomBytes(32).toString('hex');const auth='Basic '+Buffer.from('preview:'+key).toString('base64');
  let env={PREVIEW_KEY:key,ORDER_SANDBOX_ENABLED:'1',AUDIO_ORDER_SANDBOX_ENABLED:'1',MEDIA_AUDIO_PREVIEW_ENABLED:'1',MEDIA_PREVIEW_ENABLED:'0',MEDIA_PREVIEW_MANIFEST:JSON.stringify(manifest),MEDIA_BUCKET:bucket,ORDER_DB:adapter(db)};
  const request=(path,{method='GET',authorization=auth,slot,range,requestOrigin=origin}={})=>new Request(origin+path,{method,headers:{...(authorization?{Authorization:authorization}:{}),...(method==='POST'?{Origin:requestOrigin,'Content-Type':'application/json'}:{}),...(range?{Range:range}:{})},...(slot===undefined?{}:{body:JSON.stringify({slot})})});
  const call=(path,opts)=>app.fetch(request(path,opts),env);
  const count=()=>db.prepare('SELECT count(*) n FROM cloud_test_orders').get().n;
  assert.equal((await base.fetch(request(audio,{method:'POST',slot:1}),env)).status,405);
  assert.equal((await call(audio,{method:'POST',slot:1,authorization:''})).status,401);
  assert.equal((await call(audio,{method:'POST',slot:1,authorization:'Basic wrong'})).status,401);
  assert.equal((await call(audio,{method:'POST',slot:1,requestOrigin:'https://other.test'})).status,403);
  assert.equal(reads,0);assert.equal(writes,0);assert.equal(count(),0);
  assert.equal((await call(audio,{method:'POST',slot:1})).status,503);assert.equal(count(),0);
  for(const id of Object.keys(files)){
    assert.equal((await promotePrivateMedia(bucket,manifest,id)).state,'IMPORTED');
    assert.equal((await promotePrivateMedia(bucket,manifest,id)).state,'REUSED');
  }
  assert.equal(writes,2);assert.equal(objects.has('mystory-staging/video.mp4'),false);
  const start=performance.now();
  const rs=await Promise.all(Array.from({length:40},(_,i)=>call(i%2?audio:book,{method:'POST',slot:Math.floor(i/2)%10+1})));
  for(const r of rs)assert.ok([200,201,202].includes(r.status));
  const orders=await Promise.all(rs.map(r=>r.json()));
  assert.equal(new Set(orders.map(x=>x.id)).size,20);assert.equal(count(),20);
  for(const p of ['book','audio'])assert.equal(db.prepare("SELECT count(*) n FROM cloud_test_orders WHERE package_id=? AND state='ASSEMBLED_TEST'").get(p).n,10);
  const elapsed=performance.now()-start;
  const b=(await (await call(book,{method:'POST',slot:1})).json()),a=(await (await call(audio,{method:'POST',slot:1})).json());
  assert.notEqual(b.id,a.id);assert.equal(a.personalized,false);assert.equal(a.checkout_enabled,false);assert.equal(a.release_allowed,false);
  db.close();db=new DatabaseSync(dbFile);env={...env,ORDER_DB:adapter(db)};
  assert.equal((await (await call(audio,{method:'POST',slot:1})).json()).id,a.id);
  assert.equal((await (await call(book,{method:'POST',slot:1})).json()).id,b.id);
  assert.equal(count(),20);
  assert.equal((await call(book+'/'+a.id+'/epub')).status,404);
  assert.equal((await call(audio+'/'+b.id+'/readalong')).status,404);
  assert.equal((await call(audio+'/'+a.id+'/video')).status,404);
  assert.equal((await call('/api/private-media/video')).status,404);
  for(const [id,bytes] of Object.entries(bodies)){
    const path=audio+'/'+a.id+'/'+id;
    assert.equal((await call(path,{authorization:''})).status,401);
    const r=await call(path);assert.equal(r.status,200);assert.match(r.headers.get('Cache-Control'),/no-store/);
    assert.deepEqual(Buffer.from(await r.arrayBuffer()),bytes);
    const h=await call(path,{method:'HEAD'});assert.equal(h.status,200);assert.equal(+h.headers.get('Content-Length'),bytes.length);assert.equal((await h.arrayBuffer()).byteLength,0);
  }
  const part=await call(audio+'/'+a.id+'/narration',{range:'bytes=24-63'});
  assert.equal(part.status,206);assert.deepEqual(Buffer.from(await part.arrayBuffer()),bodies.narration.subarray(24,64));
  const expected=readFileSync(join(sandbox,'example.epub'));
  assert.deepEqual(Buffer.from(await (await call(book+'/'+b.id+'/epub')).arrayBuffer()),expected);
  const target='private-preview/'+manifest.assets.narration.sha256+'/narration';
  objects.get(target).checksum=new ArrayBuffer(32);
  assert.equal((await call(audio+'/'+a.id+'/narration')).status,503);
  assert.equal((await call(audio,{method:'POST',slot:1})).status,503);
  assert.equal(count(),20);assert.equal(writes,2);
  console.log(JSON.stringify({scope:'generated entry + actual Basic auth + on-disk SQLite + exact archived EPUB/WAV; simulated R2',requests:40,unique_orders:20,completed_book:10,completed_audio:10,fixture_bytes:bodies.narration.length+bodies.readalong.length,elapsed_ms:Math.round(elapsed*100)/100,external_calls:0}));
});
