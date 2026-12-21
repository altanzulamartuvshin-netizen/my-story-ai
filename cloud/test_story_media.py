from pathlib import Path
import json
import subprocess
import tempfile
import unittest
from story_media import captions, assemble


class TestAssembly(unittest.TestCase):
    def test_mux(self):
        book = json.loads(Path(__file__).with_name("fixtures").joinpath("munkhnaran_12_pages.mock.json").read_text())["book"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            with self.assertRaises(ValueError):
                captions(book, [(1, 0)]*12, path)
            srt, vtt = captions(book, [(i/3, (i+1)/3) for i in range(12)], path)
            self.assertIn("Мөнхнаран", srt.read_text())
            self.assertEqual(vtt.read_text().count("-->"), 12)
            for src, name in [("color=size=320x180", "video.mp4"), ("sine", "voice.mp3")]:
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, "-t", "4", name], cwd=d, check=True)
            info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", assemble(path)]))
            self.assertEqual([s["codec_type"] for s in info["streams"]], ["video", "audio", "subtitle"])
            self.assertEqual(info["streams"][1]["sample_rate"], "48000")


if __name__ == "__main__":
    unittest.main()
