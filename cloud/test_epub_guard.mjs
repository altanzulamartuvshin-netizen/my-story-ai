import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,copyFileSync,readFileSync,rmSync,existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';

// Synthetic byte fixture, not a valid EPUB. Full book validation is a separate gate.
const root=new URL('./',import.meta.url);
const bytes=Buffer.from('504b03041400000000000000000000000000000000000000000000000000','hex');
const hash=b=>createHash('sha256').update(b).digest('hex');
const encoded=bytes.toString('base64'), sha=hash(bytes);
function fixture(t,entry,blob=encoded,receipt=sha){
  const dir=mkdtempSync(join(tmpdir(),'story-epub-guard-'));t.after(()=>rmSync(dir,{recursive:true,force:true}));
  copyFileSync(new URL(entry,root),join(dir,'entry.mjs'));
  // Exercise the real entrypoint with observation-only downstream boundaries.
  // No claim of real auth, D1 or EPUB reader validation from these doubles.
  writeFileSync(join(dir,'worker.mjs'),`export function prepareRequest(){throw new Error("unexpected request")} export function handle(request,env,payload){return new Response(JSON.stringify({catalog:payload.catalog,available:typeof payload.epubBase64==='string',value:payload.epubBase64??null}),{status:payload.epubBase64?200:503});}`);
  writeFileSync(join(dir,'sandbox_book.mjs'),`export function sandboxFetch(request,env,payload,handle){return handle(request,env,payload);}`);
  writeFileSync(join(dir,'private_media.mjs'),`export function privateMediaFetch(){return null;}`);
  writeFileSync(join(dir,'sandbox_intake.mjs'),`export function sandboxIntakeFetch(){return null;}`);
  writeFileSync(join(dir,'sandbox_audio.mjs'),`export function sandboxAudioFetch(){return null;}`);
  writeFileSync(join(dir,'sandbox_audio_ui.mjs'),`export function sandboxAudioUI(){return null;}`);
  writeFileSync(join(dir,'preview-data.mjs'),'export default {catalog:{checkout_enabled:false},epubBase64:"untrusted-inline"};');
  writeFileSync(join(dir,'epub-data.mjs'),'export default '+JSON.stringify(blob)+';\n'+(receipt===null?'':'export const sha256='+JSON.stringify(receipt)+';\n'));
  const guard=new URL('epub_guard.mjs',root);if(existsSync(guard))copyFileSync(guard,join(dir,'epub_guard.mjs'));
  return import(pathToFileURL(join(dir,'entry.mjs')).href).then(m=>m.default);
}
for(const entry of ['entry.mjs','sandbox_entry.mjs']){
  test(entry+' forwards only a byte-identical payload',async t=>{
    const app=await fixture(t,entry);const r=await app.fetch(new Request('https://story.test/download/book.epub'),{});
    assert.equal(r.status,200);assert.deepEqual(await r.json(),{catalog:{checkout_enabled:false},available:true,value:encoded});
  });
  test(entry+' removes EPUB if build receipt is missing',async t=>{
    const app=await fixture(t,entry,encoded,null);const r=await app.fetch(new Request('https://story.test/download/book.epub'),{});
    assert.equal(r.status,503);assert.equal((await r.json()).value,null);
  });
  test(entry+' refuses truncated or altered bytes with a valid-looking ZIP prefix',async t=>{
    const changed=bytes.subarray(0,12).toString('base64');const app=await fixture(t,entry,changed,sha);
    const r=await app.fetch(new Request('https://story.test/api/sandbox/book-orders',{method:'POST'}),{});assert.equal(r.status,503);assert.equal((await r.json()).available,false);
  });
  test(entry+' rejects noncanonical Base64 and malformed hash',async t=>{
    for(const [b,h] of [[encoded+'\n',sha],[encoded,'g'.repeat(64)],[encoded,sha.toUpperCase()]]){
      const app=await fixture(t,entry,b,h);const r=await app.fetch(new Request('https://story.test/'),{});assert.equal(r.status,503);
    }
  });
}
test('build writes a receipt bound to the exact generated EPUB bytes',t=>{
  const dir=mkdtempSync(join(tmpdir(),'story-build-receipt-'));t.after(()=>rmSync(dir,{recursive:true,force:true}));
  copyFileSync(new URL('build_epub.mjs',root),join(dir,'build_epub.mjs'));
  // The upstream builder is intentionally replaced here only to test the
  // build-time receipt serialization; actual 13-page build is a separate gate.
  writeFileSync(join(dir,'worker.mjs'),'export const buildBook=data=>data;');
  writeFileSync(join(dir,'epub.mjs'),'export const buildEpub=()=>Uint8Array.from('+JSON.stringify([...bytes])+');');
  writeFileSync(join(dir,'preview-data.mjs'),'export default {};');
  execFileSync(process.execPath,[join(dir,'build_epub.mjs'),dir]);
  assert.deepEqual(readFileSync(join(dir,'example.epub')),bytes);
  assert.match(readFileSync(join(dir,'epub-data.mjs'),'utf8'),new RegExp('export const sha256 = "'+sha+'";'));
});

