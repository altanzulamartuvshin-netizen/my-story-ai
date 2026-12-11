import asyncio
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
from urllib.parse import parse_qs, urlsplit
import wave
import zipfile

import eleven_turbo_batch as b

VOICE = 'A' * 20
KEY = 'test-not-a-real-secret'


class BatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mp3 = subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
            'sine=frequency=440:sample_rate=24000:duration=1.25','-c:a','libmp3lame','-f','mp3','pipe:1'],
            check=True,capture_output=True,timeout=15).stdout
        cls.wav = b.normalize_mp3(cls.mp3)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'job'
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    async def provider(self, text, voice, key):
        self.calls.append((text,voice,key))
        return self.mp3

    def run_batch(self, **kwargs):
        options = dict(voice_id=VOICE, approved_chars=414, api_key=KEY, through_scene=1, provider=self.provider)
        options.update(kwargs)
        return asyncio.run(b.run_batch(self.root, **options))

    def test_plan_exact_captions_no_spend(self):
        p=b.plan()
        self.assertEqual(p['input_characters'],414)
        self.assertEqual(p['scene_count'],12)
        self.assertEqual(p['model_id'],'eleven_v4_turbo')
        self.assertFalse(p['generation_allowed'])
        self.assertFalse(self.root.exists())

    def test_no_key_and_budget_block_before_network(self):
        for opt in ({'api_key':''},{'approved_chars':413},{'voice_id':'arbitrary-url'},{'through_scene':13}):
            with self.assertRaises((ValueError, PermissionError)):
                self.run_batch(**opt)
        self.assertFalse(self.root.exists())
        self.assertEqual(self.calls,[])

    def test_resume_skips_exact_completed_scene(self):
        r=self.run_batch(through_scene=1)
        self.assertEqual(r['completed_scenes'],1)
        self.assertEqual(r['reserved_input_characters'],38)
        self.assertFalse((self.root/'eleven_turbo_preview.zip').exists())
        b.approve_audition(self.root,b.digest(self.wav))
        r=self.run_batch(through_scene=12)
        self.assertEqual(len(self.calls),12)
        self.assertEqual(r['completed_scenes'],12)
        self.assertEqual(r['reserved_input_characters'],414)
        self.assertEqual(r['model_id'],'eleven_v4_turbo')
        self.assertFalse(r['release_allowed'])
        p=self.root/'eleven_turbo_preview.zip';before=p.read_bytes()
        with zipfile.ZipFile(p) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()),14)
            for i in range(1,13): self.assertEqual(z.read(f'scene-{i:02}.wav'),self.wav)
            receipt=json.loads(z.read('receipt.json'))
            self.assertFalse(receipt['commercial_rights_verified'])
            self.assertFalse(receipt['semantic_verified'])
            self.assertEqual(receipt['completed_scenes'],12)
            with wave.open(io.BytesIO(z.read('narration-120s.wav')),'rb') as w:
                self.assertEqual(w.getnframes(),24000*120)
                self.assertEqual(w.getframerate(),24000)
                pcm=w.readframes(w.getnframes())
                for i in range(12):
                    off=(i*10*24000+12000)*2
                    self.assertEqual(pcm[off:off+len(self.wav)-44],self.wav[44:])
        portable=self.root/b.BUNDLE;raw=portable.read_bytes()
        self.assertEqual(raw[:8],b'MSTURBO1')
        size=int.from_bytes(raw[8:12],'little');meta=json.loads(raw[12:12+size])
        self.assertEqual(meta['model_id'],b.MODEL)
        self.assertEqual(meta['story_sha256'],b.STORY_SHA)
        self.assertEqual(len(meta['clips']),12)
        self.assertEqual(raw[12+size:],self.wav*12)
        portable.unlink()
        self.run_batch(through_scene=12)
        self.assertEqual(len(self.calls),12)
        self.assertEqual(p.read_bytes(),before)
        self.assertEqual(portable.read_bytes(),raw)

    def test_full_batch_cannot_bypass_audition(self):
        with self.assertRaisesRegex(PermissionError,'audition'):
            self.run_batch(through_scene=12)
        self.assertEqual(len(self.calls),0)
        self.run_batch(through_scene=1)
        with self.assertRaisesRegex(PermissionError,'audition'):
            self.run_batch(through_scene=12)
        self.assertEqual(len(self.calls),1)

    def test_approval_is_bound_to_first_audio_and_job_identity(self):
        self.run_batch(through_scene=1)
        with self.assertRaises(ValueError):
            b.approve_audition(self.root,'0'*64)
        approved=b.approve_audition(self.root,b.digest(self.wav))
        self.assertTrue(approved['audition_approved'])
        self.assertTrue(b.status(self.root)['audition_approved'])
        self.assertEqual(len(self.calls),1)
        # A valid but different WAV/hash must not inherit approval.
        import sqlite3
        changed=b.wav_bytes(bytes(bytearray(self.wav[44:])[2:])+b'\x00\x00')
        b.validate_wav(changed)
        with closing(sqlite3.connect(self.root/'state.sqlite3')) as c:
            with c: c.execute('UPDATE attempts SET wav=?,sha=? WHERE scene=1',(changed,b.digest(changed)))
        self.assertFalse(b.status(self.root)['audition_approved'])
        with self.assertRaisesRegex(PermissionError,'audition'):
            self.run_batch(through_scene=12)
        self.assertEqual(len(self.calls),1)

    def test_changed_voice_identity_cannot_inherit_audition(self):
        self.run_batch(through_scene=1)
        b.approve_audition(self.root,b.digest(self.wav))
        import sqlite3
        with closing(sqlite3.connect(self.root/'state.sqlite3')) as c:
            identity=json.loads(c.execute('SELECT identity FROM job WHERE id=1').fetchone()[0])
            identity[2]='B'*20
            with c: c.execute('UPDATE job SET identity=? WHERE id=1',(json.dumps(identity,separators=(',',':')),))
        self.assertFalse(b.status(self.root)['audition_approved'])
        with self.assertRaisesRegex(PermissionError,'audition'):
            self.run_batch(voice_id='B'*20,through_scene=12)
        self.assertEqual(len(self.calls),1)
        with self.assertRaisesRegex(ValueError,'Existing audition approval differs'):
            b.approve_audition(self.root,b.digest(self.wav))

    def test_approval_allows_resume_without_repeating_audition(self):
        self.run_batch(through_scene=1)
        b.approve_audition(self.root,b.digest(self.wav))
        r=self.run_batch(through_scene=12)
        self.assertEqual(r['completed_scenes'],12)
        self.assertEqual(len(self.calls),12)
        self.run_batch(through_scene=12)
        self.assertEqual(len(self.calls),12)

    def test_audition_export_no_new_provider_call(self):
        self.run_batch(through_scene=1)
        with self.assertRaises(ValueError):b.export_scene(self.root,2)
        p=b.export_scene(self.root,1)
        self.assertEqual(p.name,'scene-01.wav')
        self.assertEqual(p.read_bytes(),self.wav)
        self.assertEqual(b.export_scene(self.root,1),p)
        self.assertEqual(len(self.calls),1)
        p.write_bytes(b'keep')
        with self.assertRaises(ValueError):b.export_scene(self.root,1)
        self.assertEqual(p.read_bytes(),b'keep')

    def test_ambiguous_attempt_reserved_and_never_retried(self):
        async def lost(*args):
            self.calls.append(args)
            raise TimeoutError('raw provider error containing secret')
        with self.assertRaisesRegex(RuntimeError,'reserved') as e:
            self.run_batch(provider=lost)
        self.assertNotIn('secret',str(e.exception))
        with self.assertRaisesRegex(RuntimeError,'reconciliation'):
            self.run_batch()
        self.assertEqual(len(self.calls),1)
        self.assertFalse((self.root/'eleven_turbo_preview.zip').exists())
        self.assertEqual(b.status(self.root)['reserved_input_characters'],38)

    def test_changed_voice_or_budget_cannot_reuse_job(self):
        self.run_batch(through_scene=1)
        for opts in ({'voice_id':'B'*20},{'approved_chars':415}):
            with self.assertRaises(ValueError):self.run_batch(**opts)
        self.assertEqual(len(self.calls),1)

    def test_tampered_cached_audio_blocks_paid_requests(self):
        self.run_batch(through_scene=1)
        import sqlite3
        with closing(sqlite3.connect(self.root/'state.sqlite3')) as c:
            with c:
                c.execute("UPDATE attempts SET wav=? WHERE scene=1",(b'fake',))
        with self.assertRaisesRegex(ValueError,'integrity'):
            self.run_batch()
        self.assertEqual(len(self.calls),1)

    def test_invalid_mp3_and_oversize_rejected(self):
        for raw in (b'not mp3',b'',b'x'*(b.MAX_MP3+1)):
            with self.assertRaises(ValueError): b.normalize_mp3(raw)

    def test_too_long_audio_not_silently_trimmed(self):
        long=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
            'sine=frequency=440:duration=10','-c:a','libmp3lame','-f','mp3','pipe:1'],
            check=True,capture_output=True,timeout=15).stdout
        with self.assertRaisesRegex(ValueError,'duration'):b.normalize_mp3(long)

    def test_existing_symlink_job_rejected(self):
        target=Path(self.tmp.name)/'target';target.mkdir(mode=0o700)
        self.root.symlink_to(target,target_is_directory=True)
        with self.assertRaises(ValueError):self.run_batch()
        self.assertEqual(self.calls,[])

    def test_output_collision_is_preserved(self):
        self.run_batch(through_scene=1)
        p=self.root/'eleven_turbo_preview.zip';p.write_bytes(b'keep')
        with self.assertRaises(ValueError):self.run_batch()
        self.assertEqual(p.read_bytes(),b'keep')
        self.assertEqual(len(self.calls),1)


class WireTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_loopback_websocket_uses_one_voice_and_final_frame(self):
        from websockets.asyncio.server import serve
        from websockets.asyncio.client import connect
        observed=[]
        async def handler(ws):
            observed.append(ws.request.headers['xi-api-key'])
            observed.extend([json.loads(await ws.recv()) for _ in range(3)])
            await ws.send(json.dumps({'audio':base64.b64encode(b'ab').decode()}))
            await ws.send(json.dumps({'audio':base64.b64encode(b'cd').decode(),'is_final':True}))
        async with serve(handler,'127.0.0.1',0) as server:
            port=server.sockets[0].getsockname()[1]
            def connector(url,**kwargs):
                self.assertEqual(urlsplit(url).hostname,'api.elevenlabs.io')
                self.assertEqual(parse_qs(urlsplit(url).query),{'model_id':['eleven_v4_turbo'],'language_code':['mn'],'output_format':['mp3_44100_128']})
                return connect(f'ws://127.0.0.1:{port}',**kwargs)
            data=await b.request_audio(b.captions()[0],VOICE,KEY,connector=connector)
        self.assertEqual(data,b'abcd')
        self.assertEqual(observed,[KEY,{'voices':[VOICE]}, {'inputs':[{'text':b.captions()[0],'voice_id':VOICE}]},{'close_socket':True}])

    async def test_redirect_never_forwards_api_key(self):
        from websockets.asyncio.server import serve
        from websockets.http11 import Response
        from websockets.datastructures import Headers
        arrivals=[]
        async def destination(ws):
            arrivals.append(True)
        async def unused(ws):
            self.fail('Redirecting endpoint should not complete handshake')
        async with serve(destination,'127.0.0.1',0) as dest:
            port=dest.sockets[0].getsockname()[1]
            def redirect(conn, request):
                return Response(302,'Found',Headers([('Location',f'ws://127.0.0.1:{port}'),('Content-Length','0')]),b'')
            async with serve(unused,'127.0.0.1',0,process_request=redirect) as initial:
                initial_port=initial.sockets[0].getsockname()[1]
                with patch.object(b,'URL',f'ws://127.0.0.1:{initial_port}'):
                    with self.assertRaises(Exception) as exc:
                        await b.request_audio(b.captions()[0],VOICE,KEY)
                self.assertEqual(type(exc.exception).__name__,'InvalidStatus')
        self.assertEqual(arrivals,[])

    async def test_incomplete_or_error_or_bad_base64_rejected(self):
        for frames in ([{'audio':'YWJj'}],[{'error':'quota'}],[{'audio':'????','is_final':True}],[{'is_final':True}]):
            from websockets.asyncio.server import serve
            from websockets.asyncio.client import connect
            async def handler(ws):
                for _ in range(3):await ws.recv()
                for f in frames:await ws.send(json.dumps(f))
            async with serve(handler,'127.0.0.1',0) as server:
                port=server.sockets[0].getsockname()[1]
                def connector(url,**kwargs):return connect(f'ws://127.0.0.1:{port}',**kwargs)
                with self.assertRaises(Exception):await b.request_audio(b.captions()[0],VOICE,KEY,connector=connector)

if __name__=='__main__': unittest.main()
