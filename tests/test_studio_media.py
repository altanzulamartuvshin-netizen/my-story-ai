import copy
import math
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from studio_media import assemble, sha256


class MediaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.book = cls.root / 'book.epub'
        # A minimal deterministic book fixture; 13 ordered spine entries.
        import zipfile
        with zipfile.ZipFile(cls.book, 'w') as z:
            z.writestr('mimetype', 'application/epub+zip')
            z.writestr('EPUB/package.opf', '<package xmlns="http://www.idpf.org/2007/opf"><spine>'+''.join(f'<itemref idref="p{i:02}"/>' for i in range(13))+'</spine></package>')
        cls.src = cls.root / 'src'; cls.src.mkdir()
        cls.pages = []
        for i in range(13):
            stem=f'page-{i:02}'
            wav=cls.src/(stem+'.wav')
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed'))
                w.writeframes(b''.join(struct.pack('<h',int(3000*math.sin(2*math.pi*(330+i*17)*j/24000))) for j in range(12000)))
            mp4=cls.src/(stem+'.mp4')
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'testsrc2=size=160x120:rate=24:duration=0.5','-vf',f'hue=h={i*15}','-an','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(mp4)],check=True)
            cls.pages.append({'page':i,'audio_sha256':sha256(wav),'video_sha256':sha256(mp4)})

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def manifest(self, package='animation'):
        pages=copy.deepcopy(self.pages)
        if package=='audio':
            for p in pages: p.pop('video_sha256')
        return {'schema':1,'mode':'SYNTHETIC_TEST','package_id':package,'book_sha256':sha256(self.book),'pages':pages}

    def output(self): return self.root/ self._testMethodName
    def reject(self, manifest, exc=ValueError):
        with self.assertRaises(exc): assemble(self.book,self.src,manifest,self.output())
        self.assertFalse(self.output().exists())

    def test_audio(self):
        r=assemble(self.book,self.src,self.manifest('audio'),self.output())
        self.assertEqual(r['pages'],13);self.assertEqual(r['audio_samples'],156000)
        self.assertFalse(r['release_allowed']);self.assertTrue((self.output()/'narration.mp3').is_file())
        self.assertEqual(r['timeline'][12]['end_sample'],156000)
        self.assertFalse((self.output()/'animation.mp4').exists())

    def test_animation(self):
        r=assemble(self.book,self.src,self.manifest(),self.output())
        self.assertEqual(r['video_frames'],156);self.assertLessEqual(r['av_delta_ms'],42)
        self.assertFalse(r['release_allowed']);self.assertTrue((self.output()/'animation.mp4').is_file())
        self.assertEqual(r['artifacts']['animation.mp4'],sha256(self.output()/'animation.mp4'))

    def test_fractional_frame_boundaries(self):
        d=self.root/'fractional-src';d.mkdir();m=self.manifest()
        for i,p in enumerate(m['pages']):
            stem=f'page-{i:02}'
            wav=d/(stem+'.wav');mp4=d/(stem+'.mp4')
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\x00\x00'*(12000+137*i))
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x120:rate=24:duration=0.7','-an','-c:v','libx264','-threads','1',str(mp4)],check=True)
            p.update(audio_sha256=sha256(wav),video_sha256=sha256(mp4))
        r=assemble(self.book,d,m,self.output())
        self.assertEqual(r['audio_samples'],166686)
        self.assertEqual(r['video_frames'],167)
        for row in r['timeline']:
            self.assertLess(row['end_frame']*1000-row['end_sample'],1000)
        self.assertLessEqual(r['av_delta_ms'],42)

    def test_incomplete(self):
        m=self.manifest();m['pages'].pop();self.reject(m)
    def test_order(self):
        m=self.manifest();m['pages'][0]['page']=1;self.reject(m)
    def test_audio_hash(self):
        m=self.manifest();m['pages'][12]['audio_sha256']='0'*64;self.reject(m)
    def test_video_hash(self):
        m=self.manifest();m['pages'][12]['video_sha256']='0'*64;self.reject(m)
    def test_book_binding(self):
        m=self.manifest();m['book_sha256']='0'*64;self.reject(m)
    def test_package(self):
        m=self.manifest();m['package_id']='book';self.reject(m)
    def test_unauthorized_mode(self):
        m=self.manifest();m['mode']='PRODUCTION';self.reject(m)
    def test_existing_output(self):
        self.output().mkdir();f=self.output()/'keep';f.write_text('keep')
        with self.assertRaises(FileExistsError):assemble(self.book,self.src,self.manifest('audio'),self.output())
        self.assertEqual(f.read_text(),'keep')
    def test_short_clip(self):
        d=self.root/'short-src';d.mkdir()
        for f in self.src.iterdir(): (d/f.name).write_bytes(f.read_bytes())
        f=d/'page-12.mp4';f.unlink()
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x120:rate=24:duration=0.1','-an','-c:v','libx264','-threads','1',str(f)],check=True)
        m=self.manifest();m['pages'][12]['video_sha256']=sha256(f)
        with self.assertRaises(ValueError):assemble(self.book,d,m,self.output())
        self.assertFalse(self.output().exists())
    def test_symlink(self):
        d=self.root/'link-src';d.mkdir()
        for f in self.src.iterdir(): (d/f.name).symlink_to(f)
        with self.assertRaises(ValueError):assemble(self.book,d,self.manifest('audio'),self.output())
        self.assertFalse(self.output().exists())

if __name__=='__main__':unittest.main()
