"""Offline, operator-only synthetic speech/animation benchmark for My Story AI Studio."""
import argparse
import bisect
import hashlib
import json
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageDraw

LINE = 'Би тоглож болох уу? Баярлалаа.'
FPS, WIDTH, HEIGHT = 24, 480, 320
MAX_VIDEO = 8 * 1024 * 1024
METHODS = {'phonetic', 'manual', 'qa_fixture'}
SHAPES = frozenset('ABCDEFGHX')
MARKER = 'SYNTHETIC_REVIEW_ONLY'


def _bytes(path, limit):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError('Missing or invalid pilot file')
    with path.open('rb') as stream:
        result = stream.read(limit + 1)
    if not 0 < len(result) <= limit:
        raise ValueError('Invalid pilot file length')
    return result


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read_audio(path):
    payload = _bytes(path, 2_500_000)
    import io
    try:
        with wave.open(io.BytesIO(payload)) as recording:
            rate, frames = recording.getframerate(), recording.getnframes()
            width, channels = recording.getsampwidth(), recording.getnchannels()
            if not (8000 <= rate <= 48000 and channels in (1, 2) and width == 2
                    and rate <= frames <= rate * 10):
                raise ValueError('Use a 1–10 second, 16-bit PCM WAV')
            samples = recording.readframes(frames)
            if len(samples) != frames * channels * width or not any(samples):
                raise ValueError('Audio is truncated or silent')
    except (wave.Error, EOFError) as exc:
        raise ValueError('Use a valid PCM WAV') from exc
    return payload, frames / rate


def read_cues(payload, duration):
    try:
        spec = json.loads(payload)
    except (ValueError, UnicodeError) as exc:
        raise ValueError('Invalid mouth-cue JSON') from exc
    if not isinstance(spec, dict) or set(spec) - {'metadata', 'mouthCues'}:
        raise ValueError('Expected Rhubarb mouthCues')
    cues = spec.get('mouthCues')
    if not isinstance(cues, list) or not 1 <= len(cues) <= 250:
        raise ValueError('Invalid number of cues')
    cleaned = []
    last = 0.0
    for cue in cues:
        if not isinstance(cue, dict) or set(cue) != {'start', 'end', 'value'}:
            raise ValueError('Invalid mouth cue')
        a, b, s = [cue[key] for key in ('start', 'end', 'value')]
        if (type(a) not in (int, float) or type(b) not in (int, float)
                or not 0 <= last <= a < b <= duration + .015
                or not isinstance(s, str) or s not in SHAPES):
            raise ValueError('Overlapping, out-of-range or unrecognized mouth cue')
        if a < duration:
            b = min(b, duration)
            cleaned.append((a, b, s))
        last = b
    if not any(shape != 'X' and end - start >= 1 / FPS for start, end, shape in cleaned):
        raise ValueError('No visible speech cue')
    return cleaned


def shape_at(cues, starts, t):
    index = bisect.bisect_right(starts, t) - 1
    return cues[index][2] if index >= 0 and t < cues[index][1] else 'X'


