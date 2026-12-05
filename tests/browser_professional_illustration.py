"""Actual Studio is read-only; all submitted labels belong to discarded fixtures."""
import argparse,json,os,sqlite3,sys,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
os.environ['STORY_ENABLE_AI']='0'
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from playwright.sync_api import sync_playwright,expect
import studio
import test_product_quality as fixtures


def login(context,url,user,password):
    assert context.request.post(url+'/api/login',headers={'X-Story-Local':'1'},data={'username':user,'password':password}).ok


def rows():
    c=sqlite3.connect((ROOT/'.venv/w06-review-workspace/studio.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
    try:return {t:c.execute('SELECT * FROM '+t).fetchall() for t in ('quality_page_reviews','quality_story_reviews','continuity_registries','illustration_storyboards','illustration_reviews','illustration_sheet_reviews')}
    finally:c.close()


def open_panel(page,url):
    page.goto(url+'/studio#quality-page10')
    panel=page.locator('#productQuality .illustration-panel');panel.locator(':scope > summary').click()
    expect(panel.locator('.professional-review fieldset')).to_have_count(4)
    expect(panel.locator('.professional-art img')).to_have_js_property('naturalWidth',1024)
    expect(panel.locator('.professional-sheet img').first).to_have_js_property('naturalWidth',511)
    expect(panel.locator('.professional-result')).to_contain_text('UNKNOWN')
    expect(panel.locator('.professional-comparison')).to_have_count(0)
    return panel


def main(output,live):
    output.mkdir(parents=True,exist_ok=False);results={'isolated':{},'live':{},'production':'NOT_READY'}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True,args=['--disable-gpu']);results['chromium']=browser.version
        try:
            fixture=fixtures.ProductQuality();fixture.setUp();server=None
            try:
                server=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);studio.PORT=server.server_port
                threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
                with studio.db() as c:before={t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in ('quality_page_reviews','quality_story_reviews','continuity_registries')}
                ctx=browser.new_context(viewport={'width':1440,'height':1000});login(ctx,url,'quality_admin','synthetic-password-admin')
                initial=ctx.request.get(url+'/api/admin/illustration/naran-w05').json()
                page=ctx.new_page();panel=open_panel(page,url)
                panel.get_by_text('13 хуудасны storyboard, body plan ба source crop засах',exact=True).click()
                panel.get_by_role('button',name='Storyboard ноорог хадгалах',exact=True).click();expect(panel.locator(':scope > div')).to_have_attribute('data-professional-version','1')
                panel.get_by_label('anatomy cast_child:extra_limbs',exact=True).select_option('ISSUE')
                panel.get_by_label('W09 дотоод тэмдэглэл',exact=True).fill('SYNTHETIC_BROWSER_NOT_HUMAN')
                panel.get_by_text('Энэ зургаа өөрөө ажиглаж, сонгосон үнэлгээг хадгалж байна',exact=True).locator('input').check()
                panel.get_by_role('button',name='Дөрвөн шалгуурын үнэлгээг хадгалах',exact=True).click();expect(panel.locator('.professional-result')).to_contain_text('FAIL')
                expect(panel.locator('.professional-comparison')).to_be_attached()
                page.reload();panel=page.locator('#productQuality .illustration-panel');panel.locator(':scope > summary').click();expect(panel.get_by_label('anatomy cast_child:extra_limbs',exact=True)).to_have_value('ISSUE')
                panel.get_by_role('button',name='Чанарын алдааны засварын DRAFT',exact=True).click();expect(panel).to_contain_text('BLOCKED_NO_MASK_ADAPTER')
                stale=ctx.request.post(url+'/api/admin/illustration/naran-w05',headers={'X-Story-Local':'1'},data={'action':'save_storyboard','binding_sha256':initial['binding_sha256'],'version':0,'storyboard':initial['storyboard']});assert stale.status==400
                with studio.db() as c:assert all([tuple(r) for r in c.execute('SELECT * FROM '+t)]==v for t,v in before.items())
                ctx.close();ctx=browser.new_context();login(ctx,url,'quality_customer','synthetic-password-customer')
                assert ctx.request.get(url+'/api/admin/illustration/naran-w05').status==403
                sid=next(iter(initial['sheet_reviews']));assert ctx.request.get(url+'/api/admin/illustration/naran-w05/sheet/'+sid+'?wire=1').status==403
                ctx.close();results['isolated']={'status':'PASS','storyboard_save_reload':True,'independent_anatomy_FAIL':'SYNTHETIC_ONLY','review_restore':True,'stale_CAS':True,'repair_DRAFT_blocked':True,'customer_and_sheet_privacy':True,'legacy_reviews_unchanged':True}
            finally:
                if server:server.shutdown();server.server_close()
                fixture.tearDown()
            before=rows();access=dict(l.split(': ',1) for l in (ROOT/'.venv/w07-operator-access.txt').read_text(encoding='utf-8').splitlines() if ': ' in l)
            for width in (390,768,1440):
                ctx=browser.new_context(viewport={'width':width,'height':1100});external=[];errors=[];writes=[]
                def route(r):
                    if r.request.url.startswith(live+'/'):r.continue_()
                    else:external.append(r.request.url);r.abort()
                ctx.route('**/*',route);login(ctx,live,access['Username'],access['Password']);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:writes.append(r.url) if r.method!='GET' else None)
                panel=open_panel(page,live)
                if width==1440:
                    for key in ['cover']+[f'page{i:02d}' for i in range(1,13)]:
                        panel.get_by_label('W09 storyboard хуудас',exact=True).select_option(key)
                        expect(panel.locator('.professional-art img')).to_have_attribute('src','/api/admin/quality/image/'+key)
                        expect(panel.locator('.professional-art img')).to_have_js_property('naturalWidth',1024)
                    panel.get_by_label('W09 storyboard хуудас',exact=True).select_option('page10')
                dims=page.evaluate('({viewport:innerWidth,content:document.documentElement.scrollWidth})');assert dims['content']<=dims['viewport'],dims
                page.screenshot(path=str(output/f'w09-professional-{width}.png'),full_page=True)
                assert not writes,writes;assert not external,external;assert not errors,errors
                ctx.request.post(live+'/api/logout',headers={'X-Story-Local':'1'},data={});ctx.close()
                results['live'][str(width)]={'status':'PASS','dimensions':dims,'artwork_and_511_sheet_loaded':True,'four_controls_and_blind_review':True,'writes':0,'screenshot':f'w09-professional-{width}.png'}
            assert rows()==before
            results.update(status='PASS',actual_prior_and_new_review_tables_unchanged=True,new_human_judgments=0,new_model_calls=0,new_ai_images=0,new_reservations=0,paid_api_calls=0)
        finally:browser.close()
    (output/'browser-results.json').write_bytes((json.dumps(results,ensure_ascii=False,indent=2)+'\n').encode());print(json.dumps(results))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--live',default='http://127.0.0.1:8776');args=p.parse_args();main(args.output,args.live)
