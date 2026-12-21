"""Run on two viewport sizes. No network is permitted during draft review."""
import argparse,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect


def exercise(b, page_path, movie, width, height, counts):
    page=b.new_page(viewport={'width':width,'height':height})
    errors=[]
    requests=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('request',lambda r:requests.append(r.url) if r.url.startswith('http') else None)
    page.route('http**://**/*',lambda route:route.abort())
    page.goto(page_path.resolve().as_uri())
    rows=page.locator('.line')
    total=sum(counts)
    expect(rows).to_have_count(total)
    page.locator('#open').set_input_files({'name':'wrong.mp4','mimeType':'video/mp4','buffer':b'bad'})
    expect(page.locator('#status')).to_contain_text('зөрж')
    page.locator('#open').set_input_files(str(movie))
    expect(page.locator('#status')).to_contain_text('Бэлэн',timeout=15000)
    video=page.locator('video')
    for selector,index in [('prevFrame',1),('nextFrame',2),('nextFrame',3),('prevFrame',2)]:
        page.locator('#'+selector).click()
        expect(page.locator('#frameNo')).to_contain_text('Кадр %s /'%index)
        expect(video).to_have_js_property('seeking',False)
        assert video.evaluate('v=>v.paused && Math.floor(v.currentTime*24)+1')==index
    for actor,number in zip(('girl','mother','rabbit'),counts):
        page.select_option('#role',actor)
        expect(page.locator('.line:visible')).to_have_count(number)
    page.select_option('#role','')
    page.select_option('#speed','.5')
    for k in range(total):
        rows.nth(k).click()
        expect(rows.nth(k)).to_have_attribute('aria-current','true')
        page.locator('video').evaluate("""v=>new Promise((ok,fail)=>{
          let t=setTimeout(()=>fail(Error('video did not advance')),5000);
          v.requestVideoFrameCallback(()=>{clearTimeout(t);ok(true)})
        })""")
        if k==3:
            page.locator('#ok').click()
        if k==4:
            page.locator('#bad').click()
    assert page.locator('video').evaluate('e=>e.playbackRate')==.5
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    with page.expect_download() as grab:
        page.locator('#save').click()
    report=json.load(open(grab.value.path()))
    assert report['results'][3]['review']=='ok' and not report['release_allowed']
    assert report['results'][4]['review']=='bad'
    assert report['results'][4]['frame_1based']>0
    assert sum(x['review']=='unchecked' for x in report['results'])==total-2
    def restore(r):
        page.locator('#restore').set_input_files({'name':'saved.json','mimeType':'application/json','buffer':json.dumps(r).encode()})
    invalid=json.loads(json.dumps(report))
    invalid['results'][4]['frame_1based']=0
    restore(invalid)
    expect(page.locator('#status')).to_contain_text('зөрчилтэй')
    restore(dict(report,movie_sha256='0'*64))
    expect(page.locator('#status')).to_contain_text('зөрчилтэй')
    rows.nth(3).click()
    page.locator('#clear').click()
    expect(page.locator('#count')).to_contain_text('1 /')
    restore(report)
    expect(page.locator('#status')).to_contain_text('сэргээсэн')
    expect(page.locator('#count')).to_contain_text('2 /')
    expect(rows.nth(3)).to_have_attribute('data-mark','ok')
    report['results'][0]['review']='ok'
    report['results'][4]['review']='ok'
    restore(report)
    expect(page.locator('#status')).to_contain_text('зөрчилтэй')
    expect(page.locator('#count')).to_contain_text('2 /')
    page.locator('#next').click()
    expect(rows.nth(5)).to_have_attribute('aria-current','true')
    page.locator('#all').click()
    expect(page.locator('#caption')).to_have_text('')
    assert page.locator('video').evaluate('v=>v.currentTime')<2
    if page.locator('#scenes').is_visible():
        scene=page.locator('#jump')
        scene_count=scene.locator('option').count()
        for idx in range(scene_count):
            start=int(scene.locator('option').nth(idx).get_attribute('value'))
            scene.select_option(index=idx)
            page.locator('#jumpStart').click()
            expect(video).to_have_js_property('seeking',False)
            assert video.evaluate('v=>v.paused && Math.floor(v.currentTime*24)')==start
        page.locator('#kind').select_option('pose')
        page.locator('#pin').click()
        page.locator('#pin').click()
        tags=page.locator('#pins button')
        expect(tags).to_have_count(1)
        with page.expect_download() as export:
            page.locator('#save').click()
        notes=json.load(open(export.value.path()))
        assert notes['issues']==[dict(shot=scene_count,frame_1based=start+1,kind='pose')]
        page.locator('#unpin').click()
        expect(tags).to_have_count(0)
        invalid=json.loads(json.dumps(notes))
        invalid['issues'].append(dict(shot=1,frame_1based=0,kind='eyes'))
        restore(invalid)
        expect(page.locator('#status')).to_contain_text('зөрчилтэй')
        expect(tags).to_have_count(0)
        restore(notes)
        expect(tags).to_have_count(1)
        scene.select_option(index=0)
        tags.first.click()
        expect(video).to_have_js_property('seeking',False)
        assert video.evaluate('v=>Math.floor(v.currentTime*24)')==start
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        print(width,height,'checked',scene_count,'scenes and issue round trip')
    assert not errors and not requests,(errors,requests)
    page.close()
    print(width,height,f'passed, {total}/{total} selections, no HTTP requests')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('html',type=Path)
    parser.add_argument('movie',type=Path)
    parser.add_argument('--counts',type=int,nargs=3,default=(6,2,4),metavar=('GIRL','MOTHER','RABBIT'))
    a=parser.parse_args()
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.getenv('CHROME_BIN'),headless=True,args=['--disable-dev-shm-usage'])
        for size in [(1366,800),(390,844)]:
            exercise(b,a.html,a.movie,*size,a.counts)
        b.close()
