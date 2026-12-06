import json
import struct
import tempfile
import unittest
from pathlib import Path
from puzzle3d import read_glb, sha, vector, render
from unittest.mock import patch


class PuzzleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / 'model.glb'
        self.write({'asset': {'version': '2.0'}})

    def write(self, doc):
        raw = json.dumps(doc).encode()
        raw += b' ' * (-len(raw) % 4)
        self.path.write_bytes(struct.pack('<4sII I4s', b'glTF', 2, len(raw)+20, len(raw), b'JSON') + raw)
        self.entry = {'file': self.path.name, 'sha256': sha(self.path), 'license': 'CC0-1.0', 'source': 'fixture', 'reviewed': True}

    def test_asset(self):
        self.assertEqual(read_glb(self.root, self.entry), self.path)

    def test_bad_hash(self):
        self.entry['sha256'] = '0' * 64
        with self.assertRaises(ValueError): read_glb(self.root, self.entry)

    def test_license_pending(self):
        self.entry['reviewed'] = False
        with self.assertRaises(ValueError): read_glb(self.root, self.entry)

    def test_escape(self):
        self.entry['file'] = '../model.glb'
        with self.assertRaises(ValueError): read_glb(self.root, self.entry)

    def test_external(self):
        self.write({'buffers': [{'uri': 'https://invalid.example/a'}]})
        with self.assertRaises(ValueError): read_glb(self.root, self.entry)

    def test_transform(self):
        self.assertEqual(vector([0, 1, 2]), [0, 1, 2])
        for bad in ([0, 1], [True, 0, 1], [float('nan'), 0, 1], [101, 0, 1]):
            with self.assertRaises(ValueError): vector(bad)

    @patch('puzzle3d.compile_jobs', return_value=[])
    @patch('puzzle3d.shutil.which', return_value=None)
    def test_no_blender(self, *mocks):
        out = self.root / 'out'
        with self.assertRaisesRegex(RuntimeError, 'BLOCKED'): render({}, self.root, out)
        self.assertFalse(out.exists())


if __name__ == '__main__': unittest.main()
