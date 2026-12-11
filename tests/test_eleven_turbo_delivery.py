import asyncio
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
import wave
import zipfile
from unittest.mock import patch
import eleven_turbo_batch as batch
import eleven_turbo_delivery as delivery


class DeliveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.source = cls.root / 'source.mp4'
        cls.book = cls.root / 'book.html'
        # Short-to-encode 120-second technical fixture, not a generated film.
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
                        'color=c=navy:s=1920x1080:r=24:d=120','-f','lavfi','-i',
                        'sine=frequency=220:sample_rate=24000:duration=120',
                        '-c:v','libx264','-preset','ultrafast','-threads','2',
                        '-pix_fmt','yuv420p','-c:a','aac','-t','120',str(cls.source)],
                       check=True,timeout=90)
        cls.book.write_text('<html><head></head><body><main></main><script>const $=x=>document.getElementById(x);function go(p,a){}</script></body></html>',encoding='utf8')
        cls.mp3 = subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
                        'sine=frequency=440:sample_rate=24000:duration=0.5','-c:a','libmp3lame',
                        '-f','mp3','pipe:1'],check=True,capture_output=True,timeout=15).stdout
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=self.root)
        self.job=Path(self.temp.name)/'job'
        self.calls=0
        self.source_hash=batch.digest(self.source.read_bytes())
        self.book_hash=batch.digest(self.book.read_bytes())
    def tearDown(self): self.temp.cleanup()
    def generate(self, through=12):
        async def fixture(*args): self.calls+=1;return self.mp3
        options=dict(voice_id='A'*20,approved_chars=414,api_key='local-test-only',provider=fixture)
        asyncio.run(batch.run_batch(self.job,through_scene=1,**options))
        if through>1:
            batch.approve_audition(self.job,batch.status(self.job)['audition_sha256'])
            asyncio.run(batch.run_batch(self.job,through_scene=through,**options))
    def build(self):
        with patch.multiple(delivery,VIDEO_SHA=self.source_hash,BOOK_SHA=self.book_hash):
            return delivery.build(self.job,self.source,self.book)
    def test_incomplete_job_blocks_before_mux(self):
        self.generate(1)
        with self.assertRaises(ValueError):self.build()
        self.assertFalse((self.job/delivery.OUTPUT).exists())
        self.assertEqual(self.calls,1)
    def test_wrong_source_is_rejected(self):
        self.generate()
        self.source_hash='0'*64
        with self.assertRaises(ValueError):self.build()
        self.assertFalse((self.job/delivery.OUTPUT).exists())
    def test_wrong_book_is_rejected(self):
        self.generate()
        self.book_hash='0'*64
        with self.assertRaises(ValueError):self.build()
    def test_complete_job_exports_video_book_and_audio_without_calls(self):
        self.generate()
        result=self.build();self.assertEqual(self.calls,12)
        self.assertFalse(result['release_allowed']);self.assertFalse(result['provider_verified'])
        self.assertEqual(result['frames'],2880);self.assertEqual(result['duration_s'],120)
        p=self.job/delivery.OUTPUT
        with zipfile.ZipFile(p) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{'reader.html','narrated.html','narration.wav','movie.mp4','receipt.json'})
            r=json.loads(z.read('receipt.json'))
            for n,h in r['artifacts'].items(): self.assertEqual(batch.digest(z.read(n)),h)
            self.assertEqual(z.read('reader.html'),self.book.read_bytes())
            self.assertIn(b'id="narrationAudio"',z.read('narrated.html'))
            self.assertIn(b'120000',str(r['duration_s']*1000).encode())
            with wave.open(io.BytesIO(z.read('narration.wav'))) as w:
                self.assertEqual(w.getnframes(),120*24000)
    def test_changed_ledger_rejected(self):
        self.generate()
        with closing(sqlite3.connect(self.job/'state.sqlite3')) as c:
            with c: c.execute("UPDATE attempts SET wav=? WHERE scene=7",(b'wrong',))
        with self.assertRaises(ValueError): self.build()
    def test_existing_output_preserved(self):
        self.generate();p=self.job/delivery.OUTPUT;p.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):self.build()
        self.assertEqual(p.read_bytes(),b'keep')
    def test_different_model_in_ledger_rejected(self):
        self.generate()
        with closing(sqlite3.connect(self.job/'state.sqlite3')) as c:
            with c:
                identity=json.loads(c.execute('SELECT identity FROM job').fetchone()[0]);identity[0]='other-model'
                c.execute('UPDATE job SET identity=?',(json.dumps(identity),))
        with self.assertRaises(ValueError):self.build()

if __name__=='__main__':unittest.main()
