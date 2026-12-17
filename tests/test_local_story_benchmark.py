import json
import unittest
from unittest.mock import Mock, patch

import knowledge
from puzzle_library import benchmark_story_text as bench
from puzzle_library import local_studio_runtime as rt


class LocalBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.raw = {'ideas': [knowledge.plan('БААТАР', 3, 'RECON-HELP', i, interior_pages=12)|{'summary': f'Өөр адал явдал {i}'} for i in range(3)]}
        for i, idea in enumerate(self.raw['ideas']):
            for page in idea['pages']: page['props'] = [('colored pencils','watering can','toy blocks')[i]]
        self.digest = 'a'*64

    def test_no_request_without_confirmation_or_digest_match(self):
        with patch.object(bench, 'check_text', return_value='b'*64) as tags, patch.object(rt, 'ollama_chat') as chat:
            with self.assertRaises(rt.LocalBlocked): bench.benchmark('qwen3:4b',self.digest)
            tags.assert_not_called()
            with self.assertRaises(rt.LocalBlocked): bench.benchmark('qwen3:4b',self.digest,confirm=True)
            chat.assert_not_called()

    def test_local_response_receipt_never_approves_or_logs_text(self):
        with patch.object(bench,'check_text',return_value=self.digest), patch.object(rt,'ollama_chat',return_value=self.raw) as chat:
            report=bench.benchmark('qwen3:4b',self.digest,confirm=True)
        self.assertEqual(report['structure_pass'],1)
        self.assertFalse(report['production_approved'])
        self.assertEqual(chat.call_count,1)
        self.assertNotIn('БААТАР',json.dumps(report,ensure_ascii=False))
        self.assertEqual(chat.call_args.kwargs['model'],'qwen3:4b')

    def test_explicit_review_output_contains_only_validated_fictional_drafts(self):
        review=[]
        with patch.object(bench,'check_text',return_value=self.digest), patch.object(rt,'ollama_chat',return_value=self.raw):
            result=bench.benchmark('qwen3:4b',self.digest,confirm=True,review_sink=review.append)
        self.assertEqual(len(review),1)
        self.assertEqual(review[0]['scope'],'SYNTHETIC_REVIEW_ONLY')
        self.assertEqual(review[0]['request_sha256'],result['rows'][0]['request_sha256'])

    def test_stop_on_unknown_outcome_and_digest_change(self):
        for digests in [[self.digest], [self.digest,'b'*64]]:
            with patch.object(bench,'check_text',side_effect=digests), patch.object(rt,'ollama_chat',side_effect=rt.LocalBlocked() if len(digests)==1 else None,return_value=self.raw) as chat:
                report=bench.benchmark('qwen3:4b',self.digest,2,confirm=True)
            self.assertEqual(report['attempted'],1)
            self.assertEqual(report['rows'][0]['status'],'STOPPED_OR_UNKNOWN')
            self.assertEqual(chat.call_count,1)

    def test_ollama_contract(self):
        response={'model':'local-test:3b','done':True,'done_reason':'stop','message':{'role':'assistant','content':'{}'}}
        with patch.object(rt,'request',return_value=Mock(json=lambda:response)) as req:
            self.assertEqual(rt.ollama_chat([],{},model='local-test:3b'),{})
            self.assertFalse(req.call_args.kwargs['json']['stream'])
            self.assertEqual(req.call_args.args[2:4],(rt.OLLAMA,'/api/chat'))
        for change in [{'done_reason':'length'}, {'model':'other'}, {'message':{'role':'assistant','content':'{}','tool_calls':[{}]}}]:
            with patch.object(rt,'request',return_value=Mock(json=lambda:response|change)):
                with self.assertRaises(rt.LocalBlocked): rt.ollama_chat([],{},model='local-test:3b')
