import test from 'node:test';
import assert from 'node:assert/strict';
import JSZip from './vendor/jszip.cjs';
import { handle, buildBook } from './worker.mjs';
import { buildEpub } from './epub.mjs';
import { readFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
const fixture=JSON.parse(await readFile(new URL('./fixture.json',import.meta.url),'utf8'));
const book=buildBook({fixture});
const bytes=await buildEpub(book);
const data={fixture,catalog:JSON.parse(execFileSync('python3',['-c','import json, pricing_catalog; print(json.dumps(pricing_catalog.public_catalog()))'],{encoding:'utf8',cwd:new URL('../',import.meta.url)})),template:'<script id="bookData" type="application/json">__BOOK_DATA__</script>',epubBase64:Buffer.from(bytes).toString('base64')};
const env={PREVIEW_KEY:'test-only-long-random-looking-key-not-for-production'};
const auth='Basic '+btoa('preview:'+env.PREVIEW_KEY);
const req=(path='/download/book.epub',authorization=auth,method='GET')=>new Request('https://preview.example'+path,{method,headers:authorization?{Authorization:authorization}:{}});
test('EPUB route returns the exact prebuilt book privately and preserves its images',async()=>{
 const r=await handle(req(),env,data);assert.equal(r.status,200);assert.equal(r.headers.get('Content-Type'),'application/epub+zip');assert.match(r.headers.get('Content-Disposition'),/attachment/);assert.match(r.headers.get('Cache-Control'),/no-store/);
 const actual=new Uint8Array(await r.arrayBuffer());assert.deepEqual(actual,bytes);
 const zip=await JSZip.loadAsync(actual,{checkCRC32:true});for(let i=0;i<13;i++){assert.equal(await zip.file(`EPUB/image-${String(i).padStart(2,'0')}.svg`).async('string'),decodeURIComponent(book.pages[i].src.slice('data:image/svg+xml,'.length)));}
 const portal=await handle(req('/'),env,data);assert.match(await portal.text(),/href="\/download\/book.epub"/);
});
test('download remains fail closed without authorization, bundle, or GET',async()=>{
 assert.equal((await handle(req(undefined,''),env,data)).status,401);assert.equal((await handle(req(undefined,'Basic wrong'),env,data)).status,401);assert.equal((await handle(req(),{},data)).status,503);assert.equal((await handle(req(),env,{...data,epubBase64:undefined})).status,503);assert.equal((await handle(req(),env,{...data,epubBase64:'invalid!'})).status,503);assert.equal((await handle(req(undefined,auth,'POST'),env,data)).status,405);assert.throws(()=>buildBook({fixture:{...fixture,origin:'CUSTOMER'}}));
});
