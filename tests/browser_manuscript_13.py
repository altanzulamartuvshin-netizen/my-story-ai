"""Desktop/mobile Chromium E2E using synthetic data and sandbox payment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import expect, sync_playwright
from pypdf import PdfReader
import requests


ROOT = Path(__file__).resolve().parents[1]
TITLE = 'Наран ба салхин сэнс'
TEXTS = [
    'Наран цэнхэр цаасаар салхин сэнс хийв.',
    'Тэр сэнсээ бариад хашаандаа гарлаа.',
    'Гадаа нам гүм, навч ч хөдөлсөнгүй.',
    'Наран сэнс рүүгээ аяархан үлээв.',
    'Сэнс нь нэг эргээд зогслоо.',
    'Хашааны буланд өвс үл ялиг найгав.',
    'Наран өвсний дэргэд очиж гараа өргөлөө.',
    'Зөөлөн салхи хацрыг нь илбэв.',
    'Цэнхэр сэнс эргэлдэж эхлэв.',
    'Наран баярлан хашаагаа тойрон гүйв.',
    'Салхи намдахад тэр сандал дээр суулаа.',
    'Наран маргааш дахиад тоглохоор сэнсээ цонхон дээр тавив.',
]


def start_server(env, port):
    process = subprocess.Popen([sys.executable, 'studio.py', '--port', str(port)],
                               cwd=ROOT, env=env)
    base = f'http://127.0.0.1:{port}'
    try:
        for _ in range(100):
            try:
                if requests.get(base + '/api/health', timeout=1).ok:
                    return process
            except requests.ConnectionError:
                time.sleep(0.1)
        raise RuntimeError('Studio health check timed out')
    except BaseException:
        stop_server(process)
        raise


def stop_server(process):
    if process.poll() is not None:return
    if os.name == 'nt':
        # A Windows venv redirector can own the actual server as a child.
        # Stop only this Popen tree so no orphan retains the fixture data lock.
        subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    else:process.terminate()
    process.wait(timeout=10)


def login(page, base, username, password, *, signup=False):
    page.goto(base + '/#/login')
    page.locator('#username').fill(username)
    page.locator('#password').fill(password)
    page.locator('#auth').get_by_role('button', name='Бүртгүүлэх' if signup else 'Нэвтрэх',
                                     exact=True).click()
    expect(page.locator('#logout')).to_be_visible()


def run_flow(browser, base, output, label, viewport, password):
    customer = browser.new_context(viewport=viewport, has_touch=label == 'mobile',
                                   is_mobile=label == 'mobile', reduced_motion='reduce')
    admin = browser.new_context(viewport=viewport)
    page = customer.new_page()
    operator = admin.new_page()
    errors = []
    customer.on('page', lambda child: child.on('pageerror', lambda error: errors.append(str(error))))
    page.on('pageerror', lambda error: errors.append(str(error)))
    operator.on('pageerror', lambda error: errors.append(str(error)))
    login(page, base, 'fixture_' + label, password, signup=True)
    page.locator('#nickname').fill('Наран')
    page.locator('#ageMonths').fill('48')
    page.locator('#consent').check()
    page.locator('#localConsent').check()
    page.get_by_role('button', name='Мэдээлэл хадгалах').click()
    page.locator('#ownStoryPanel > summary').click()
    page.locator('#ownTitle').fill(TITLE)
    page.locator('#ownTexts').fill(' '.join(TEXTS))
    page.locator('#ownSplit').click()
    expect(page.locator('#ownTexts')).to_have_value('\n'.join(TEXTS))
    page.locator('#ownRights').check()
    page.locator('#saveOwnStory').click()
    page.wait_for_url('**/studio#order-*')
    order_id = page.url.split('#order-')[-1]
    order = page.locator('#order-' + order_id)
    order_url = f'/api/orders/{order_id}'

    def click(card, name):
        card.get_by_role('button', name=name, exact=True).click(timeout=45_000)

    def state(name):
        expect(order.locator('.state')).to_have_text(name, timeout=180_000)

    click(order, '3 загвар үүсгэх')
    state('STYLE_PREVIEW')
    expect(order.locator('img[src*="/asset/style"]')).to_have_count(3)
    click(order, 'Сонгох B')
    state('PREVIEW_READY')
    click(order, 'Мастер дүр ба загварыг батлах')
    click(order, 'Үлгэрийн эхийг батлах')
    click(order, '3 хуудаст урьдчилсан ном үүсгэх')
    state('BOOK_PREVIEW_READY')
    for asset in ('cover', 'page01', 'page02'):
        art = order.locator(f'img[src$="/asset/{asset}"]')
        art.scroll_into_view_if_needed()
        expect(art).to_have_js_property('complete', True)
        assert art.evaluate('(image) => image.naturalWidth') > 0
    assert customer.request.get(base + order_url + '/asset/page03').status == 403
    with page.expect_download() as download:
        order.get_by_role('link', name='Урьдчилсан PDF татах').click()
    assert len(PdfReader(download.value.path()).pages) == 3
    click(order, 'Урьдчилсан номыг батлах')
    state('APPROVED')
    expect(order.get_by_role('button', name='12 хуудас, хавтастай ном бүтээх')).to_have_count(0)
    assert customer.request.get(base + order_url + '/asset/book').status == 403
    click(order, 'Sandbox нэхэмжлэх')
    login(operator, base, 'fixture_admin', password)
    operator.goto(base + '/studio#order-' + order_id)
    admin_order = operator.locator('#order-' + order_id)
    click(admin_order, 'Sandbox батлах')
    expect(admin_order).to_contain_text('Sandbox баталгаажсан')
    page.reload()
    click(order, '12 хуудас, хавтастай ном бүтээх')
    state('BOOK_REVIEW')
    assert customer.request.get(base + order_url + '/asset/book').status == 403
    operator.reload()
    click(admin_order, 'Техникийн fixture ном гаргах')
    expect(admin_order.locator('.state')).to_have_text('READY', timeout=45_000)
    page.reload()
    state('READY')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')

    saved = {}
    for button, filename in [('PDF татах', 'book.pdf'), ('Хэвлэх PDF татах', 'print.pdf')]:
        with page.expect_download() as download:
            order.get_by_role('link', name=button, exact=True).click()
        target = output / f'{label}-fixture-{filename}'
        download.value.save_as(target)
        pdf = PdfReader(target)
        assert len(pdf.pages) == 13
        for index, text in enumerate(TEXTS, 1):
            assert text in ' '.join(pdf.pages[index].extract_text().split())
        saved[filename] = {'name': target.name, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}

    with customer.expect_page() as new_page:
        order.get_by_role('link', name='Номоо унших').click()
    reader = new_page.value
    expect(reader.locator('#position')).to_have_text('1 / 13')
    reader.locator('#next').click()
    expect(reader.locator('#position')).to_have_text('2 / 13' if label == 'mobile' else '2–3 / 13')
    reader.screenshot(path=output / f'{label}-fixture-reader.png')
    page.screenshot(path=output / f'{label}-fixture-order.png', full_page=True)
    if label == 'desktop':
        offline = customer.request.get(base + order_url + '/asset/flipbook')
        assert offline.ok
        (output / 'desktop-fixture-flipbook.html').write_bytes(offline.body())
    value = customer.request.get(base + order_url).json()
    assert value['print_preflight']['dpi_ok'] and value['print_preflight']['min_effective_dpi'] >= 300
    assert value['payment_state'] == 'SANDBOX_PAID'
    persisted_session = customer.storage_state()
    assert not errors, errors
    customer.close()
    admin.close()
    return ({
        'viewport': viewport, 'pdf_pages': 13, 'pdf_text_preserved': True,
        'preview_pages': 3, 'payment': 'SANDBOX_PAID', 'reader_pagination': 'PASS',
        'pdf': saved, 'print_preflight': value['print_preflight'],
    }, order_id, persisted_session)


def main(output, chrome=None):
    output.mkdir(parents=True, exist_ok=True)
    password = 'synthetic-browser-fixture-only'
    with tempfile.TemporaryDirectory() as data:
        # Forward only runtime paths; never copy provider credentials/full env.
        env = {name:os.environ[name] for name in ('SystemRoot','WINDIR','TEMP','TMP','PATH','PATHEXT','COMSPEC','APPDATA','LOCALAPPDATA','USERPROFILE','HOMEDRIVE','HOMEPATH') if name in os.environ} | {
            'STORY_DATA_DIR': data, 'STORY_ENABLE_AI': '0', 'STORY_CODESPACE_PILOT': '0',
            'STORY_PREVIEW': '0', 'STORY_BANK_INSTRUCTIONS': '', 'STORY_PAYMENT_SANDBOX': '1',
            'PYTHONUTF8': '1',
        }
        subprocess.run([sys.executable, '-c',
                        'import studio,sys; studio.init(); studio.create_user("fixture_admin", sys.argv[1], "admin")',
                        password], cwd=ROOT, env=env, check=True)
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        base = f'http://127.0.0.1:{port}'
        process = start_server(env, port)
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(**({'executable_path': str(chrome)} if chrome else {}))
                results = {'provider': 'DEMO_FIXTURE', 'browser': browser.version, 'flows': {}}
                for label, size in [('desktop', (1365, 900)), ('mobile', (390, 844))]:
                    result, order_id, storage = run_flow(browser, base, output, label,
                                                         dict(zip(('width', 'height'), size)), password)
                    results['flows'][label] = result
                stop_server(process)
                process = start_server(env, port)
                restored = browser.new_context(storage_state=storage)
                restored_page = restored.new_page()
                restored_page.goto(base + '/studio#order-' + order_id)
                expect(restored_page.locator('#order-' + order_id).locator('.state')).to_have_text('READY')
                results['restart_persistence'] = 'PASS'
                browser.close()
        finally:
            if process.poll() is None:
                stop_server(process)
    (output / 'browser-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    print('Chromium desktop and mobile manuscript flows passed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--chrome', type=Path)
    args=parser.parse_args()
    main(args.output,args.chrome)
