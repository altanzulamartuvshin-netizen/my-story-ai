"""Build a data-free, quote-only marketing site. Never deploy or enable checkout.

Default output is staging-only: deploy behind access control if used remotely.
Indexable export is an explicit build mode, not a public-release authorization.
"""
import argparse
from html import escape
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pricing_catalog import public_catalog

TITLE = 'Хүүхдийн хувийн үлгэрийн ном | MY STORY HERO'
DESCRIPTION = ('Хүүхдийн нас, сонирхолд тохирсон 13 хуудаст зурагт үлгэрийн ном, '
               'дуу оруулгатай ном, хөдөлгөөнт хүүхэлдэйн киноны багцуудтай танилцаарай.')
FEATURES = {
    'book': 'Хавтас, 12 өгүүлэмжтэй зурагт үлгэрийг дэлгэцээр унших.',
    'audio': 'Зурагт номыг дуу оруулгатайгаар хамтдаа уншиж, сонсох.',
    'animation': 'Үлгэрийн үйл явдлыг хөдөлгөөнт дүрслэлээр үзэхээр төлөвлөсөн багц.',
}
CSS = '''*{box-sizing:border-box}html{font-family:system-ui,sans-serif;color:#243b36;background:#f9f6ef;line-height:1.65}body{margin:0}main,header,footer{max-width:1040px;margin:auto;padding:20px}header{display:flex;flex-wrap:wrap;justify-content:space-between;gap:16px;align-items:center}a{color:#205c4b;text-underline-offset:4px}a:focus-visible{outline:3px solid #205c4b;outline-offset:4px}nav{display:flex;flex-wrap:wrap;gap:20px}nav a{display:flex;min-height:44px;align-items:center}h1{font-size:clamp(2rem,5vw,3.5rem);line-height:1.15;max-width:19ch;margin:16px 0}h2{font-size:1.5rem;line-height:1.3}h3{font-size:1.15rem;line-height:1.4}p{max-width:70ch}.hero{padding:32px 0}.note{border-left:4px solid #84631e;padding:14px;background:#fff6df}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px}.card{background:#fff;border:1px solid #ddd9cf;border-radius:16px;padding:24px;overflow-wrap:anywhere}.price{font-size:1.75rem;font-weight:700;color:#205c4b}.brand{font-weight:800;letter-spacing:.05em}section{margin-bottom:36px}footer{border-top:1px solid #ddd9cf;font-size:.9rem}.skip{position:absolute;left:-9999px}.skip:focus{left:12px;top:12px;background:#fff;padding:12px;z-index:1}'''


def canonical(origin):
    # Only a bare HTTPS DNS origin. No credentials, ports, paths or URL fragments.
    if not isinstance(origin, str) or len(origin) > 261 or not re.fullmatch(
            r'https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?/?', origin):
        raise ValueError('Explicit HTTPS domain required')
    return origin.rstrip('/') + '/'


def build(output, *, canonical_origin=None, indexable=False):
    url = canonical(canonical_origin) if canonical_origin is not None else None
    if indexable and url is None:
        raise ValueError('Indexable export requires a canonical domain')
    catalog = public_catalog()
    if catalog['checkout_enabled'] is not False or catalog['currency'] != 'MNT':
        raise ValueError('Quote-only catalog required')
    cards = []
    for item in catalog['packages']:
        cards.append(f'<article class="card"><h3>{escape(item["title"])}</h3>'
                     f'<p class="price">{item["price_mnt"]:,}₮</p>'
                     f'<p>{escape(FEATURES[item["id"]])}</p></article>')
    robots = 'index, follow' if indexable else 'noindex, nofollow'
    head = (f'<link rel="canonical" href="{escape(url)}">\n'
            f'<meta property="og:url" content="{escape(url)}">\n') if url else ''
    html = f'''<!doctype html>
<html lang="mn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(TITLE)}</title>
<meta name="description" content="{escape(DESCRIPTION)}">
<meta name="robots" content="{robots}">
<meta property="og:title" content="{escape(TITLE)}">
<meta property="og:description" content="{escape(DESCRIPTION)}">
<meta property="og:type" content="website">
{head}<link rel="stylesheet" href="/landing.css">
</head><body>
<a class="skip" href="#main">Агуулга руу</a>
<header><span class="brand">MY STORY HERO</span><nav aria-label="Үндсэн цэс"><a href="#packages">Багцууд</a><a href="#process">Хэрхэн бүтэх вэ?</a><a href="#privacy">Нууцлал</a></nav></header>
<main id="main"><section class="hero"><h1>Би өөрөө үлгэрийн баатар</h1>
<p>Хүүхдийн нас, дуртай зүйлс, зан араншинд тохируулан бүтээх хувийн зурагт үлгэрийн ном. Хавтас болон 12 өгүүлэмжээр адал явдлыг өрнүүлэхээр төлөвлөсөн.</p>
<p class="note">Захиалга, төлбөр одоогоор нээгдээгүй. Энд зөвхөн бүтээгдэхүүний танилцуулга, урьдчилсан үнэ байна.</p></section>
<section id="packages"><h2>Үлгэрийн гурван багц</h2><div class="grid">{''.join(cards)}</div></section>
<section id="process"><h2>Үлгэр хэрхэн бүтэх вэ?</h2><ol><li>Нас, сонирхол, үлгэрийн сэдвийг сонгоно.</li><li>Дүрийн загвар болон өгүүлэмжийг хянаж батална.</li><li>Сонгосон багцын ном, дуу эсвэл киног хүлээн авна.</li></ol><p>Энэ нь төлөвлөсөн үйлчилгээний дараалал. Онлайн үүсгэлт, хүргэлтийн баталгаажуулалт үргэлжилж байна.</p></section>
<section id="privacy"><h2>Хүүхдийн мэдээллийн хамгаалалт</h2><p>Энэ танилцуулгын хуудас хүүхдийн зураг, нэр, холбоо барих мэдээлэл цуглуулахгүй. Хувийн ном, зураг болон захиалга нь тусдаа хамгаалагдсан үйлчилгээ байх ёстой.</p><p>Бодит зураг боловсруулах нөхцөл, зөвшөөрөл, устгалтын журам нь үйлчилгээ нээгдэхээс өмнө баталгаажна.</p></section></main>
<footer>MY STORY HERO · Бүтээгдэхүүний танилцуулга</footer></body></html>
'''
    headers = ('/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n'
               "  Content-Security-Policy: default-src 'none'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\n")
    if not indexable:
        headers += '  X-Robots-Tag: noindex, nofollow\n  Cache-Control: private, no-store\n'
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    # If a data-free staging export is accidentally exposed, crawlers must be able
    # to read noindex. Private access is enforced separately, never by robots.txt.
    files = {'index.html': html, 'landing.css': CSS + '\n', '_headers': headers,
             'robots.txt': ('User-agent: *\nAllow: /\nSitemap: ' + url + 'sitemap.xml\n') if indexable else 'User-agent: *\nAllow: /\n'}
    if indexable:
        files['sitemap.xml'] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f'<url><loc>{escape(url)}</loc></url></urlset>\n')
    for name, content in files.items():
        (output / name).write_text(content, encoding='utf-8')
    return tuple(sorted(files))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output')
    p.add_argument('--canonical-origin')
    p.add_argument('--indexable', action='store_true', help='Offline export only; requires separate release approval')
    a = p.parse_args()
    print('\n'.join(build(a.output, canonical_origin=a.canonical_origin, indexable=a.indexable)))
