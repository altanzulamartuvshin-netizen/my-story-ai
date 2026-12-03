"""Real Chromium browser E2E for the fictional local flow. No external providers."""
import os, sys, tempfile, subprocess, pathlib, time, json, shutil, socket
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import requests

def run():
    with tempfile.TemporaryDirectory() as tmp:
        env=os.environ.copy();env.update(STORY_DATA_DIR=tmp,STORY_ENABLE_AI='0')
        subprocess.run([sys.executable,'-c',"import studio;studio.init();studio.create_user('pilot_admin','synthetic-admin-pass','admin')"],cwd=ROOT,env=env,check=True)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'studio.py','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        checks=[]
        try:
            for _ in range(100):
                try:
                    if requests.get(base+'/api/health',timeout=1).ok:break
                except requests.RequestException:time.sleep(.1)
            else:raise RuntimeError('Server startup failed')
            checks.append('HTTP health PASS')
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);ctx=browser.new_context(accept_downloads=True,viewport={'width':1365,'height':900});page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base)
                def auth(name,pw,signup=False):
                    page.locator('#username').fill(name);page.locator('#password').fill(pw)
                    page.get_by_role('button',name='Бүртгүүлэх' if signup else 'Нэвтрэх',exact=True).click();page.locator('#workspace').wait_for(state='visible')
                def wait_state(state):
                    for _ in range(120):
                        page.locator('#refresh').click();page.wait_for_timeout(100)
                        if page.locator('.state').filter(has_text=state).count():return
                        page.wait_for_timeout(100)
                    raise AssertionError(f'Expected {state}: '+page.locator('#orders').inner_text())
                auth('pilot_user','synthetic-user-pass',True);checks.append('Browser signup/login PASS')
                page.locator('#nickname').fill('Наран');page.locator('#age').fill('3');page.locator('#consent').check();page.get_by_role('button',name='Дүр хадгалах').click();page.locator('#ideas .tile').first.wait_for();assert page.locator('#ideas .tile').count()==3;checks.append('Consent + three template story ideas PASS')
                page.get_by_role('button',name='Энэ санааг сонгох').first.click();wait_state('STYLE_PREVIEW');assert page.locator('img[src*="/asset/style"]').count()==3
                for img in page.locator('img[src*="/asset/style"]').all():assert img.evaluate('(e)=>e.complete && e.naturalWidth>0')
                page.screenshot(path=str(ROOT/'evidence/exec02/browser_styles.png'),full_page=True);checks.append('Three labeled non-AI visual previews PASS')
                oid=page.locator('.order').get_attribute('data-order');page.get_by_role('button',name='Сонгох B',exact=True).click();wait_state('PREVIEW_READY');page.get_by_role('button',name='Мастер дүр ба загварыг батлах').click();wait_state('APPROVED');checks.append('Style/master approval PASS')
                page.locator('#logout').click();page.locator('#auth').wait_for(state='visible');auth('pilot_admin','synthetic-admin-pass');page.get_by_role('button',name='Туршилтыг зөвшөөрөх · төлбөргүй').click();page.wait_for_timeout(200);page.locator('#logout').click();page.locator('#auth').wait_for(state='visible');auth('pilot_user','synthetic-user-pass');checks.append('Separate admin test authorization, no payment PASS')
                page.get_by_role('button',name='10 хуудаст ном бүтээх').click();wait_state('BOOK_REVIEW');assert page.get_by_text('Файлын QA: PASS',exact=False).count();assert page.get_by_role('link',name='PDF татах').count()==0
                denied=ctx.request.get(base+f'/api/orders/{oid}/asset/book');assert denied.status==403
                page.locator('#logout').click();page.locator('#auth').wait_for(state='visible');auth('pilot_admin','synthetic-admin-pass');page.get_by_role('button',name='Техникийн fixture ном гаргах').click();wait_state('READY');page.locator('#logout').click();page.locator('#auth').wait_for(state='visible');auth('pilot_user','synthetic-user-pass');wait_state('READY');checks.append('Book review gate + private library PASS')
                sample=ROOT/'samples/exec02_browser_fixture';sample.mkdir(exist_ok=True)
                for label,filename in [('PDF татах','FIXTURE_BOOK_10P.pdf'),('Цахим ном татах','FIXTURE_FLIPBOOK.html')]:
                    with page.expect_download() as info:page.get_by_role('link',name=label).click()
                    info.value.save_as(sample/filename)
                for s in ['A','B','C']:
                    response=ctx.request.get(base+f'/api/orders/{oid}/asset/style{s}');assert response.ok;(sample/f'STYLE_{s}_NON_AI.png').write_bytes(response.body())
                order=ctx.request.get(base+f'/api/orders/{oid}').json();(sample/'PARENT_GUIDE_NOT_REVIEWED.json').write_text(json.dumps(order['guide'],ensure_ascii=False,indent=2),encoding='utf8');(sample/'QA.json').write_text(json.dumps(order['quality'],ensure_ascii=False,indent=2),encoding='utf8')
                page.screenshot(path=str(ROOT/'evidence/exec02/browser_ready.png'),full_page=True)
                # Mobile layout checks and offline flipbook interactive controls.
                page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth');page.screenshot(path=str(ROOT/'evidence/exec02/browser_mobile.png'),full_page=True);checks.append('Mobile layout no horizontal overflow PASS')
                reader=ctx.new_page();reader.goto((sample/'FIXTURE_FLIPBOOK.html').as_uri());reader.wait_for_timeout(400);assert reader.locator('img').count()>0;checks.append('Offline flipbook browser open PASS');reader.close()
                other=browser.new_context();op=other.new_page();op.goto(base);op.locator('#username').fill('other_user');op.locator('#password').fill('synthetic-other-pass');op.get_by_role('button',name='Бүртгүүлэх').click();op.locator('#workspace').wait_for(state='visible');assert other.request.get(base+f'/api/orders/{oid}').status==403;assert other.request.get(base+f'/api/orders/{oid}/asset/book').status==403;checks.append('Cross-account order and asset isolation PASS');other.close()
                assert not errors,errors;checks.append('No browser JS exceptions PASS')
                browser.close()
        finally:p.terminate();p.wait(timeout=10)
        print('\n'.join(checks));(ROOT/'evidence/exec02/BROWSER_RESULTS.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'status':'PASS','provider':'DEMO_FIXTURE'},indent=2))
if __name__=='__main__':run()
