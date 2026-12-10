import base64, hashlib, io, json, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from PIL import Image
from narrated_reader import build, page_timeline

class NarratedReader(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.book=self.root/'book.epub';self.media=self.root/'media';self.media.mkdir()
        im=io.BytesIO();Image.new('RGB',(96,96),'#aabbcc').save(im,'JPEG');self.jpeg=im.getvalue()
        with zipfile.ZipFile(self.book,'w') as z:
            z.writestr('mimetype','application/epub+zip')
            z.writestr('EPUB/package.opf','<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>\u041d\u0430\u0440\u0430\u043d &amp; \u043d\u0430\u0439\u0437</dc:title></metadata><spine>'+''.join(f'<itemref idref="p{i:02}"/>' for i in range(13))+'</spine></package>')
            for i in range(13):
                z.writestr(f'EPUB/image-{i:02}.jpg',self.jpeg)
                z.writestr(f'EPUB/page-{i:02}.xhtml',f'<html xmlns="http://www.w3.org/1999/xhtml"><body><img src="image-{i:02}.jpg" alt="Page &lt;{i}&gt;"/></body></html>')
        self.mp3=self.media/'narration.mp3'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','sine=frequency=420:sample_rate=24000:duration=6.5','-c:a','libmp3lame','-ac','1',str(self.mp3)],check=True)
        self.receipt={'schema':1,'mode':'SYNTHETIC_TEST','package_id':'audio','book_sha256':self.sha(self.book),'release_allowed':False,'pages':13,'sample_rate':24000,'audio_samples':156000,'timeline':[{'page':i,'start_sample':12000*i,'end_sample':12000*(i+1)} for i in range(13)],'artifacts':{'narration.mp3':self.sha(self.mp3)}}
        self.save()
    def tearDown(self):self.tmp.cleanup()
    def sha(self,p):return hashlib.sha256(p.read_bytes()).hexdigest()
    def save(self):(self.media/'receipt.json').write_text(json.dumps(self.receipt))
    def build(self):return build(self.book,self.media,self.root/'reader.html')
    def reject(self):
        self.save()
        with self.assertRaises((ValueError,PermissionError)):self.build()
        self.assertFalse((self.root/'reader.html').exists())
    def test_actual_audio_and_all_pages_embedded(self):
        result=self.build();html=(self.root/'reader.html').read_text()
        self.assertEqual(result['pages'],13);self.assertEqual(result['duration_s'],6.5);self.assertFalse(result['release_allowed'])
        self.assertIn(base64.b64encode(self.mp3.read_bytes()).decode(),html)
        payload=json.loads(html.split('<script id="bookData" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(len(payload['pages']),13)
        self.assertTrue(all(base64.b64decode(p['src'].split(',')[1])==self.jpeg for p in payload['pages']))
        self.assertEqual(payload['pages'][0]['alt'],'Page <0>')
        self.assertIn('Content-Security-Policy',html);self.assertIn('id="narrationAudio"',html)
    def test_wrong_book(self):self.receipt['book_sha256']='0'*64;self.reject()
    def test_wrong_audio(self):self.receipt['artifacts']['narration.mp3']='0'*64;self.reject()
    def test_bad_timeline(self):self.receipt['timeline'][5]['start_sample']+=1;self.reject()
    def test_release_gate(self):self.receipt['release_allowed']=True;self.reject()
    def test_wrong_duration(self):
        self.receipt['timeline'][-1]['end_sample']+=24000;self.receipt['audio_samples']+=24000;self.reject()
    def test_overwrite(self):
        p=self.root/'reader.html';p.write_text('keep')
        with self.assertRaises(FileExistsError):self.build()
        self.assertEqual(p.read_text(),'keep')
    def test_page_timeline(self):
        starts=page_timeline(self.receipt);self.assertEqual(starts,[i*0.5 for i in range(13)])
    def test_javascript_time_mapping_and_follow_controls(self):
        self.build();html=(self.root/'reader.html').read_text()
        sync=html.split("const narration=$('narrationAudio')",1)[1].split('</script>',1)[0]
        script="""const assert=require('node:assert/strict');const calls=[];const events={};const audio={currentTime:0,addEventListener:(name,fn)=>events[name]=fn,play:()=>Promise.resolve()};const followControl={checked:true,addEventListener:(name,fn)=>events[name]=fn};const page={textContent:''},button={};const $=id=>({narrationAudio:audio,narrationFollow:followControl,narrationPage:page,narrationFromPage:button})[id];const go=(i,animate)=>calls.push([i,animate]);const visible=()=>[6];"""
        script+="const narration=$('narrationAudio')"+sync
        script+="""
for(let i=0;i<13;i++){audio.currentTime=i/2;events.timeupdate();assert.equal(page.textContent,(i+1)+' / 13');assert.deepEqual(calls.at(-1),[i,false]);}assert.equal(narrationIndex(6.4999),12);assert.equal(narrationIndex(0.499),0);follow.checked=false;let old=calls.length;audio.currentTime=1;events.seeked();assert.equal(calls.length,old);follow.checked=true;events.change();assert.deepEqual(calls.at(-1),[2,false]);button.onclick();assert.equal(audio.currentTime,3);"""
        subprocess.run(['node','-e',script],check=True,timeout=10)
    def test_external_image_rejected(self):
        with zipfile.ZipFile(self.book) as z:items={n:z.read(n) for n in z.namelist()}
        items['EPUB/page-00.xhtml']=items['EPUB/page-00.xhtml'].replace(b'image-00.jpg',b'https://example.invalid/img.jpg')
        with zipfile.ZipFile(self.book,'w') as z:
            for n,v in items.items():z.writestr(n,v)
        self.receipt['book_sha256']=self.sha(self.book);self.reject()

if __name__=='__main__':unittest.main()