test('real SQLite order path rejects changed bytes before creating a row and preserves exact delivery',async t=>{
  const {DatabaseSync}=await import('node:sqlite');
  const {guardPreview}=await import('./epub_guard.mjs');
  const {sandboxFetch}=await import('./sandbox_book.mjs');
  const dir=mkdtempSync(join(tmpdir(),'story-guard-sqlite-'));const db=new DatabaseSync(join(dir,'orders.db'));
  t.after(()=>{db.close();rmSync(dir,{recursive:true,force:true});});
  db.exec(readFileSync(new URL('order_queue.sql',root),'utf8'));
  const catalog={catalog_version:'test-v1',currency:'MNT',checkout_enabled:false,packages:[{id:'book',price_mnt:19900},{id:'audio',price_mnt:25900},{id:'animation',price_mnt:39900}]};
  const data={catalog,fixture:{origin:'MANUALLY_EDITED_SYNTHETIC'}};
  // Valid ZIP/EPUB-shaped synthetic fixture with thirteen linked pages, not real AI.
  const archive=execFileSync('python3',['-c',`import io,zipfile,sys
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w') as z:
 z.writestr('mimetype','application/epub+zip')
 z.writestr('META-INF/container.xml','<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
 z.writestr('EPUB/package.opf','<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:synthetic</dc:identifier><dc:title>Test</dc:title><dc:language>mn</dc:language><meta property="dcterms:modified">2026-12-11T00:00:00Z</meta></metadata><manifest><item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>'+''.join(f'<item id="p{i}" href="p{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(13))+'</manifest><spine>'+''.join(f'<itemref idref="p{i}"/>' for i in range(13))+'</spine></package>')
 z.writestr('EPUB/nav.xhtml','<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Test</title></head><body><nav epub:type="toc"><ol>'+''.join(f'<li><a href="p{i}.xhtml">{i}</a></li>' for i in range(13))+'</ol></nav></body></html>')
 for i in range(13): z.writestr(f'EPUB/p{i}.xhtml',f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{i}</title></head><body><p>{i}</p></body></html>')
sys.stdout.buffer.write(buf.getvalue())`]);
  const expected=hash(archive),good=await guardPreview(data,{default:archive.toString('base64'),sha256:expected});
  const bad=await guardPreview(data,{default:archive.subarray(0,58).toString('base64'),sha256:expected});
  const env={ORDER_SANDBOX_ENABLED:'1',ORDER_DB:{prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args)??null})})}};
  const path='/api/sandbox/book-orders',base='https://story.test';
  const preview=async req=>new Response('test auth boundary',{status:req.headers.get('Authorization')==='Basic test'?200:401});
  const post=(payload,slot=1)=>sandboxFetch(new Request(base+path,{method:'POST',headers:{Authorization:'Basic test',Origin:base,'Content-Type':'application/json'},body:JSON.stringify({slot})}),env,payload,preview);
  const get=(payload,id)=>sandboxFetch(new Request(base+path+'/'+id+'/epub',{headers:{Authorization:'Basic test'}}),env,payload,preview);
  const count=()=>db.prepare('SELECT count(*) AS n FROM cloud_test_orders').get().n;
  assert.equal((await post(bad)).status,503);assert.equal(count(),0);
  const created=await post(good);assert.equal(created.status,201);const order=await created.json();assert.equal(order.state,'ASSEMBLED_TEST');assert.equal(order.release_allowed,false);assert.equal(order.price_mnt,19900);
  const r=await get(good,order.id);assert.equal(r.status,200);assert.deepEqual(Buffer.from(await r.arrayBuffer()),archive);assert.equal(r.headers.get('X-Robots-Tag'),'noindex, nofollow');
  assert.equal((await get(bad,order.id)).status,503);assert.equal((await post(bad,2)).status,503);
  const replay=await post(good);assert.equal(replay.status,200);assert.equal((await replay.json()).id,order.id);assert.equal(count(),1);
  assert.equal(db.prepare('SELECT manifest_sha256 FROM cloud_test_orders WHERE id=?').get(order.id).manifest_sha256,expected);
});
