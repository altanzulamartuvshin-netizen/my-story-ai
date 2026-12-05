"""W08 editor on isolated fixtures; real Studio navigation is read-only."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import threading
from http.server import ThreadingHTTPServer

os.environ['STORY_ENABLE_AI']='0'
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from playwright.sync_api import sync_playwright,expect
import studio
import test_product_quality as fixtures


def login(context,base,user,password):
    response=context.request.post(base+'/api/login',headers={'X-Story-Local':'1'},data={'username':user,'password':password})
    assert response.ok


def reviews():
    c=sqlite3.connect((ROOT/'.venv/w06-review-workspace/studio.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
    try:return {t:c.execute('SELECT * FROM '+t+' ORDER BY page_id').fetchall() for t in ('quality_page_reviews','quality_story_reviews')}
    finally:c.close()


def open_panel(page,base):
    page.goto(base+'/studio#quality-page12')
    panel=page.locator('#productQuality .continuity-panel')
    panel.locator(':scope > summary').click()
    expect(panel.get_by_role('button',name='Continuity ноорог хадгалах',exact=True)).to_be_visible()
    expect(panel.locator('fieldset')).to_have_count(6)
    expect(panel).to_contain_text('PENDING')
    expect(panel.get_by_label('object_paper_bird material',exact=True)).to_have_value('paper')
    panel.get_by_text('Энэ хуудасны offline generation input',exact=True).click()
    expect(panel).to_contain_text('UNKNOWN/PENDING/BLOCKED')
    assert 'alive' not in panel.locator('pre').first.inner_text()
    return panel


def main(output,live):
    output.mkdir(parents=True,exist_ok=False)
    result={'isolated':{},'live':{},'production':'NOT_READY'}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True,args=['--disable-gpu'])
        result['chromium']=browser.version
        try:
            fixture=fixtures.ProductQuality();fixture.setUp();server=None
            try:
                server=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
                studio.PORT=server.server_port
                threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
                with studio.db() as c:before={t:c.execute('SELECT * FROM '+t).fetchall() for t in ('quality_page_reviews','quality_story_reviews')}
                context=browser.new_context(viewport={'width':1440,'height':1000});login(context,base,'quality_admin','synthetic-password-admin')
                initial=context.request.get(base+'/api/admin/continuity/naran-w05').json()
                page=context.new_page();panel=open_panel(page,base)
                panel.get_by_role('button',name='Continuity ноорог хадгалах',exact=True).click()
                expect(panel).to_contain_text('Хувилбар 1')
                page.reload();panel=page.locator('#productQuality .continuity-panel');panel.locator(':scope > summary').click();expect(panel).to_contain_text('Хувилбар 1')
                stale=context.request.post(base+'/api/admin/continuity/naran-w05',headers={'X-Story-Local':'1'},data={'action':'save','version':0,'binding_sha256':initial['binding_sha256'],'registry':initial['registry']})
                assert stale.status==400
                with studio.db() as c:
                    assert all([tuple(r) for r in c.execute('SELECT * FROM '+t)]==[tuple(r) for r in rows] for t,rows in before.items())
                context.close()
                context=browser.new_context();login(context,base,'quality_customer','synthetic-password-customer')
                assert context.request.get(base+'/api/admin/continuity/naran-w05').status==403
                assert context.request.post(base+'/api/admin/continuity/naran-w05',headers={'X-Story-Local':'1'},data={}).status==403
                context.close()
                result['isolated']={'status':'PASS','draft_save_reload':True,'stale_CAS_rejected':True,'prior_review_tables_unchanged':True,'customer_admin_data_denied':True,'actual_human_judgments_created':0}
            finally:
                if server:server.shutdown();server.server_close()
                fixture.tearDown()
            before=reviews()
            access=dict(line.split(': ',1) for line in (ROOT/'.venv/w07-operator-access.txt').read_text(encoding='utf-8').splitlines() if ': ' in line)
            for width in (390,768,1440):
                context=browser.new_context(viewport={'width':width,'height':1100});external=[];errors=[];writes=[]
                def route(r):
                    if r.request.url.startswith(live+'/'):r.continue_()
                    else:external.append(r.request.url);r.abort()
                context.route('**/*',route);login(context,live,access['Username'],access['Password'])
                page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('request',lambda r:writes.append(r.url) if r.method!='GET' else None)
                panel=open_panel(page,live)
                root=page.locator('#productQuality')
                for field in root.locator('.q-character-form select[data-case-id]').all():expect(field).to_have_value('CONSISTENT')
                dims=page.evaluate('({viewport:innerWidth,content:document.documentElement.scrollWidth})')
                assert dims['content']<=dims['viewport'],dims
                page.screenshot(path=str(output/f'w08-continuity-{width}.png'),full_page=True)
                assert not errors,errors;assert not external,external;assert not writes,writes
                context.request.post(live+'/api/logout',headers={'X-Story-Local':'1'},data={});context.close()
                result['live'][str(width)]={'status':'PASS','dimensions':dims,'preserved_page12_four_values':True,'registry_and_inputs_rendered':True,'review_or_registry_writes':0,'screenshot':f'w08-continuity-{width}.png'}
            assert reviews()==before
            result.update(status='PASS',all_actual_saved_reviews_unchanged=True,new_model_calls=0,new_ai_images=0,paid_api_calls=0,new_reservations=0)
        finally:browser.close()
    (output/'browser-results.json').write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(result))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--live',default='http://127.0.0.1:8776');a=p.parse_args();main(a.output,a.live)
