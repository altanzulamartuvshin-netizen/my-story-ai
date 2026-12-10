"""Local operator-only package pipeline for reviewed fictional Studio orders.
No generation provider, new login flow, payment write, web route or release approval.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import tempfile
import time
import zipfile
from datetime import datetime
from getpass import getpass
from pathlib import Path

import narrated_reader
import pricing_catalog
import studio_epub
import studio_media

STAMP = re.compile(rb'(<meta property="dcterms:modified">)(\d{4}-\d{2}-\d{2}T00:00:00Z)(</meta>)')


def require_fixture(order, row):
    profile = order.get('personalization') or {}
    if not (order.get('mode') == 'DEMO_FIXTURE' and order.get('synthetic_only') is True
            and order.get('reference_kind') == 'description' and profile.get('fictional') is True
            and profile.get('mode') == 'description' and profile.get('source_asset_ids') == []
            and order.get('release_class') == 'FIXTURE_ONLY' and row.get('review_state') == 'FIXTURE_TECHNICAL_ONLY'
            and order.get('quality', {}).get('technical_pass') is True
            and re.fullmatch(r'[a-f0-9]{64}', str(order.get('review_digest', '')))
            and row.get('payment_state') in ('PILOT_AUTHORIZED','SANDBOX_PAID')
            and row.get('state') == 'READY' and order.get('id') == row.get('id')
            and re.fullmatch(r'[a-f0-9]{32}', str(order.get('id','')))
            and studio_epub.available(order, row)):
        raise PermissionError('Reviewed, entitled, fictional description-only order required')
    if len(order['plan']['pages']) != 12:
        raise ValueError('13-page book required')


def checked_snapshot(load):
    order, row, raw = load()
    require_fixture(order, row)
    if not isinstance(raw, bytes) or len(raw) > studio_epub.MAX_HTML or hashlib.sha256(raw).hexdigest() != order['assets']['flipbook']['sha256']:
        raise ValueError('Reader hash mismatch')
    identity = (order['id'], order['review_digest'], order.get('revision'), order['assets']['flipbook']['sha256'], row['payment_state'])
    return order, row, raw, identity


def validate_bound_book(book, expected):
    """Only accept the canonical export, allowing the export date to differ.
    Rebuild the expected ZIP at that date; reject extra entries, extra bytes and metadata.
    """
    raw = studio_media.local_file(book, studio_media.MAX_BOOK).read_bytes()
    if raw == expected:
        return raw
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as actual, zipfile.ZipFile(io.BytesIO(expected)) as canonical:
            names = canonical.namelist()
            if actual.namelist() != names:
                raise ValueError('Book entries differ')
            opf = 'EPUB/package.opf'
            if actual.getinfo(opf).file_size != canonical.getinfo(opf).file_size:
                raise ValueError('Book metadata differs')
            old = STAMP.findall(actual.read(opf)); current = canonical.read(opf)
            if len(old) != 1 or len(STAMP.findall(current)) != 1:
                raise ValueError('Book date is invalid')
            datetime.strptime(old[0][1].decode('ascii'), '%Y-%m-%dT00:00:00Z')
            out = io.BytesIO()
            with zipfile.ZipFile(out, 'w') as z:
                for info in canonical.infolist():
                    body = canonical.read(info)
                    if info.filename == opf:
                        body = STAMP.sub(lambda m: m[1] + old[0][1] + m[3], body)
                    z.writestr(zipfile.ZipInfo(info.filename), body, compress_type=info.compress_type)
            if raw != out.getvalue():
                raise ValueError('Book is not the canonical export of this order')
            return raw
    except (KeyError, OSError, zipfile.BadZipFile) as e:
        raise ValueError('Invalid bound EPUB') from e


def make_reader(book, destination):
    data = narrated_reader.book_payload(book)
    data['label'] = 'MY STORY AI | Зохиомол туршилт — борлуулахгүй'
    template = (Path(__file__).resolve().parent/'flipbook'/'template.html').read_text(encoding='utf8')
    if template.count('__BOOK_DATA__') != 1 or template.count('</head>') != 1:
        raise ValueError('Reader template mismatch')
    payload = json.dumps(data, ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    html = template.replace('__BOOK_DATA__', payload).replace('</head>', '<meta http-equiv="Content-Security-Policy" content="'+narrated_reader.CSP+'"></head>')
    destination.write_text(html, encoding='utf8')


def build_package(load, kind, output, *, book=None, source=None, manifest=None):
    """load is a trusted server/operator snapshot callback, never HTTP/client input."""
    started = time.monotonic(); product = pricing_catalog.package(kind); output = Path(output)
    if output.exists() or output.is_symlink(): raise FileExistsError(output)
    if kind == 'book':
        if any(v is not None for v in (book, source, manifest)):
            raise ValueError('Book package does not accept media inputs')
    elif not (book is not None and source is not None and isinstance(manifest, dict)
              and manifest.get('mode') == 'SYNTHETIC_TEST' and manifest.get('package_id') == kind):
        raise ValueError('Matching synthetic media and bound book required')
    order, row, raw, identity = checked_snapshot(load)
    expected = studio_epub.export(raw, order, row)
    if kind != 'book': expected = validate_bound_book(book, expected)
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(prefix='story-package-', dir=output.parent) as tmp:
        work = Path(tmp); epub = work/'book.epub'; epub.write_bytes(expected)
        make_reader(epub, work/'reader.html'); names = ['book.epub','reader.html']; media_receipt = {}
        if kind != 'book':
            media = work/'media'
            media_receipt = studio_media.assemble(epub,source,manifest,media)
            if media_receipt['release_allowed'] is not False:
                raise ValueError('Unexpected media release permission')
            narrated_reader.build(epub,media,work/'narrated.html')
            names.extend(['narrated.html','narration.mp3'])
            if kind == 'animation': names.append('animation.mp4')
            for name in names[3:]: (media/name).rename(work/name)
        # Recheck the source/entitlement immediately before publication. This is an
        # offline preview, not a transactionally revocable customer delivery.
        if checked_snapshot(load)[3] != identity:
            raise PermissionError('Order or review changed during preview build')
        receipt = {'schema':1,'mode':'SYNTHETIC_TEST','release_allowed':False,'checkout_enabled':False,
                   'catalog_version':pricing_catalog.CATALOG_VERSION,'package_id':kind,'price_mnt':product.price_mnt,
                   'currency':pricing_catalog.CURRENCY,'pages':13,'book_sha256':studio_media.sha256(epub),
                   'reader_source_sha256':identity[3],'artifacts':{name:studio_media.sha256(work/name) for name in names},
                   'elapsed_ms':round((time.monotonic()-started)*1000,2)}
        for key in ('audio_duration_s','video_frames','video_duration_s','av_delta_ms'):
            if key in media_receipt: receipt[key] = media_receipt[key]
        (work/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
        output.mkdir(mode=0o700)
        try:
            for name in names+['receipt.json']: (work/name).rename(output/name)
        except Exception:
            # Only remove files written by this invocation. Never replace/delete old output.
            for name in names+['receipt.json']:
                if (output/name).is_file() and not (work/name).exists(): (output/name).unlink()
            output.rmdir()
            raise
    return receipt


def studio_snapshot(order_id, token):
    """Read via existing Studio session and order lookup; operator pilot only."""
    import character_qa
    import engine
    import studio
    with studio.WRITE, engine.LOCK:
        user = studio.session(token)
        if user.get('role') != 'admin': raise PermissionError('Studio operator required')
        row = studio.get_order(user,order_id)
        order = engine.load(order_id,row['engine_token'])
        require_fixture(order, row)
        if character_qa.review_digest(order) != order['review_digest']:
            raise PermissionError('Review assets changed')
        # engine.asset also checks the registered content hash.
        raw = studio_media.local_file(engine.asset(order,'flipbook'),studio_epub.MAX_HTML).read_bytes()
    return order,row,raw


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('order_id');p.add_argument('package',choices=('book','audio','animation'));p.add_argument('output',type=Path)
    p.add_argument('--book',type=Path);p.add_argument('--source',type=Path);p.add_argument('--manifest',type=Path)
    a=p.parse_args();token=getpass('Existing Studio operator session token: ')
    manifest=json.loads(studio_media.local_file(a.manifest,65536).read_text(encoding='utf8')) if a.manifest else None
    result=build_package(lambda:studio_snapshot(a.order_id,token),a.package,a.output,book=a.book,source=a.source,manifest=manifest)
    print(json.dumps(result,indent=2))
