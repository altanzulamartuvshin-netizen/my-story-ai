import copy
import json
import subprocess
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

from studio_animation import plan, run, wan_args
from studio_media import sha256


class AnimationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.source = cls.root / 'input'; cls.source.mkdir()
        cls.book = cls.root / 'book.epub'
        with zipfile.ZipFile(cls.book, 'w') as z:
            z.writestr('mimetype', 'application/epub+zip')
            z.writestr('EPUB/package.opf', '<package xmlns="http://www.idpf.org/2007/opf"><spine>'+''.join(f'<itemref idref="p{i}"/>' for i in range(13))+'</spine></package>')
        cls.pages = []
        for i in range(13):
            stem = f'page-{i:02}'
            png = cls.source / (stem+'.png')
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=c=0x{i+16:02x}769a:size=128x128','-frames:v','1','-threads','1',str(png)],check=True)
            wav = cls.source / (stem+'.wav')
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed')); w.writeframes(b'\x00\x00'*(12000+i*137))
            cls.pages.append({'page':i,'image_sha256':sha256(png),'audio_sha256':sha256(wav),'motion':'Gentle movement, preserve the approved character.'})

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def manifest(self):
        return {'schema':1,'mode':'SYNTHETIC_TEST','book_sha256':sha256(self.book),'pages':copy.deepcopy(self.pages)}

    def renderer(self, image, motion, frames, seed, output):
        self.calls.append(seed)
        subprocess.run(['ffmpeg','-v','error','-loop','1','-framerate','24','-i',str(image),'-frames:v',str(frames),'-an','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(output)],check=True)

    def setUp(self):
        self.calls=[]; self.job=self.root/self._testMethodName

    def test_plan_and_wan_args(self):
        rows=plan(self.book,self.source,self.manifest())
        self.assertEqual(len(rows),13)
        self.assertEqual(sum(r['required_frames'] for r in rows),167)
        self.assertTrue(all(r['generate_frames']>=r['required_frames'] and (r['generate_frames']-1)%4==0 for r in rows))
        args=wan_args('/gpu/python','/gpu/wan/generate.py','/gpu/weights',self.source/'page-00.png','gentle movement',13,1,self.root/'result.mp4')
        self.assertEqual(args[args.index('--task')+1],'ti2v-5B')
        self.assertEqual(args[args.index('--frame_num')+1],'13')
        self.assertNotIn('--use_prompt_extend',args)

    def test_full_automatic_assembly_and_replay(self):
        r=run(self.book,self.source,self.manifest(),self.job,self.renderer,'test-fixture-v1')
        self.assertEqual(len(self.calls),13); self.assertEqual(r['video_frames'],167)
        self.assertLessEqual(r['av_delta_ms'],42); self.assertFalse(r['release_allowed'])
        self.assertEqual(r['artifacts']['animation.mp4'],sha256(self.job/'delivery'/'animation.mp4'))
        again=run(self.book,self.source,self.manifest(),self.job,self.renderer,'test-fixture-v1')
        self.assertEqual(r,again);self.assertEqual(len(self.calls),13)

    def test_bad_input_before_any_render(self):
        m=self.manifest();m['pages'][-1]['image_sha256']='0'*64
        with self.assertRaises(ValueError):run(self.book,self.source,m,self.job,self.renderer,'test-fixture-v1')
        self.assertEqual(self.calls,[]);self.assertFalse(self.job.exists())

    def test_incomplete_or_wrong_order(self):
        for pages in (self.pages[:-1],list(reversed(self.pages))):
            m=self.manifest();m['pages']=pages
            with self.assertRaises(ValueError):plan(self.book,self.source,m)

    def test_uncertain_render_is_not_retried(self):
        def fail(*args):self.calls.append(1);raise RuntimeError('unknown result')
        with self.assertRaises(RuntimeError):run(self.book,self.source,self.manifest(),self.job,fail,'test-fixture-v1')
        with self.assertRaises(RuntimeError):run(self.book,self.source,self.manifest(),self.job,self.renderer,'test-fixture-v1')
        self.assertEqual(len(self.calls),1);self.assertFalse((self.job/'delivery').exists())
        self.assertEqual(json.loads((self.job/'state.json').read_text())['scenes'][0]['state'],'RUNNING')

    def test_short_clip_fails_closed(self):
        def short(image,motion,frames,seed,output):self.renderer(image,motion,1,seed,output)
        with self.assertRaises(ValueError):run(self.book,self.source,self.manifest(),self.job,short,'test-fixture-v1')
        self.assertFalse((self.job/'delivery').exists())

    def test_conflicting_resume(self):
        def fail(*args):raise RuntimeError('unknown result')
        with self.assertRaises(RuntimeError):run(self.book,self.source,self.manifest(),self.job,fail,'test-fixture-v1')
        with self.assertRaises(ValueError):run(self.book,self.source,self.manifest(),self.job,self.renderer,'different-engine')
        self.assertEqual(self.calls,[])

if __name__=='__main__': unittest.main()
