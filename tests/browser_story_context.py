"""New story UI tests on an isolated fixture and read-only on running W07 Studio."""
import argparse,json,os,re,sqlite3,sys,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
os.environ['STORY_ENABLE_AI']='0'
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from playwright.sync_api import sync_playwright,expect
import studio
from test_product_quality import ProductQuality


def login(context,base,username,password):
    result=context.request.post(base+'/api/login',headers={'X-Story-Local':'1'},data={'username':username,'password':password})
    assert result.ok


def image_ready(root):
    for im in root.locator('.q-images img').all():expect(im).to_have_js_property('naturalWidth',1024)
    expect(root.locator('#qualityCrop')).to_have_attribute('data-region',re.compile('.+'))


def exercise(page,base,*,all_pages=False):
    source=json.loads((ROOT/'samples/naran_verified_manuscript.json').read_bytes());texts={r['page_id']:r['text'] for r in source['pages']};texts['cover']=source['title']
    page.goto(base+'/studio#quality-page12');root=page.locator('#productQuality')
    expect(root.locator('.q-manuscript')).to_have_text(texts['page12'])
    expect(root.locator('.q-character-form select[data-case-id]')).to_have_count(4)
    for field in root.locator('.q-character-form select[data-case-id]').all():expect(field).to_have_value('CONSISTENT')
    expect(root.locator('.q-story-status')).to_contain_text('хүлээгдэж')
    expect(root.locator('.q-story-comparison')).to_have_count(0)
    expect(root.locator('.q-unapproved')).to_have_text('Лавлах дүр батлагдаагүй')
    image_ready(root)
    assert root.locator('.q-story-header').bounding_box()['y']<root.locator('.q-images').bounding_box()['y']
    root.locator('.q-neighbors summary').click();expect(root.locator('.q-neighbors')).to_contain_text(texts['page11'])
    root.get_by_role('button',name='Өмнөх хуудас',exact=True).click();expect(root.locator('.q-manuscript')).to_have_text(texts['page11'])
    root.get_by_role('button',name='Дараагийн хуудас',exact=True).click();expect(root.locator('.q-manuscript')).to_have_text(texts['page12'])
    for field in root.locator('.q-character-form select[data-case-id]').all():expect(field).to_have_value('CONSISTENT')
    keys=list(texts) if all_pages else ['page07','page12']
    for key in keys:
        root.locator('#qualityPage').select_option(key);expect(root.locator('.q-manuscript')).to_have_text(texts[key]);image_ready(root)
        expect(root.locator('.q-expectations')).to_contain_text('Дүр:');expect(root.locator('.q-expectations')).to_contain_text('Эд зүйл:')
        expect(root.locator('.q-expectations')).to_contain_text('Орчин:');expect(root.locator('.q-expectations')).to_contain_text('Үйлдэл:')
    root.locator('#qualityPage').select_option('page07');expect(root.locator('.q-manuscript')).to_have_text(texts['page07'])
    expect(root.locator('.q-expectations')).to_contain_text('Ээж');expect(root.locator('.q-expectations')).to_contain_text('тууз')
    root.locator('#qualityPage').select_option('page12');expect(root.locator('.q-manuscript')).to_have_text(texts['page12']);image_ready(root)
    dimensions=page.evaluate('() => ({viewport:innerWidth,document:document.documentElement.scrollWidth})');assert dimensions['document']<=dimensions['viewport'],dimensions
    return root,dimensions


