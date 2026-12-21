// EPUB 3 text edition, stored ZIP entries. No remote resources.
const encode=s=>new TextEncoder().encode(s);
const xml=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
function crc32(bytes){
 let crc=-1;
 for(const b of bytes){
  crc^=b;
  for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);
 }
 return ~crc;
}
function header(...fields){
 const bytes=[];
 for(const [size,n] of fields)for(let i=0;i<size;i++)bytes.push((n>>>(8*i))&255);
 return new Uint8Array(bytes);
}
function zip(files){
 const parts=[],central=[];
 let offset=0;
 for(const [path,text] of files){
  const name=encode(path),data=encode(text);
  const common=[[2,20],[2,0],[2,0],[2,0],[2,33],[4,crc32(data)],[4,data.length],[4,data.length],[2,name.length],[2,0]];
  const local=header([4,0x04034b50],...common);
  parts.push(local,name,data);
  central.push(header([4,0x02014b50],[2,20],...common,[2,0],[2,0],[2,0],[4,0],[4,offset]),name);
  offset+=local.length+name.length+data.length;
 }
 const size=central.reduce((n,b)=>n+b.length,0);
 return new Blob([...parts,...central,header([4,0x06054b50],[2,0],[2,0],[2,files.length],[2,files.length],[4,size],[4,offset],[2,0])],{type:'application/epub+zip'});
}
export function epub(book){
 const title=xml(book.title);
 const pages=book.pages.map(p=>'<section id="p'+p.number+'" style="break-before:page"><h2>'+p.number+'</h2><p>'+xml(p.text)+'</p></section>').join('');
 const links=book.pages.map(p=>'<li><a href="#p'+p.number+'">'+p.number+'</a></li>').join('');
 const now=new Date().toISOString().slice(0,19)+'Z';
 return zip([
 ['mimetype','application/epub+zip'],
 ['META-INF/container.xml','<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'],
 ['book.opf',`<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:${xml(book.storyId)}</dc:identifier><dc:title>${title}</dc:title><dc:language>mn</dc:language><meta property="dcterms:modified">${now}</meta></metadata><manifest><item id="body" href="story.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest><spine><itemref idref="body"/></spine></package>`],
 ['story.xhtml',`<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="mn"><head><title>${title}</title></head><body><h1>${title}</h1><nav epub:type="toc"><h2>Гарчиг</h2><ol>${links}</ol></nav>${pages}</body></html>`]
 ]);
}