def _frame(shape, number):
    im = Image.new('RGB', (WIDTH, HEIGHT), '#f8eedb')
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 12, 467, 307), 22, fill='#e5efe6')
    d.ellipse((309, 28, 422, 140), fill='#fff2ba')
    d.ellipse((38, 208, 441, 356), fill='#b9d5b6')
    d.ellipse((143, 262, 347, 290), fill='#95b598')
    dy = round(2 * math.sin(number / 9))
    def ellipse(box, color):
        a, b, c, e = box
        d.ellipse((a, b + dy, c, e + dy), fill=color)
    # Flat vector mascot drawn in code. No faces, source photos or model inference.
    for x in (163, 253):
        ellipse((x, 27, x + 64, 159), '#956a54')
        ellipse((x + 13, 42, x + 51, 142), '#f5b8a7')
    ellipse((155, 190, 325, 279), '#956a54')
    ellipse((118, 92, 362, 239), '#ac7b61')
    for x in (172, 277):
        ellipse((x, 146, x + 30, 176), '#fff9eb')
        ellipse((x + 8, 154, x + 23, 172), '#263537')
    ellipse((228, 173, 252, 185), '#703d3d')
    ellipse((152, 184, 198, 207), '#e9a18d')
    ellipse((282, 184, 328, 207), '#e9a18d')
    d.rounded_rectangle((187, 235 + dy, 293, 251 + dy), 7, fill='#dda82d')
    d.polygon([(252, 242 + dy), (278, 243 + dy), (306, 276 + dy), (278, 283 + dy)], fill='#dda82d')
    w, h = {'A': (19, 3), 'B': (16, 8), 'C': (25, 10), 'D': (24, 18),
            'E': (14, 15), 'F': (10, 12), 'G': (22, 7), 'H': (20, 14), 'X': (13, 3)}[shape]
    ellipse((240 - w, 202 - h, 240 + w, 202 + h), '#422a2f')
    if shape in 'CDEH':
        ellipse((233, 202 + h // 3, 247, 202 + h - 2), '#f17e7d')
    elif shape in 'BG':
        d.rectangle((228, 200 + dy, 252, 202 + dy), fill='#fff8e7')
    return im.tobytes()


def render(root, audio, cue_file, method, *, ffmpeg='ffmpeg', ffprobe='ffprobe'):
    if method not in METHODS or root.exists() or root.is_symlink():
        raise ValueError('Choose a new local pilot directory and a known cue method')
    pcm, duration = _read_audio(audio)
    cues = read_cues(_bytes(cue_file, 65_536), duration)
    nframes = math.ceil(duration * FPS)
    starts = [cue[0] for cue in cues]
    poses = [shape_at(cues, starts, (i + .5) / FPS) for i in range(nframes)]
    if len(set(poses) - {'X'}) < 2:
        raise ValueError('Video must demonstrate at least two speech poses')
    root.parent.mkdir(parents=True, exist_ok=True)
    if root.parent.is_symlink():
        raise ValueError('Invalid pilot storage')
    with tempfile.TemporaryDirectory(prefix='.story-lip-', dir=root.parent) as td:
        tmp = Path(td)
        wav, raw, video = (tmp / name for name in ('input.wav', 'frames.rgb', 'motion.mp4'))
        wav.write_bytes(pcm)
        with raw.open('wb') as stream:
            for number, pose in enumerate(poses):
                stream.write(_frame(pose, number))
        subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-y', '-f', 'rawvideo',
                        '-pixel_format', 'rgb24', '-video_size', f'{WIDTH}x{HEIGHT}', '-framerate', str(FPS),
                        '-i', str(raw), '-i', str(wav), '-map', '0:v:0', '-map', '1:a:0',
                        '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p', '-preset', 'fast',
                        '-c:a', 'aac', '-movflags', '+faststart', str(video)],
                       check=True, capture_output=True, timeout=90)
        probe = json.loads(subprocess.check_output([ffprobe, '-v', 'error', '-show_entries',
                           'stream=codec_name,codec_type,width,height,nb_frames,duration', '-of', 'json', str(video)],
                           timeout=15))
        streams = probe.get('streams', [])
        v, a = sorted(streams, key=lambda s: s.get('codec_type', ''), reverse=True) if len(streams) == 2 else ({}, {})
        if (v.get('codec_name') != 'h264' or a.get('codec_name') != 'aac'
                or (v.get('width'), v.get('height')) != (WIDTH, HEIGHT)
                or int(v.get('nb_frames', 0)) != nframes
                or abs(float(a.get('duration', -1)) - duration) > .08
                or abs(float(v.get('duration', -1)) - duration) > .08):
            raise ValueError('Encoded streams or timing did not match the source')
        result = _bytes(video, MAX_VIDEO)
        normalized = json.dumps({'mouthCues': [dict(start=x, end=y, value=z) for x, y, z in cues]},
                                separators=(',', ':')).encode()
        report = dict(schema=1, mode=MARKER, method=method, line=LINE, fps=FPS, frames=nframes,
                      duration_s=round(duration, 6), audio_sha256=_sha(pcm), cues_sha256=_sha(normalized),
                      video_sha256=_sha(result), video_bytes=len(result), review='NOT_REVIEWED',
                      production_ready=False, real_person_used=False)
        receipt = json.dumps(report, ensure_ascii=False, sort_keys=True).encode()
        # Create the final directory exclusively; an interrupted receipt is never served.
        root.mkdir(exist_ok=False, mode=0o700)
        (root / 'motion.mp4').write_bytes(result)
        (root / 'mouth-cues.json').write_bytes(normalized)
        (root / 'receipt.json').write_bytes(receipt)
        return report


def preview(root):
    if root.is_symlink() or root.parent.is_symlink():
        raise ValueError('Invalid pilot directory')
    report = json.loads(_bytes(root / 'receipt.json', 4096))
    fields = {'schema', 'mode', 'method', 'line', 'fps', 'frames', 'duration_s', 'audio_sha256',
              'cues_sha256', 'video_sha256', 'video_bytes', 'review', 'production_ready', 'real_person_used'}
    if (not isinstance(report, dict) or set(report) != fields
            or report.get('schema') != 1 or report.get('mode') != MARKER
            or not isinstance(report.get('method'), str) or report['method'] not in METHODS
            or report.get('line') != LINE
            or report.get('review') != 'NOT_REVIEWED' or report.get('production_ready') is not False
            or report.get('real_person_used') is not False):
        raise ValueError('Invalid pilot receipt')
    video = _bytes(root / 'motion.mp4', MAX_VIDEO)
    cues = _bytes(root / 'mouth-cues.json', 65_536)
    if len(video) != report.get('video_bytes') or _sha(video) != report.get('video_sha256') or _sha(cues) != report.get('cues_sha256'):
        raise ValueError('Pilot bytes no longer match the receipt')
    return report, video


def comparison_html(report, endpoint):
    descriptor = {'phonetic': 'Авианд тааруулсан', 'manual': 'Гар аргаар тааруулсан',
                  'qa_fixture': 'Механик тест: хүний хэл яриа биш'}[report['method']]
    return ('<!doctype html><html lang="mn"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>My Story AI · Ярианы туршилт</title><link rel="stylesheet" href="/studio.css"><main class="colab-pilot-preview">'
            '<h1>Зохиомол туулайн ярианы туршилт</h1>'
            f'<p>{LINE}</p><p>{descriptor}. Монгол дуудлага, амны хөдөлгөөнийг хүн хараахан үнэлээгүй. '
            'Энэ нь 2D туршилт бөгөөд бэлэн кино биш.</p>'
            f'<video controls playsinline preload="metadata" width="480" src="{endpoint}/motion.mp4"></video>'
            f'<p><a href="{endpoint}/receipt.json">Туршилтын тайлан</a></p></main></html>').encode()


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('root', type=Path)
    args.add_argument('wav', type=Path)
    args.add_argument('cues', type=Path)
    args.add_argument('--method', required=True, choices=sorted(METHODS))
    args.add_argument('--fictional-only', required=True, action='store_true',
                      help='Confirm this is a short synthetic test with no real-person data')
    a = args.parse_args()
    print(json.dumps(render(a.root, a.wav, a.cues, a.method), ensure_ascii=False))
