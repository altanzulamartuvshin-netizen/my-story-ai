"""W06 real AI artwork UI; submitted test labels are synthetic, never human QA."""
import argparse
from http.server import ThreadingHTTPServer
import json,os,re
from pathlib import Path
import shutil,sys,threading
from unittest.mock import patch
os.environ['STORY_ENABLE_AI']='0'
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from playwright.sync_api import sync_playwright,expect
import studio,product_quality as q
from test_product_quality import ProductQuality


def loaded_images(root):
    for image in root.locator('.q-images img').all():expect(image).to_have_js_property('naturalWidth',1024)
    expect(root.locator('#qualityCrop')).to_have_attribute('data-region',re.compile('face|body|hair_context|clothing|full'))


def main(output,chrome):
    output.mkdir(parents=True,exist_ok=True);results={'scope':'REAL_EXISTING_AI_IMAGES; SYNTHETIC_TEST_LABELS_ONLY','flows':{}}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
        results['browser']=browser.version
        try:
            for width in (390,768,1440):
                fixture=ProductQuality();fixture.setUp();server=None
                images=fixture.root/'images';shutil.copytree(q.IMAGES,images)
                try:
                    with patch.object(q,'IMAGES',images):
                        server=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);studio.PORT=server.server_address[1]
                        base=f'http://127.0.0.1:{studio.PORT}';thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                        context=browser.new_context(viewport={'width':width,'height':1000});external=[];errors=[]
                        def route(r):
                            if r.request.url.startswith(base+'/'):r.continue_()
                            else:external.append(r.request.url);r.abort()
                        context.route('**/*',route);page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                        page.goto(base+'/studio');page.locator('#username').fill('quality_admin');page.locator('#password').fill('synthetic-password-admin');page.locator('#authForm button[type=submit]').click()
                        root=page.locator('#productQuality');expect(root.locator('.q-summary')).to_contain_text('58 PENDING')
                        expect(root.locator('.q-comparison')).to_have_count(0)
                        expect(root.locator('.q-images img')).to_have_count(3)
                        loaded_images(root)
                        select=root.locator('#qualityPage');expect(select.locator('option')).to_have_count(13)
                        for option in ('cover',*[f'page{i:02d}' for i in range(1,13)]):
                            root.locator('#qualityPage').select_option(option)
                            expect(root.locator('#qualityPage')).to_have_value(option)
                            expect(root.locator('.q-images img').nth(2)).to_have_attribute('src','/api/admin/quality/image/'+option)
                            expect(root.locator('.q-form select[data-case-id]')).to_have_count(len(next(p for p in fixture.view()['pages'] if p['page_id']==option)['cases']))
                            loaded_images(root)
                        root.locator('#qualityPage').select_option('page07');expect(root.locator('.q-form select[data-case-id]')).to_have_count(6)
                        expect(root.locator('.q-images img').nth(2)).to_have_attribute('src','/api/admin/quality/image/page07')
                        loaded_images(root)
                        root.scroll_into_view_if_needed();dims=page.evaluate('() => ({viewport:innerWidth,document:document.documentElement.scrollWidth})');assert dims['document']<=dims['viewport'],dims
                        page.screenshot(path=str(output/f'w06-review-{width}.png'),full_page=True)
                        response=context.request.get(base+'/api/admin/quality');before=response.json();p=next(p for p in before['pages'] if p['page_id']=='page07')
                        assert all(x['comparison'] is None for x in before['pages'])
                        note=f'SYNTHETIC_BROWSER_TEST_NOT_HUMAN {width}: <b>private note</b>'
                        root.get_by_label('Админы дотоод тэмдэглэл',exact=True).fill(note)
                        root.get_by_label('Үзэгдлийн нэмэлт ажиглалт',exact=True).select_option('ISSUE')
                        root.get_by_role('button',name='Хуудасны үнэлгээ хадгалах',exact=True).focus();page.keyboard.press('Enter')
                        expect(root.locator('.q-comparison')).to_be_visible();expect(root.get_by_label('Админы дотоод тэмдэглэл',exact=True)).to_have_value(note)
                        assert root.locator('b').count()==0
                        stale=context.request.post(base+'/api/admin/quality/review',headers={'X-Story-Local':'1'},data={'page_id':'page07','version':p['version'],'binding_sha256':p['binding_sha256'],'labels':{r['id']:'UNKNOWN' for r in p['cases']}})
                        assert stale.status==400
                        page.reload();expect(root.locator('.q-comparison')).to_be_visible();expect(root.get_by_label('Админы дотоод тэмдэглэл',exact=True)).to_have_value(note)
                        root.get_by_role('button',name='Засварын DRAFT бэлтгэх',exact=True).click();expect(root.locator('.q-draft')).to_contain_text('"generation_authorized": false')
                        root.get_by_role('button',name='Шалгах төлөвлөгөө бэлтгэх',exact=True).click();expect(root.locator('.q-draft')).to_contain_text('NO_MODEL_EXECUTION')
                        # Alter only an isolated copy; current source originals stay untouched.
                        (images/'page07.png').write_bytes(b'changed isolated browser fixture')
                        page.reload();expect(root.locator('.error')).to_contain_text('STALE');expect(root.locator('.q-comparison')).to_have_count(0)
                        expect(root.get_by_role('button',name='Хуудасны үнэлгээ хадгалах',exact=True)).to_be_disabled()
                        customer=browser.new_context()
                        try:
                            assert customer.request.post(base+'/api/login',headers={'X-Story-Local':'1'},data={'username':'quality_customer','password':'synthetic-password-customer'}).ok
                            for path in ('/api/admin/quality','/api/admin/quality/image/master'):
                                assert customer.request.get(base+path).status==403
                            for action in ('import','review','draft','plan'):
                                assert customer.request.post(base+'/api/admin/quality/'+action,headers={'X-Story-Local':'1'},data={}).status==403
                            assert note not in customer.request.get(base+'/api/orders').text()
                        finally:customer.close()
                        page.locator('#logout').click();expect(root).to_be_hidden();expect(root).to_be_empty()
                        assert not errors,errors;assert not external,external
                        context.close()
                        results['flows'][str(width)]={'status':'PASS','images':'REAL_SHA_BOUND_EXISTING_AI','page_groups':13,'imported_cases':58,
                            'all_pages_rendered':True,'blind_before_save':True,'compare_only_after_save':True,'keyboard_save_reload':True,
                            'stale_cas_and_pixel_guard':True,'customer_isolation_and_logout_cleanup':True,'draft_and_plan_only':True,
                            'dimensions':dims,'screenshot':f'w06-review-{width}.png','external_browser_requests':0,
                            'test_labels':'SYNTHETIC; discarded isolated database, not human annotations'}
                finally:
                    if server:server.shutdown();server.server_close()
                    fixture.tearDown()
        finally:browser.close()
    results.update(status='PASS',paid_api_calls=0,new_image_generations=0,new_model_calls=0,production='NOT_READY')
    (output/'browser-results.json').write_bytes((json.dumps(results,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(results))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--chrome',type=Path,default=Path('C:/Program Files/Google/Chrome/Application/chrome.exe'));a=p.parse_args();main(a.output,a.chrome)
