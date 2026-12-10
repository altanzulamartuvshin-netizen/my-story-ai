"""Derive a fixed-layout EPUB only from an entitled, hash-bound rendered reader.
No provider, network, source-photo access, persistent cache, or order mutation.
"""
import base64, binascii, hashlib, io, json, re, zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape, quoteattr
from PIL import Image
from retention_policy import book_available

MAX_HTML = 64 * 1024 * 1024
MAX_JPEG = 6 * 1024 * 1024
MAX_TOTAL = 40 * 1024 * 1024
MARKER = b'<script id="bookData" type="application/json">'
PREFIX = 'data:image/jpeg;base64,'
XHTML = 'http://www.w3.org/1999/xhtml'
XML = '<?xml version="1.0" encoding="utf-8"?>'


def available(order, row):
    asset = order.get('assets', {}).get('flipbook', {})
    plan = order.get('plan', {})
    return (book_available(order.get('state'), row.get('payment_state'))
            and isinstance(plan.get('pages'), list) and len(plan['pages']) in (9, 12)
            and isinstance(plan.get('title'), str) and asset.get('file') == 'flipbook.html'
            and bool(re.fullmatch(r'[a-f0-9]{64}', str(asset.get('sha256', '')))))


def checked_text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or any(
        not (ord(c) in (9, 10, 13) or 32 <= ord(c) <= 0xd7ff or 0xe000 <= ord(c) <= 0xfffd or 0x10000 <= ord(c) <= 0x10ffff) for c in value):
        raise ValueError('Invalid EPUB text')
    return value


def export(raw, order, row):
    if not available(order, row):
        raise PermissionError('EPUB release or payment pending')
    if not isinstance(raw, bytes) or len(raw) > MAX_HTML or hashlib.sha256(raw).hexdigest() != order['assets']['flipbook']['sha256'] or raw.count(MARKER) != 1:
        raise ValueError('Invalid EPUB source')
    try:
        payload, closing, _ = raw.split(MARKER, 1)[1].partition(b'</script>')
        if not closing:raise ValueError('Reader payload not closed')
        data = json.loads(payload)
    except (ValueError, UnicodeError) as e:
        raise ValueError('Invalid reader payload') from e
    if not isinstance(data, dict) or data.get('title') != order['plan']['title'] or not isinstance(data.get('pages'), list) or len(data['pages']) != len(order['plan']['pages']) + 1:
        raise ValueError('Reader title or page count mismatch')
    title = checked_text(data['title'], 240)
    out = io.BytesIO(); manifest = []; spine = []; nav = []; total = 0
    with zipfile.ZipFile(out, 'w') as z:
        def add(name, value, method=zipfile.ZIP_DEFLATED):
            z.writestr(zipfile.ZipInfo(name), value, compress_type=method)
        add('mimetype', 'application/epub+zip', zipfile.ZIP_STORED)
        add('META-INF/container.xml', XML+'<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        for i, p in enumerate(data['pages']):
            if not isinstance(p, dict):raise ValueError('Invalid reader page')
            alt = checked_text(p.get('alt'), 600)
            src = p.get('src')
            if not isinstance(src, str) or not src.startswith(PREFIX) or len(src) > len(PREFIX) + 4*((MAX_JPEG+2)//3):raise ValueError('Embedded JPEG required')
            try:
                jpeg = base64.b64decode(src[len(PREFIX):], validate=True)
                if len(jpeg) > MAX_JPEG:raise ValueError('JPEG limit')
                total += len(jpeg)
                if total > MAX_TOTAL:raise ValueError('EPUB size limit')
                with Image.open(io.BytesIO(jpeg)) as im:
                    w,h = im.size
                    if im.format != 'JPEG' or not (64 <= w <= 4096 and 64 <= h <= 4096) or im.getexif() or 'comment' in im.info:raise ValueError('Invalid rendered JPEG')
                    im.load()
            except (OSError, binascii.Error, Image.DecompressionBombError) as e:
                raise ValueError('Invalid rendered JPEG') from e
            n = f'{i:02d}'; page = f'page-{n}.xhtml'; picture = f'image-{n}.jpg'
            add('EPUB/'+picture, jpeg, zipfile.ZIP_STORED)
            add('EPUB/'+page, XML+f'<html xmlns="{XHTML}" xml:lang="mn" lang="mn"><head><title>{escape(alt)}</title><meta name="viewport" content="width={w},height={h}"/><style>html,body{{margin:0;padding:0;width:{w}px;height:{h}px}}img{{display:block;width:{w}px;height:{h}px}}</style></head><body><img src="{picture}" alt={quoteattr(alt)}/></body></html>')
            cover = ' properties="cover-image"' if i == 0 else ''
            manifest.append(f'<item id="p{n}" href="{page}" media-type="application/xhtml+xml"/><item id="i{n}" href="{picture}" media-type="image/jpeg"{cover}/>')
            spine.append(f'<itemref idref="p{n}"/>')
            nav.append(f'<li><a href="{page}">'+('Хавтас' if i == 0 else f'Хуудас {i}')+'</a></li>')
        modified = datetime.now(timezone.utc).strftime('%Y-%m-%dT00:00:00Z')
        uid = 'urn:sha256:'+hashlib.sha256(raw).hexdigest()
        add('EPUB/package.opf', XML+f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="mn"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">{uid}</dc:identifier><dc:title>{escape(title)}</dc:title><dc:language>mn</dc:language><meta property="dcterms:modified">{modified}</meta><meta property="rendition:layout">pre-paginated</meta><meta property="rendition:spread">none</meta></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'+''.join(manifest)+'</manifest><spine>'+''.join(spine)+'</spine></package>')
        add('EPUB/nav.xhtml', XML+f'<html xmlns="{XHTML}" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="mn" lang="mn"><head><title>Агуулга</title></head><body><nav epub:type="toc" id="toc"><h1>Агуулга</h1><ol>'+''.join(nav)+'</ol></nav></body></html>')
    return out.getvalue()
