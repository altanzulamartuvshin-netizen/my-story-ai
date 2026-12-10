// Build-time only. Input is the internally generated, synthetic preview payload.
import JSZip from './vendor/jszip.cjs';
import { createHash } from 'node:crypto';
const esc = s => s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
const stamp = '2026-12-10T00:00:00Z';
const xml = '<?xml version="1.0" encoding="UTF-8"?>\n';
const xhtml = 'http://www.w3.org/1999/xhtml';
const root = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640">';
function image(src) {
  if(typeof src!=='string'||src.length>200000||!src.startsWith('data:image/svg+xml,'))throw new Error('PREVIEW_IMAGE_REQUIRED');
  const svg=decodeURIComponent(src.slice('data:image/svg+xml,'.length));
  if(!svg.startsWith(root)||!svg.endsWith('</svg>')||/<!|<\?|\b(?:href|style|on\w+)\s*=|\burl\s*\(|\bxmlns:/i.test(svg))throw new Error('UNSUPPORTED_PREVIEW_SVG');
  if(svg.replace(/<\/?(?:svg|rect|circle|path|ellipse|g|text)\b[^<>]*>/g,'').includes('<'))throw new Error('UNSUPPORTED_PREVIEW_SVG');
  return svg;
}
const validText = s => typeof s==='string' && s.trim().length>0 && s.length<=300 && !/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/u.test(s);
export async function buildEpub(book) {
  if(!validText(book?.title)||!Array.isArray(book.pages)||book.pages.length!==13||book.pages[0]?.alt!==book.title||book.pages.some(p=>!validText(p?.alt)))throw new Error('13_PAGE_PREVIEW_REQUIRED');
  const pages=book.pages.map((p,i)=>({id:String(i).padStart(2,'0'),alt:p.alt,svg:image(p.src)}));
  const uid='urn:sha256:'+createHash('sha256').update(JSON.stringify([book.title,pages])).digest('hex');
  const zip=new JSZip();
  const add=(name,body,compression='DEFLATE')=>zip.file(name,body,{date:new Date(stamp),createFolders:false,compression});
  add('mimetype','application/epub+zip','STORE');
  add('META-INF/container.xml',xml+'<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>');
  const manifest=pages.map(({id})=>`<item id="p${id}" href="page-${id}.xhtml" media-type="application/xhtml+xml"/><item id="i${id}" href="image-${id}.svg" media-type="image/svg+xml"${id==='00'?' properties="cover-image"':''}/>`).join('');
  const spine=pages.map(({id})=>`<itemref idref="p${id}"/>`).join('');
  add('EPUB/package.opf',xml+`<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" xml:lang="mn"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="book-id">${uid}</dc:identifier><dc:title>${esc(book.title)}</dc:title><dc:language>mn</dc:language><meta property="dcterms:modified">${stamp}</meta><meta property="rendition:layout">pre-paginated</meta><meta property="rendition:spread">none</meta></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>${manifest}</manifest><spine>${spine}</spine></package>`);
  const links=pages.map(({id},i)=>`<li><a href="page-${id}.xhtml">${i===0?'Хавтас':`Хуудас ${i}`}</a></li>`).join('');
  add('EPUB/nav.xhtml',xml+`<html xmlns="${xhtml}" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="mn" lang="mn"><head><title>Агуулга</title></head><body><nav epub:type="toc" id="toc"><h1>Агуулга</h1><ol>${links}</ol></nav></body></html>`);
  for(const {id,alt,svg} of pages){
    add(`EPUB/image-${id}.svg`,svg);
    add(`EPUB/page-${id}.xhtml`,xml+`<html xmlns="${xhtml}" xml:lang="mn" lang="mn"><head><title>${esc(alt)}</title><meta name="viewport" content="width=640,height=640"/><style>html,body{margin:0;padding:0;width:640px;height:640px}img{display:block;width:640px;height:640px}</style></head><body><img src="image-${id}.svg" alt="${esc(alt)}"/></body></html>`);
  }
  return zip.generateAsync({type:'uint8array',compression:'DEFLATE',compressionOptions:{level:6},streamFiles:false});
}
