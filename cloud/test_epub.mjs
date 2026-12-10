import test from 'node:test';
import assert from 'node:assert/strict';
import JSZip from './vendor/jszip.cjs';
import { buildEpub } from './epub.mjs';
const title = 'Хоёр цаасан од & найз';
const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640"><rect width="640" height="640" fill="white"/></svg>';
const book = {title, pages: Array.from({length:13}, (_,i)=>({alt:i===0?title:`Хуудас ${i}`,src:'data:image/svg+xml,'+encodeURIComponent(svg)}))};
test('EPUB is reproducible, starts with stored mimetype and has thirteen linked illustrated pages', async()=>{
  const first = await buildEpub(book), second = await buildEpub(book);
  assert.deepEqual(first,second);
  const b=Buffer.from(first);
  assert.equal(b.readUInt32LE(0),0x04034b50);
  assert.equal(b.readUInt16LE(8),0);
  assert.equal(b.readUInt16LE(28),0);
  assert.equal(b.subarray(30,38).toString(),'mimetype');
  assert.equal(b.subarray(38,58).toString(),'application/epub+zip');
  const zip=await JSZip.loadAsync(first,{checkCRC32:true});
  const opf=await zip.file('EPUB/package.opf').async('string');
  const nav=await zip.file('EPUB/nav.xhtml').async('string');
  assert.match(opf,/<dc:language>mn<\/dc:language>/);
  assert.match(opf,/Хоёр цаасан од &amp; найз/);
  assert.match(opf,/properties="cover-image"/);
  assert.equal((opf.match(/<itemref /g)||[]).length,13);
  assert.equal((nav.match(/<li>/g)||[]).length,13);
  for(let i=0;i<13;i++){
    const id=String(i).padStart(2,'0');
    assert.ok(zip.file(`EPUB/page-${id}.xhtml`));
    assert.equal(await zip.file(`EPUB/image-${id}.svg`).async('string'),svg);
    assert.match(await zip.file(`EPUB/page-${id}.xhtml`).async('string'),new RegExp(`image-${id}\\.svg`));
  }
});
test('incomplete or unsupported book data is rejected',async()=>{
  await assert.rejects(buildEpub({...book,pages:book.pages.slice(0,12)}));
  await assert.rejects(buildEpub({...book,pages:[{alt:'bad',src:'https://example.invalid/img.svg'},...book.pages.slice(1)]}));
  await assert.rejects(buildEpub({...book,pages:[{alt:title,src:'data:image/svg+xml,'+encodeURIComponent('<svg><script>alert(1)</script></svg>')},...book.pages.slice(1)]}));
});
