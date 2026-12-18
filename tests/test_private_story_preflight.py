"""No remote providers, credentials or real model calls in preflight QA."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import private_story_preflight as preflight


class PreflightTest(unittest.TestCase):
    def test_no_nvidia_tool(self):
        with patch.object(preflight.shutil, 'which', return_value=None):
            self.assertEqual(preflight.gpu_info(), [])

    def test_reports_separate_devices_not_summed(self):
        rows = 'Tesla T4, 15360, 14220\nTesla T4, 15360, 14000\n'
        with patch.object(preflight.shutil, 'which', return_value='nvidia-smi'), \
             patch.object(preflight.subprocess, 'run', return_value=SimpleNamespace(stdout=rows)):
            gpu = preflight.gpu_info()
        self.assertEqual(len(gpu), 2)
        self.assertTrue(all(g['total_mib'] < 23000 for g in gpu))

    def test_no_hardware_does_not_claim_ai_or_release(self):
        with patch.object(preflight, 'gpu_info', return_value=[]), \
             patch.object(preflight, '_module', return_value=False), \
             patch.dict(preflight.os.environ, {'ELEVENLABS_API_KEY': 'test-secret-not-to-print',
                                             'STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED': '0',
                                             'STORY_PRIVATE_WAN_OFFLINE_CONFIRMED': '0'}):
            result = preflight.report()
        self.assertIn('WAN_720P_NOMINAL_24GB_GPU_NOT_DETECTED', result['blockers'])
        self.assertFalse(result['ready_for_operator_smoke_test'])
        self.assertFalse(result['actual_inference_tested'])
        self.assertFalse(result['customer_photo_processed'])
        self.assertFalse(result['release_allowed'])
        self.assertEqual(result['provider_requests_sent'], 0)
        self.assertNotIn('test-secret-not-to-print', json.dumps(result))
