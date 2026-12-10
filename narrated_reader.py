"""Offline narrated-book operator preview. No provider, payment, or release approval."""
import argparse, base64, io, json, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image
from studio_media import command, local_file, sha256, RATE, PAGES, MAX_BOOK

MAX_AUDIO = 16 * 1024 * 1024
MAX_JPEG = 6 * 1024 * 1024
MAX_TOTAL = 40 * 1024 * 1024
OPF = '{http://www.idpf.org/2007/opf}'
XHTML = '{http://www.w3.org/1999/xhtml}'
CSP = "default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"


def page_timeline(r):
    if not isinstance(r, dict) or r.get('schema') != 1 or r.get('mode') not in ('SYNTHETIC_TEST', 'OPERATOR_PREVIEW_ONLY') or r.get('package_id') not in ('audio', 'animation') or r.get('release_allowed') is not False or r.get('pages') != PAGES or r.get('sample_rate') != RATE:
        raise ValueError('Operator preview receipt required')
    count = r.get('audio_samples')
    rows = r.get('timeline')
    if type(count) is not int or not 0 < count <= RATE*900 or not isinstance(rows, list) or len(rows) != PAGES:
        raise ValueError('Invalid timeline')
    starts = []; end = 0
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or type(row.get('page')) is not int or row['page'] != i or type(row.get('start_sample')) is not int or row['start_sample'] != end or type(row.get('end_sample')) is not int or not RATE//4 <= row['end_sample']-end <= RATE*120:
            raise ValueError('Invalid timeline boundary')
        starts.append(end/RATE); end = row['end_sample']
    if end != count: raise ValueError('Invalid duration')
    return starts


def book_payload(book):
    def read(z, name, limit):
        if z.namelist().count(name) != 1 or not 0 < z.getinfo(name).file_size <= limit:
            raise ValueError('Invalid EPUB entry')
        return z.read(name)
    def parse(z, name):
        raw=read(z,name,1000000)
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('Unsafe EPUB XML')
        return ET.fromstring(raw)
    def text(s, limit):
        if not isinstance(s,str) or not s.strip() or len(s)>limit: raise ValueError('Invalid page text')
        return s
    try:
        with zipfile.ZipFile(book) as z:
            if read(z,'mimetype',20)!=b'application/epub+zip': raise ValueError('Invalid EPUB MIME')
            opf=parse(z,'EPUB/package.opf'); spine=opf.find(OPF+'spine')
            if spine is None or [e.get('idref') for e in spine] != [f'p{i:02}' for i in range(PAGES)]: raise ValueError('Expected Studio 13-page EPUB')
            title=text(opf.findtext('.//{http://purl.org/dc/elements/1.1/}title'),240)
            pages=[]; total=0; ratio=None
            for i in range(PAGES):
                n=f'{i:02}'; jpeg=read(z,f'EPUB/image-{n}.jpg',MAX_JPEG); total+=len(jpeg)
                if total>MAX_TOTAL: raise ValueError('EPUB size limit')
                with Image.open(io.BytesIO(jpeg)) as im:
                    w,h=im.size
                    if im.format!='JPEG' or not (64<=w<=4096 and 64<=h<=4096) or im.getexif() or 'comment' in im.info: raise ValueError('Invalid rendered image')
                    im.load()
                if ratio is None: ratio=w/h
                elif abs(w/h-ratio)>0.02: raise ValueError('Inconsistent page size')
                images=parse(z,f'EPUB/page-{n}.xhtml').findall('.//'+XHTML+'img')
                if len(images)!=1 or images[0].get('src')!=f'image-{n}.jpg': raise ValueError('Invalid image link')
                pages.append({'src':'data:image/jpeg;base64,'+base64.b64encode(jpeg).decode('ascii'),'alt':text(images[0].get('alt'),600)})
        return {'title':title,'ratio':ratio,'label':'MY STORY AI — Зөвхөн туршилтын дуут ном','pages':pages}
    except (KeyError, zipfile.BadZipFile, ET.ParseError, OSError, Image.DecompressionBombError) as e: raise ValueError('Invalid Studio EPUB') from e


