"""Run against the actual, already-rendered local job; never modifies review/config."""
import argparse,json,os,sys,threading,uuid,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
import config,studio,scene3d_pilot as sp
import scene3d_contract as c

def wait_video(vid,prop,threshold):
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        val=vid.evaluate('(e,prop)=>e[prop]',prop)
        if val>=threshold:return
        err=vid.evaluate('(e)=>e.error&&e.error.message')
        if err:raise RuntimeError(err)
        time.sleep(.15)
    raise AssertionError(f'Video {prop} did not reach {threshold}')

def main():
    p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('job_id');p.add_argument('screenshots',type=Path)
    p.add_argument('--browser',default='/usr/bin/chromium');p.add_argument('--fixture',action='store_true');a=p.parse_args()
    root=a.data/'scene3d-pilots'/a.job_id;rep=sp.preview_report(root)
    assert rep['media']['video_frames']==c.FRAMES
    a.screenshots.mkdir(parents=True,exist_ok=True)
    env={'STORY_SCENE3D_PILOT_PREVIEW':'1','STORY_PREVIEW':'0','STORY_BIND':'127.0.0.1','STORY_CODESPACE_PILOT':'0','CODESPACES':'false'}
    result={'job_id':a.job_id,'actual_rendered_assets':not a.fixture,'viewports':[],'release_allowed':False}
    with patch.object(config,'DATA',a.data),patch.dict(os.environ,env):
        studio.init();username='qa_'+uuid.uuid4().hex[:12];studio.create_user(username,'scene3d-local-qa-password','admin')
        server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
        with patch.object(studio,'PORT',server.server_address[1]):
            th=threading.Thread(target=server.serve_forever,daemon=True);th.start();url=f'http://127.0.0.1:{studio.PORT}'
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(executable_path=a.browser,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required'])
                    ctx=browser.new_context(viewport={'width':1280,'height':900})
                    assert ctx.request.post(url+'/api/login',data={'username':username,'password':'scene3d-local-qa-password'},headers={'X-Story-Local':'1'}).status==200
                    page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                    page.goto(url+'/studio')
                    index=page.locator('#scene3dPilot');expect(index).to_be_visible(timeout=15000)
                    link=index.get_by_role('link',name='3D бичлэг, кадр үзэх');expect(link).to_be_visible()
                    assert a.job_id in link.get_attribute('href')
                    link.click();expect(page.get_by_role('heading',name='3D дүрийн үйлдлийн туршилт')).to_be_visible()
                    expect(page.locator('img')).to_have_count(3)
                    for img in page.locator('img').all():expect(img).to_have_js_property('naturalWidth',c.SIZE[0])
                    vid=page.locator('video');wait_video(vid,'readyState',2)
                    assert vid.evaluate('(e)=>[e.videoWidth,e.videoHeight]')==list(c.SIZE)
                    vid.evaluate('(e)=>e.play()');wait_video(vid,'currentTime',.6)
                    video_duration=vid.evaluate('(e)=>e.duration');assert abs(video_duration-c.FRAMES/c.FPS)<.08
                    vid.evaluate('(e)=>{e.pause();e.currentTime=1.4;}')
                    for width,height in ((1280,900),(390,844)):
                        page.set_viewport_size({'width':width,'height':height})
                        assert page.evaluate('() => document.documentElement.scrollWidth<=document.documentElement.clientWidth+1')
                        page.screenshot(path=str(a.screenshots/f'scene3d-{width}.png'),full_page=True)
                        result['viewports'].append({'width':width,'height':height,'no_overflow':True})
                    assert not errors,errors
                    result.update({'studio_index':True,'three_images':True,'video_playback':True,'video_duration':video_duration,'browser':browser.version})
                    browser.close()
            finally:server.shutdown();server.server_close();th.join(timeout=5)
    (a.screenshots/'browser-results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
