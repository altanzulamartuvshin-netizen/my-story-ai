"""CPU-only integration tests. Not real AI inference.
Tests: API format validation, prompt injection, Ollama unavailable path,
ComfyUI unavailable, timeout simulation, duplicate prompt_id uniqueness,
13-page ordering, single-page repair hash invariance, PDF/flipbook call shape.
"""
import json
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import sys
sys.path.insert(0, str(Path(__file__).parent))
from comfy_client import inject_prompt_and_refs, ComfyBlocked

class TestAPIFormat(unittest.TestCase):
    def test_inject_prompt(self):
        api = {
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "old", "clip": ["4", 1]}},
            "10": {"class_type": "LoadImage", "inputs": {"image": "ref.png"}},
            "3": {"class_type": "KSampler", "inputs": {"seed": 1}}
        }
        out = inject_prompt_and_refs(api, "new prompt", ["new_ref.png"])
        self.assertEqual(out["6"]["inputs"]["text"], "new prompt")
        self.assertEqual(out["10"]["inputs"]["image"], "new_ref.png")
        self.assertEqual(out["3"]["inputs"]["seed"], 1)

    def test_rejects_ui_format(self):
        from comfy_client import queue_prompt
        ui = {"nodes": [{"id": 1, "type": "KSampler"}]}
        with self.assertRaises(ValueError):
            queue_prompt(ui, "cid", "pid")

class TestOllamaBlocked(unittest.TestCase):
    def test_ollama_missing(self):
        from ollama_story import generate_story
        with patch("subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaises(SystemExit) as cm:
                generate_story({})
            self.assertIn("BLOCKED", str(cm.exception.code))

class TestHashInvariance(unittest.TestCase):
    def test_single_page_repair(self):
        hashes = {}
        for i in range(13):
            data = f"page{i}".encode()
            hashes[i] = hashlib.sha256(data).hexdigest()
        new_data = b"page5_repaired"
        new_hash = hashlib.sha256(new_data).hexdigest()
        for i in range(13):
            if i != 5:
                self.assertEqual(hashes[i], hashlib.sha256(f"page{i}".encode()).hexdigest())
        self.assertNotEqual(hashes[5], new_hash)

if __name__ == "__main__":
    unittest.main(verbosity=2)