SYNC = """
const narration=$('narrationAudio'), follow=$('narrationFollow'), starts=__NARRATION_STARTS__;
function narrationIndex(t){let i=0;while(i+1<starts.length&&starts[i+1]<=t)i++;return i}
function narrationSync(){const p=narrationIndex(narration.currentTime);$('narrationPage').textContent=(p+1)+' / '+starts.length;if(follow.checked)go(p,false)}
narration.addEventListener('timeupdate',narrationSync);narration.addEventListener('seeked',narrationSync);narration.addEventListener('ended',narrationSync);
follow.addEventListener('change',narrationSync);$('narrationFromPage').onclick=()=>{narration.currentTime=starts[visible()[0]];narration.play().catch(()=>{$('narrationPage').textContent='Дахин тоглуулна уу.'})};
"""


def build(book, media, output):
    book=local_file(book,MAX_BOOK); media=Path(media); output=Path(output)
    if output.exists() or output.is_symlink(): raise FileExistsError(output)
    if media.is_symlink() or not media.is_dir(): raise ValueError('Local media directory required')
    r=json.loads(local_file(media/'receipt.json',65536).read_text(encoding='utf8'))
    starts=page_timeline(r)
    audio=local_file(media/'narration.mp3',MAX_AUDIO)
    if r.get('book_sha256')!=sha256(book) or not isinstance(r.get('artifacts'),dict) or r['artifacts'].get('narration.mp3')!=sha256(audio): raise ValueError('Book or narration hash mismatch')
    decoded=command(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe','-f','mp3','-i',str(audio),'-f','s16le','-ac','1','-ar',str(RATE),'pipe:1'])
    if len(decoded)!=r['audio_samples']*2: raise ValueError('Narration duration mismatch')
    payload=book_payload(book)
    template=(Path(__file__).resolve().parent/'flipbook'/'template.html').read_text(encoding='utf8')
    for marker in ('__BOOK_DATA__','</main>','</head>','</script></body></html>'):
        if template.count(marker)!=1: raise ValueError('Reader template mismatch')
    data=json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    notice='ЗОХИОМОЛ ТЕСТ — бодит Монгол өгүүлэгчийн дуу биш.' if r['mode']=='SYNTHETIC_TEST' else 'Зөвхөн операторын урьдчилсан хувилбар. Борлуулах зөвшөөрөлгүй.'
    controls='<section aria-label="Дуут ном" style="margin:20px auto;max-width:650px;text-align:center"><p>'+notice+'</p><audio id="narrationAudio" controls preload="metadata" style="width:100%" src="data:audio/mpeg;base64,'+base64.b64encode(audio.read_bytes()).decode('ascii')+'"></audio><p>Уншиж буй хуудас: <output id="narrationPage">1 / 13</output></p><label><input id="narrationFollow" type="checkbox" checked> Хуудсыг автоматаар солих</label> <button id="narrationFromPage">Харагдаж буй хуудаснаас сонсох</button></section>'
    html=template.replace('__BOOK_DATA__',data).replace('</head>','<meta http-equiv="Content-Security-Policy" content="'+CSP+'"></head>').replace('</main>',controls+'</main>').replace('</script></body></html>',SYNC.replace('__NARRATION_STARTS__',json.dumps(starts))+'</script></body></html>')
    raw=html.encode('utf8')
    with output.open('xb') as f:f.write(raw)
    return {'pages':PAGES,'duration_s':r['audio_samples']/RATE,'release_allowed':False,'bytes':len(raw),'sha256':sha256(output),'mode':r['mode']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('book',type=Path);p.add_argument('media',type=Path);p.add_argument('output',type=Path);a=p.parse_args();print(json.dumps(build(a.book,a.media,a.output),indent=2))
