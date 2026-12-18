"""Optional browser smoke test with fictional drawings and mocked AI.
Run from the repo root with a separately installed Playwright and Chromium:
    python qa_private_story_browser.py --browser /path/to/chromium
No paid calls, customer photos, or deployed service access.
"""
import argparse
import re
import sys,os,threading,math,struct,subprocess
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'tests'))
sys.path.insert(0,str(root))
from test_private_photo_story import PhotoStoryTest
import studio,private_story_media as pm,story_voice_render as vr,private_photo_cast as pc
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser', required=True, help='Path to a locally installed Chromium executable')
args=parser.parse_args()
case=PhotoStoryTest();case.setUp()
server=None
try:
 d=case.approved()
 for i in range(10):case.art(d,i)
 m=case.call(pm.setup,case.u,case.pid,case.media_setup(d))
 pcm=b''.join(struct.pack('<h',int(2000*math.sin(2*math.pi*440*i/24000))) for i in range(7200))
 mp3=vr._encode(pcm)[1]
 def fake_motion(image,prompt,frames,seed,output,settings):
  subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=24','-frames:v',str(frames),'-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(output)],check=True)
 server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
 with patch.object(studio,'PORT',server.server_address[1]),patch.dict(os.environ,{'STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED':'1','STORY_PRIVATE_ELEVEN_CHAR_CEILING':'100000','ELEVENLABS_API_KEY':'QA-NOT-A-REAL-KEY','STORY_PRIVATE_WAN_OFFLINE_CONFIRMED':'1'}),patch.object(vr,'_provider',return_value=mp3),patch.object(pm,'motion_config',return_value=(None,None,None,'synthetic-qa')),patch.object(pm,'local_motion',side_effect=fake_motion):
  th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
  url=f'http://127.0.0.1:{studio.PORT}'
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=str(Path(args.browser).resolve()),args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
   context=browser.new_context(viewport={'width':1365,'height':900})
   assert context.request.post(url+'/api/login',data={'username':'story_owner','password':'test-password-owner'},headers={'X-Story-Local':'1'}).status==200
   page=context.new_page();errors=[];page.on('pageerror',lambda err:errors.append(str(err)));page.on('dialog',lambda dialog:dialog.accept())
   page.goto(url+'/private-photo-cast');page.get_by_role('button',name='Нээх',exact=True).click()
   expect(page.get_by_role('heading',name='4. Дуут ном · ElevenLabs v4')).to_be_visible()
   expect(page.get_by_text('Бүх хуудсыг агуулсан зурагт ном PDF татах')).to_be_visible()
   print('desktop book and media editor shown',flush=True)
   for label in ['Эх зохиол, яригч, хоолойн ID, дуудлагын хувилбарыг шалгасан.','Зөвхөн энэ хувилбарын унших бичвэрийг ElevenLabs-д илгээхийг зөвшөөрнө.','Байгаа кредитээ шалгасан; шинэ төлбөр/багц авахгүй.']:
    page.get_by_label(label,exact=True).check()
   page.get_by_role('button',name='Дууны хувилбар батлах').click()
   page.get_by_role('button',name='Дүр бүрийн дууны дээж үүсгэх').click()
   expect(page.locator('audio')).to_have_count(3,timeout=30000)
   while page.get_by_role('button',name='Энэ мөрийг батлах',exact=True).count():
    tile=page.get_by_role('button',name='Энэ мөрийг батлах',exact=True).first.locator('..')
    tile.get_by_label('Бичвэр бүтнээрээ зөв уншсан.').check();tile.get_by_label('Яг сонгосон дүрийн хоолой.').check()
    before=page.get_by_role('button',name='Энэ мөрийг батлах',exact=True).count()
    tile.get_by_role('button',name='Энэ мөрийг батлах',exact=True).click()
    expect(page.get_by_role('button',name='Энэ мөрийг батлах',exact=True)).to_have_count(before-1,timeout=15000)
   page.get_by_role('button',name='Үлдсэн бүх яриаг уншуулах').click()
   expect(page.locator('audio')).to_have_count(sum(len(x['lines']) for x in m['contract']['pages']),timeout=60000)
   while page.get_by_role('button',name='Энэ мөрийг батлах',exact=True).count():
    tile=page.get_by_role('button',name='Энэ мөрийг батлах',exact=True).first.locator('..')
    tile.get_by_label('Бичвэр бүтнээрээ зөв уншсан.').check();tile.get_by_label('Яг сонгосон дүрийн хоолой.').check()
    before=page.get_by_role('button',name='Энэ мөрийг батлах',exact=True).count();tile.get_by_role('button',name='Энэ мөрийг батлах',exact=True).click()
    expect(page.get_by_role('button',name='Энэ мөрийг батлах',exact=True)).to_have_count(before-1,timeout=15000)
   expect(page.get_by_role('link',name='Бүтэн дуут ном MP3 татах')).to_be_visible()
   print('all audio rows reviewed through browser; download enabled',flush=True)
   expect(page.get_by_role('link',name='Бүтэн хөдөлгөөнт кино MP4 татах')).to_have_count(0)
   page.get_by_role('button',name=re.compile('Үлдсэн .* хөдөлгөөнт үзэгдэл үүсгэх')).click()
   page.get_by_role('button',name='Үзэгдлийг батлах',exact=True).first.wait_for(timeout=90000)
   # Wait for all shots to finish, not merely the first child refresh.
   expect(page.locator('#project')).to_have_attribute('aria-busy','false',timeout=90000)
   count=page.get_by_role('button',name='Үзэгдлийг батлах',exact=True).count()
   assert count == 14, f'Expected 14 fictional QA scenes, got {count}'
   print('shot review buttons',count,flush=True)
   for _ in range(count):
    tile=page.get_by_role('button',name='Үзэгдлийг батлах',exact=True).first.locator('..')
    for label in ['Үйл явдал, сургамжтай нийцсэн бодит хөдөлгөөн.','Баталсан дүр, төрхийг хадгалсан, илүү хүнгүй.','Зөв дүр ярьж, үйлдлийн хэсэг яриагүй; дуу дүрс таарсан.','Аюулгүй.']:tile.get_by_label(label,exact=True).check()
    before=page.get_by_role('button',name='Үзэгдлийг батлах',exact=True).count();tile.get_by_role('button',name='Үзэгдлийг батлах',exact=True).click()
    expect(page.get_by_role('button',name='Үзэгдлийг батлах',exact=True)).to_have_count(before-1,timeout=20000)
   page.get_by_role('button',name='Бүтэн кино угсрах').click()
   expect(page.get_by_role('heading',name='Бүтэн киног үзэж хянах')).to_be_visible(timeout=60000)
   expect(page.get_by_role('link',name='Бүтэн хөдөлгөөнт кино MP4 татах')).to_have_count(0)
   for label in ['Эх санаа бүрэн илэрхийлэгдсэн.','Яагаад, хэрхэн үр дүнд хүрснийг ойлгомжтой үзүүлсэн.','Үйл явдал бүрэн төгссөн.','Хөдөлгөөн, дүрийн төрх, үзэгдлийн холбоо зөв.','Дүрүүд өөрсдөө ярьж, дуу дүрс таарч байна.','Насанд тохирсон, аюулгүй.']:
    # safe label also appears in other sections, scope final film block
    page.get_by_role('button',name='Бүтэн кино батлах').locator('..').get_by_label(label,exact=True).check()
   page.get_by_role('button',name='Бүтэн кино батлах').click()
   expect(page.get_by_role('link',name='Бүтэн хөдөлгөөнт кино MP4 татах')).to_be_visible(timeout=20000)
   page.set_viewport_size({'width':390,'height':844});page.get_by_role('heading',name='4. Дуут ном · ElevenLabs v4').scroll_into_view_if_needed()
   width=page.evaluate('({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth})')
   print('mobile layout',width,'JS errors',errors,flush=True)
   assert not errors and width['scroll']<=width['client']+1
   print('PASS: full browser book, audio, movie, approvals, mobile',flush=True)
   browser.close()
finally:
 if server:server.shutdown();server.server_close()
 case.doCleanups()
