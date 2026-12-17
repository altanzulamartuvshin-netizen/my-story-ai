import io
import json
from email.message import Message
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlsplit, parse_qs
import unittest
from unittest.mock import Mock

from cloud.build_preview import build
import eleven_v4_book as v4
from studio_media import assemble, validate_inputs

VOICE = 'A'*20
KEY = 'synthetic-test-key'


class V4Book(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.fixture_dir.cleanup)
        folder = Path(cls.fixture_dir.name)/'build'
        build(folder, order_sandbox=True)
        cls.book = folder/'example.epub'
        cls.mp3 = subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
            'sine=frequency=440:sample_rate=24000:duration=1.25','-c:a','libmp3lame','-f','mp3','pipe:1'],
            check=True,capture_output=True,timeout=15).stdout

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.job = Path(self.tmp.name)/'job'
        self.calls = []

    def provider(self,text,voice,key):
        self.calls.append((text,voice,key))
        return self.mp3

    def run_job(self, **kw):
        args = dict(voice=VOICE, approved_chars=467, key=KEY, confirm_existing_credits=True,
                    through_page=0, provider=self.provider)
        args.update(kw)
        return v4.execute(self.book,self.job,**args)

    def test_plan_pins_book_model_and_no_spend(self):
        p=v4.plan(self.book)
        self.assertEqual((p['model_id'],p['language_code'],p['pages'],p['input_characters']),
                         ('eleven_v4','mn',13,467))
        self.assertFalse(p['generation_allowed'])
        self.assertFalse(self.job.exists())
        bad=Path(self.tmp.name)/'other.epub'
        bad.write_bytes(self.book.read_bytes()+b'x')
        with self.assertRaises(PermissionError):v4.plan(bad)

    def test_guards_before_network_and_audition(self):
        for kw in ({'key':''},{'confirm_existing_credits':False},{'approved_chars':466},{'voice':'invalid'}):
            with self.assertRaises((PermissionError,ValueError)):self.run_job(**kw)
        self.assertFalse(self.job.exists())
        with self.assertRaises(PermissionError):self.run_job(through_page=12)
        self.assertEqual(self.calls,[])
        r=self.run_job()
        self.assertEqual(r['completed_pages'],1)
        self.assertFalse(r['audition_approved'])
        with self.assertRaises(PermissionError):self.run_job(through_page=12)
        with self.assertRaises(ValueError):v4.approve(self.book,self.job,'0'*64)
        with self.assertRaises(ValueError):self.run_job(voice='B'*20)
        self.assertEqual(len(self.calls),1)

    def test_all_13_pages_assemble_and_replay(self):
        r=self.run_job()
        v4.approve(self.book,self.job,r['audition_sha256'])
        r=self.run_job(through_page=12)
        self.assertEqual(r['completed_pages'],13)
        self.assertEqual(r['reserved_characters'],467)
        self.assertFalse(r['commercial_rights_verified'])
        self.assertFalse(r['release_allowed'])
        self.assertEqual([x[0] for x in self.calls],v4.lines_for(self.book))
        manifest=json.loads((self.job/'audio_manifest.json').read_text())
        _,timeline,*_=validate_inputs(self.book,self.job,manifest)
        self.assertEqual(len(timeline),13)
        result=assemble(self.book,self.job,manifest,Path(self.tmp.name)/'delivery')
        self.assertEqual(result['pages'],13)
        self.assertFalse(result['release_allowed'])
        self.run_job(through_page=12)
        self.assertEqual(len(self.calls),13)

    def test_uncertain_request_is_never_retried(self):
        def fail(*args):
            self.calls.append(args)
            raise OSError('provider failed')
        with self.assertRaises(RuntimeError):self.run_job(provider=fail)
        self.assertEqual(v4.status(self.book,self.job)['uncertain_pages'],[0])
        with self.assertRaises(RuntimeError):self.run_job()
        self.assertEqual(len(self.calls),1)

    def test_http_contract_and_response_validation(self):
        text=v4.lines_for(self.book)[0]
        response=io.BytesIO(self.mp3)
        response.status=200
        response.headers=Message()
        response.headers['Content-Type']='audio/mpeg'
        opener=Mock()
        opener.open.return_value=response
        self.assertEqual(v4.request_audio(text,VOICE,KEY,opener=opener),self.mp3)
        req=opener.open.call_args.args[0]
        self.assertEqual(req.method,'POST')
        self.assertEqual(urlsplit(req.full_url).hostname,'api.elevenlabs.io')
        self.assertEqual(urlsplit(req.full_url).path,'/v1/text-to-speech/'+VOICE)
        self.assertEqual(parse_qs(urlsplit(req.full_url).query),{'output_format':['mp3_44100_128']})
        self.assertEqual(json.loads(req.data),{'model_id':'eleven_v4','language_code':'mn','text':text})
        self.assertEqual(req.get_header('Xi-api-key'),KEY)
        with self.assertRaises(ValueError):v4.NoRedirect().redirect_request(req,None,302,'',{},'https://example.com')
        with self.assertRaises(PermissionError):v4.request_audio('Other customer text',VOICE,KEY,opener=opener)
        self.assertEqual(opener.open.call_count,1)

if __name__=='__main__':
    unittest.main()
