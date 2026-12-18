"""Local Chromium smoke for research review form; synthetic fixture only."""
import argparse
import os
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from test_colab_cast_pilot import fixture,create_job,PID
import colab_cast_pilot as cp
import colab_cast_import as ci
import config
import studio


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--browser',required=True);parser.add_argument('--screenshots',type=Path);a=parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp);source=root/'fixture';fixture(source);data=root/'data'
        job=data/'colab-cast-pilots'/PID;create_job(job);archive=root/'fixture.zip';cp.bundle(source,archive,True);ci.import_bundle(job,archive)
        env={'STORY_COLAB_PILOT_PREVIEW':'1','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1','STORY_CODESPACE_PILOT':'0','CODESPACES':'false'}
        with patch.object(config,'DATA',data),patch.dict(os.environ,env):
            studio.init();studio.create_user('qa_operator','local-only-qa-password','admin')
            server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
            with patch.object(studio,'PORT',server.server_address[1]):
                th=threading.Thread(target=server.serve_forever,daemon=True);th.start();url=f'http://127.0.0.1:{studio.PORT}'
                try:
                    with sync_playwright() as playwright:
                        browser=playwright.chromium.launch(executable_path=a.browser,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
                        ctx=browser.new_context(viewport={'width':1280,'height':900});assert ctx.request.post(url+'/api/login',data={'username':'qa_operator','password':'local-only-qa-password'},headers={'X-Story-Local':'1'}).status==200
                        page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                        page.goto(url+'/api/admin/colab-cast-pilot/'+PID+'/image-preview')
                        expect(page.get_by_role('heading',name='Хоёр дүр ба үйлдлийн туршилт')).to_be_visible();expect(page.locator('img')).to_have_count(4)
                        for img in page.locator('img').all():assert img.evaluate('(e)=>e.complete && e.naturalWidth>0')
                        expect(page.locator('fieldset')).to_have_count(len(cp.CRITERIA))
                        for width,height in ((1280,900),(390,844)):
                            page.set_viewport_size({'width':width,'height':height});assert page.evaluate('() => document.documentElement.scrollWidth<=document.documentElement.clientWidth+1')
                            if a.screenshots:
                                a.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(a.screenshots/f'cast-review-{width}.png'),full_page=True)
                        for field in page.locator('fieldset').all():
                            field.locator('select').select_option('fail' if field.get_attribute('data-criterion')=='action_after' else 'pass');field.locator('textarea').fill('Synthetic QA observation only')
                        page.get_by_role('button',name='Үнэлгээ хадгалах').click()
                        expect(page.get_by_role('heading',name='Чанарын хяналт: FAILED_QUALITY')).to_be_visible()
                        expect(page.locator('form#cast-pilot-review')).to_have_count(0)
                        assert ci.report_view(job,'image-preview')['review']['state']=='FAILED_QUALITY';assert not errors,errors
                        browser.close();print('PASS local browser operator review form; four assets, mobile layout, failure locked; synthetic only')
                finally:server.shutdown();server.server_close();th.join(timeout=5)

if __name__=='__main__':main()