def main(output,live):
    output.mkdir(parents=True,exist_ok=True);results={'isolated':{},'live':{},'actual_human_reviews_written_by_test':0}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
        results['browser']=browser.version
        try:
            fixture=ProductQuality();fixture.setUp();server=None
            try:
                body=fixture.body('page12');p=next(p for p in fixture.view()['pages'] if p['page_id']=='page12')
                body['labels']={r['id']:'CONSISTENT' if r['kind']=='CHARACTER' else 'UNKNOWN' for r in p['cases']}
                fixture.save(body)
                with studio.db() as c:before=tuple(c.execute("SELECT * FROM quality_page_reviews WHERE page_id='page12'").fetchone())
                server=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);studio.PORT=server.server_address[1];base=f'http://127.0.0.1:{studio.PORT}'
                threading.Thread(target=server.serve_forever,daemon=True).start()
                context=browser.new_context(viewport={'width':1440,'height':1000});login(context,base,'quality_admin','synthetic-password-admin');page=context.new_page()
                root,_=exercise(page,base,all_pages=True)
                prior=context.request.get(base+'/api/admin/quality').json();p=next(p for p in prior['pages'] if p['page_id']=='page12');story=p['story_review']
                root.locator('.q-story-form select[data-story-check=action]').select_option('MISMATCH')
                root.get_by_label('Зохиолын нийцлийн ерөнхий дүн',exact=True).select_option('ISSUE')
                root.get_by_label('Зохиолын үнэлгээний дотоод тэмдэглэл',exact=True).fill('SYNTHETIC_BROWSER_NOT_HUMAN')
                root.get_by_role('button',name='Зохиолын нийцлийг хадгалах',exact=True).click();expect(root.locator('.q-story-comparison')).to_be_visible()
                with studio.db() as c:assert tuple(c.execute("SELECT * FROM quality_page_reviews WHERE page_id='page12'").fetchone())==before
                page.reload();expect(root.locator('.q-story-form select[data-story-check=action]')).to_have_value('MISMATCH')
                for field in root.locator('.q-character-form select[data-case-id]').all():expect(field).to_have_value('CONSISTENT')
                stale=context.request.post(base+'/api/admin/quality/story-review',headers={'X-Story-Local':'1'},data={'page_id':'page12','version':story['version'],'binding_sha256':story['binding_sha256'],'checks':story['checks'],'signals':story['signals']})
                assert stale.status==400
                results['isolated']={'status':'PASS','save_reload_story_separate':True,'legacy_character_row_unchanged':True,'stale_story_CAS':True,'all_13_manuscripts_and_requirements_rendered':True,'labels':'SYNTHETIC ONLY; fixture discarded'}
                context.close()
            finally:
                if server:server.shutdown();server.server_close()
                fixture.tearDown()
            # Actual running service: login, navigation and screenshots only. No review POST.
            db=ROOT/'.venv/w06-review-workspace/studio.sqlite3'
            def live_rows():
                c=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
                try:return c.execute('SELECT * FROM quality_page_reviews ORDER BY page_id').fetchall(),c.execute('SELECT count(*) FROM quality_story_reviews').fetchone()[0]
                finally:c.close()
            before=live_rows();fields=dict(line.split(': ',1) for line in (ROOT/'.venv/w07-operator-access.txt').read_text(encoding='utf-8').splitlines() if ': ' in line)
            for width in (390,768,1440):
                context=browser.new_context(viewport={'width':width,'height':1100});external=[];errors=[]
                def route(r):
                    if r.request.url.startswith(live+'/'):r.continue_()
                    else:external.append(r.request.url);r.abort()
                context.route('**/*',route);login(context,live,fields['Username'],fields['Password']);page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                root,dims=exercise(page,live,all_pages=width==1440);root.scroll_into_view_if_needed();page.screenshot(path=str(output/f'w07-context-live-{width}.png'),full_page=True)
                assert not errors,errors;assert not external,external
                context.request.post(live+'/api/logout',headers={'X-Story-Local':'1'},data={});context.close()
                results['live'][str(width)]={'status':'PASS','url':live+'/studio','dimensions':dims,'four_saved_character_values_visible':True,'context_and_neighbors':True,'unapproved_mother_placeholder':True,'review_writes':0,'screenshot':f'w07-context-live-{width}.png'}
            assert live_rows()==before
            results.update(status='PASS',actual_character_rows_unchanged=True,actual_story_rows_unchanged=True,new_ai_images=0,paid_api_calls=0,new_model_calls=0,production='NOT_READY')
        finally:browser.close()
    (output/'browser-results.json').write_bytes((json.dumps(results,ensure_ascii=False,indent=2)+'\n').encode());print(json.dumps(results))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--live',default='http://127.0.0.1:8776');a=p.parse_args();main(a.output,a.live)
