"""Real local Studio/Chromium review UI; synthetic checkpoint, zero inference.

Uses an existing Chrome executable, without downloading a browser. This tests
layout, keyboard controls, persistence and access; it does not validate artwork.
"""
import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
from unittest.mock import patch

os.environ['STORY_ENABLE_AI'] = '0'
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]

from playwright.sync_api import expect, sync_playwright
import character_qa
import engine
import studio
from test_scene_contract import DraftStorage


def main(output, chrome, *, w03=False):
    output.mkdir(parents=True, exist_ok=True)
    fixture = DraftStorage()
    fixture.setUp()
    server = None
    results = {'scope': 'SYNTHETIC_LOCAL_STUDIO_REVIEW_ONLY', 'flows': {}}
    try:
        o = fixture.load()
        # Reuse the single synthetic image for rendering only. No visual QA PASS.
        for key in ['master', 'angle', 'cover'] + [f'page{n:02d}' for n in range(1, 13)]:
            o['assets'][key] = dict(o['assets']['page07'])
        if w03:
            o['approval'].update(revision=o['revision'],master_sha256=o['assets']['master']['sha256'],angle_sha256=o['assets']['angle']['sha256'])
        o['review_digest'] = character_qa.review_digest(o)
        engine.save(o)
        snapshot = fixture.unchanged()
        if not w03:studio.action(fixture.ad, fixture.i, fixture.request)
        server = ThreadingHTTPServer(('127.0.0.1', 0), studio.Handler)
        studio.PORT = server.server_address[1]
        base = f'http://127.0.0.1:{studio.PORT}'
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        with ExitStack() as stack:
            forbidden = [stack.enter_context(patch.object(engine, name, side_effect=AssertionError('Inference forbidden')))
                         for name in ('provider', 'reserve', 'capacity')]
            forbidden.append(stack.enter_context(patch.object(studio.pipe, 'repair', side_effect=AssertionError('Active repair forbidden'))))
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=str(chrome), headless=True)
                results['browser'] = browser.version
                for width in (390, 768, 1440):
                    context = browser.new_context(viewport={'width': width, 'height': 1000})
                    external = []

                    def route(request):
                        if request.request.url.startswith(base + '/'):
                            request.continue_()
                        else:
                            external.append(request.request.url)
                            request.abort()

                    context.route('**/*', route)
                    errors = []
                    page = context.new_page()
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + '/studio')
                    # Real server authentication; isolated test account only.
                    page.locator('#username').fill('test_admin')
                    page.locator('#password').fill('synthetic-password-admin')
                    page.locator('#authForm button[type=submit]').click()
                    expect(page.locator('#logout')).to_be_visible()
                    card = page.locator('#order-' + fixture.i)
                    if w03:
                        from browser_w03_quality import exercise
                        results['flows'][str(width)] = exercise(page,card,context,base,fixture,width,output)
                        assert not errors,errors
                        assert not external,external
                        context.close()
                        continue
                    overview = card.locator('details').filter(has=page.locator('summary', has_text='Бүх зургийг зэрэгцүүлж шалгах')).first
                    overview.locator(':scope > summary').focus()
                    page.keyboard.press('Enter')
                    tile = overview.locator(':scope > .tiles > .tile').filter(has=page.get_by_text('Үлгэрийн хуудас 7', exact=True))
                    panel = tile.locator('.scene-expectations')
                    panel.locator('summary').focus()
                    page.keyboard.press('Enter')
                    expect(panel.get_by_text('Шаардлагатай:', exact=False)).to_contain_text('Зохиомол ээж')
                    expect(panel.get_by_text('Шаардлагатай:', exact=False)).to_contain_text('Наалддаг цаасны тууз')
                    expect(panel.get_by_text('Ажиглалт:', exact=False)).to_contain_text('Шалгаагүй' if width == 390 else 'Операторын ажигласан зөрүү')
                    panel.get_by_label('Ажиглалтын төлөв', exact=True).select_option('OPERATOR_OBSERVED_ISSUE')
                    panel.get_by_label('Засварын зорилт', exact=True).select_option('object_tape')
                    reason = f'Операторын синтетик туршилт {width}: <b>өгөгдөл</b>'
                    panel.get_by_label('Ажигласан шалтгаан', exact=True).fill(reason)
                    # Submit through the keyboard, using the same form as operators.
                    panel.get_by_role('button', name='Засварын ноорог хадгалах').focus()
                    page.keyboard.press('Enter')
                    expect(card.locator('.state')).to_have_text('BOOK_REVIEW')
                    expect(page.locator('#message')).to_be_empty()
                    page.wait_for_function("reason => [...document.querySelectorAll('.scene-expectations p')].some(p => p.textContent.includes('Хадгалсан ноорог: '+reason))", arg=reason)
                    # Refresh replaces the details tree. Reopen the existing review.
                    overview.locator(':scope > summary').click()
                    panel.locator('summary').click()
                    expect(panel.get_by_text('Хадгалсан ноорог:', exact=False)).to_contain_text(reason)
                    assert panel.locator('b').count() == 0, 'operator data must remain text'
                    page.locator('.scene-expectations').evaluate_all('(nodes) => nodes.forEach(n => n.open = true)')
                    dimensions = page.evaluate('({viewport: innerWidth, document: document.documentElement.scrollWidth})')
                    assert dimensions['document'] <= dimensions['viewport'], dimensions
                    tile.scroll_into_view_if_needed()
                    page.screenshot(path=str(output / f'scene-contract-{width}.png'))
                    # Existing zoom stays keyboard operable and scrolls internally.
                    tile.get_by_role('button', name='200% томруулж үзэх').click()
                    expect(overview.locator('dialog')).to_be_visible()
                    page.keyboard.press('Escape')
                    expect(overview.locator('dialog')).not_to_be_visible()
                    assert not errors, errors
                    assert not external, external
                    results['flows'][str(width)] = {'status': 'PASS', 'dimensions': dimensions,
                        'keyboard_save_and_zoom': 'PASS', 'operator_data_as_text': 'PASS',
                        'screenshot': f'scene-contract-{width}.png', 'external_requests': 0}
                    context.close()
                browser.close()
            for mocked in forbidden:
                mocked.assert_not_called()
        assert fixture.unchanged() == snapshot, 'active order, assets and 20/20 usage must be unchanged'
        results.update(status='PASS', active_checkpoint_unchanged=True, provider_calls=0,
                       asset_pixel_validation='UNKNOWN', release='NOT_READY')
    finally:
        if server:
            server.shutdown()
            server.server_close()
        fixture.tearDown()
    (output / 'browser-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(results, ensure_ascii=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--chrome', type=Path, default=Path('C:/Program Files/Google/Chrome/Application/chrome.exe'))
    parser.add_argument('--w03',action='store_true')
    args = parser.parse_args()
    main(args.output, args.chrome,w03=args.w03)
