import base64, copy, hashlib, io, json, subprocess, tempfile, unittest, wave, zipfile
from pathlib import Path
from PIL import Image
from studio_epub import export
from studio_media import sha256
from studio_package import build_package, validate_bound_book, studio_snapshot


class PackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        im=io.BytesIO(); Image.new('RGB',(96,96),'#aabbcc').save(im,'JPEG')
        payload={'title':'Наран & найз','ratio':1,'label':'Synthetic fixture','pages':[{'alt':f'Хуудас {i+1}','src':'data:image/jpeg;base64,'+base64.b64encode(im.getvalue()).decode()} for i in range(13)]}
        template=(Path(__file__).resolve().parents[1]/'flipbook/template.html').read_text()
        cls.raw=template.replace('__BOOK_DATA__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')).encode()
        cls.order={'id':'a'*32,'state':'READY','mode':'DEMO_FIXTURE','synthetic_only':True,'release_class':'FIXTURE_ONLY','reference_kind':'description','personalization':{'fictional':True,'mode':'description','source_asset_ids':[]},'quality':{'technical_pass':True},'review_digest':'b'*64,'plan':{'title':payload['title'],'pages':[{}]*12},'assets':{'flipbook':{'file':'flipbook.html','sha256':hashlib.sha256(cls.raw).hexdigest()}}}
        cls.row={'id':'a'*32,'state':'READY','payment_state':'PILOT_AUTHORIZED','review_state':'FIXTURE_TECHNICAL_ONLY'}
        cls.book=cls.root/'book.epub';cls.book.write_bytes(export(cls.raw,cls.order,cls.row))
        cls.source=cls.root/'source';cls.source.mkdir();cls.pages=[]
        for i in range(13):
            stem=f'page-{i:02}'; wav=cls.source/(stem+'.wav'); mp4=cls.source/(stem+'.mp4')
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\x00\x00'*12000)
            subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=96x96:rate=24:duration=0.5','-an','-c:v','libx264','-threads','1',str(mp4)],check=True)
            cls.pages.append({'page':i,'audio_sha256':sha256(wav),'video_sha256':sha256(mp4)})
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):self.o=copy.deepcopy(self.order);self.r=dict(self.row);self.out=self.root/self._testMethodName
    def snapshot(self):return self.o,self.r,self.raw
    def manifest(self, kind):
        pages=copy.deepcopy(self.pages)
        if kind=='audio':
            for p in pages:p.pop('video_sha256')
        return {'schema':1,'mode':'SYNTHETIC_TEST','package_id':kind,'book_sha256':sha256(self.book),'pages':pages}
    def run_package(self,kind='book',**kw):
        return build_package(self.snapshot,kind,self.out,**kw)
    def verify(self,result,kind,expected):
        self.assertFalse(result['release_allowed']);self.assertFalse(result['checkout_enabled']);self.assertEqual(result['package_id'],kind)
        self.assertEqual(set(result['artifacts']),expected)
        for name,digest in result['artifacts'].items():self.assertEqual(sha256(self.out/name),digest)
        self.assertEqual(json.loads((self.out/'receipt.json').read_text()),result)
        self.assertEqual(set(p.name for p in self.out.iterdir()),expected|{'receipt.json'})
    def reject(self,kind='book',exc=ValueError,**kw):
        with self.assertRaises(exc):self.run_package(kind,**kw)
        self.assertFalse(self.out.exists())
    def test_book(self):
        r=self.run_package();self.verify(r,'book',{'book.epub','reader.html'});self.assertEqual(r['price_mnt'],19900)
        self.assertIn('Content-Security-Policy',(self.out/'reader.html').read_text())
    def test_audio(self):
        r=self.run_package('audio',book=self.book,source=self.source,manifest=self.manifest('audio'));self.verify(r,'audio',{'book.epub','reader.html','narrated.html','narration.mp3'});self.assertEqual(r['price_mnt'],25900);self.assertEqual(r['audio_duration_s'],6.5)
    def test_animation(self):
        r=self.run_package('animation',book=self.book,source=self.source,manifest=self.manifest('animation'));self.verify(r,'animation',{'book.epub','reader.html','narrated.html','narration.mp3','animation.mp4'});self.assertEqual(r['price_mnt'],39900);self.assertEqual(r['video_frames'],156);self.assertLessEqual(r['av_delta_ms'],42)
    def test_revoked_or_unreviewed(self):
        for field,value in [('payment_state','REFUNDED'),('review_state','PENDING')]:
            self.r=dict(self.row);self.r[field]=value;self.reject(exc=PermissionError)
        self.r=dict(self.row);self.o['state']='BOOK_REVIEW';self.reject(exc=PermissionError)
    def test_real_data_blocked(self):
        self.o['personalization']['source_asset_ids']=['private-photo'];self.reject(exc=PermissionError)
    def test_production_media_blocked(self):
        m=self.manifest('audio');m['mode']='OPERATOR_PREVIEW_ONLY';self.reject('audio',book=self.book,source=self.source,manifest=m)
    def test_unbound_book(self):
        b=self.root/'tampered.epub'
        with zipfile.ZipFile(self.book) as z:files={i.filename:z.read(i) for i in z.infolist()}
        files['EPUB/page-00.xhtml']=files['EPUB/page-00.xhtml'].replace(b'image-00.jpg',b'image-01.jpg')
        with zipfile.ZipFile(b,'w') as z:
            for k,v in files.items():z.writestr(k,v)
        m=self.manifest('audio');m['book_sha256']=sha256(b);self.reject('audio',book=b,source=self.source,manifest=m)
    def test_cross_day_book(self):
        b=self.root/'old.epub'
        with zipfile.ZipFile(self.book) as z:files={i.filename:z.read(i) for i in z.infolist()}
        import re
        files['EPUB/package.opf']=re.sub(rb'\d{4}-\d{2}-\d{2}T00:00:00Z',b'2025-01-01T00:00:00Z',files['EPUB/package.opf'])
        with zipfile.ZipFile(b,'w') as z:
            for k,v in files.items():z.writestr(zipfile.ZipInfo(k),v,compress_type=zipfile.ZIP_STORED if k=='mimetype' or k.endswith('.jpg') else zipfile.ZIP_DEFLATED)
        validate_bound_book(b,export(self.raw,self.o,self.r))
    def test_payment_revocation_during_build(self):
        calls=[]
        def load():
            calls.append(1)
            return self.o,({**self.r,'payment_state':'REFUNDED'} if len(calls)>1 else self.r),self.raw
        with self.assertRaises(PermissionError):build_package(load,'book',self.out)
        self.assertFalse(self.out.exists())
    def test_collision_preserves_existing(self):
        self.out.mkdir();(self.out/'keep').write_text('old')
        with self.assertRaises(FileExistsError):self.run_package()
        self.assertEqual((self.out/'keep').read_text(),'old')
    def test_manifest_required(self):self.reject('audio')
    def test_unknown_package(self):self.reject('other')
    def test_studio_adapter_blocks_private_order_before_asset_read(self):
        import sys, threading, types
        from unittest.mock import Mock, patch
        self.o['synthetic_only']=False
        asset=Mock(side_effect=AssertionError('Private asset must not be read'))
        studio=types.SimpleNamespace(WRITE=threading.RLock(),session=lambda token:{'role':'admin'},get_order=lambda u,i:{**self.r,'engine_token':'fixture-token'})
        engine=types.SimpleNamespace(LOCK=threading.RLock(),load=lambda i,t:self.o,asset=asset)
        qa=types.SimpleNamespace(review_digest=lambda o:o['review_digest'])
        with patch.dict(sys.modules,{'studio':studio,'engine':engine,'character_qa':qa}):
            with self.assertRaises(PermissionError):studio_snapshot(self.o['id'],'fixture-session')
        asset.assert_not_called()
    def test_studio_adapter_blocks_changed_review_before_asset_read(self):
        import sys, threading, types
        from unittest.mock import Mock, patch
        asset=Mock(side_effect=AssertionError('Changed review must not be read'))
        studio=types.SimpleNamespace(WRITE=threading.RLock(),session=lambda token:{'role':'admin'},get_order=lambda u,i:{**self.r,'engine_token':'fixture-token'})
        engine=types.SimpleNamespace(LOCK=threading.RLock(),load=lambda i,t:self.o,asset=asset)
        qa=types.SimpleNamespace(review_digest=lambda o:'c'*64)
        with patch.dict(sys.modules,{'studio':studio,'engine':engine,'character_qa':qa}):
            with self.assertRaises(PermissionError):studio_snapshot(self.o['id'],'fixture-session')
        asset.assert_not_called()
    def test_changed_review_during_build(self):
        calls=[]
        def load():
            calls.append(1)
            return ({**self.o,'review_digest':'c'*64} if len(calls)>1 else self.o),self.r,self.raw
        with self.assertRaises(PermissionError):build_package(load,'book',self.out)
        self.assertFalse(self.out.exists())

if __name__=='__main__':unittest.main()
