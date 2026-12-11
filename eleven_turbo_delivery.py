"""Build the three private Naran preview products from a completed Turbo ledger.
No inference, provider authentication, payment, public delivery or commercial approval.
This deliberately accepts only the previously verified 120-second vector demo assets.
"""
import argparse
import base64
from contextlib import closing
import io
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import time
import zipfile

import eleven_turbo_batch as batch

VIDEO_SHA = '40e030d944db52296f1a384d923e4ba508e4d6ba2f7421e81f56964ac9ecae5a'
BOOK_SHA = 'd04216f9127a9717e8c7e07af787926852f28a4d9e5ae90ccf08280ec6db9849'
OUTPUT = 'naran_delivery_preview.zip'
DURATION = 120
FRAMES = 2880


def source_bytes(path, expected, limit):
    p = Path(path)
    if p.is_symlink() or not p.is_file() or not stat.S_ISREG(p.stat().st_mode):
        raise ValueError('Regular source file required')
    with p.open('rb') as f:
        data = f.read(limit + 1)
    if not data or len(data) > limit or batch.digest(data) != expected:
        raise ValueError('Source asset integrity mismatch')
    return data


def command(args, timeout=45):
    try:
        return subprocess.run(args, capture_output=True, check=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        raise ValueError('Media command failed') from None


def inspect(path):
    result = json.loads(command(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-show_entries', 'stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames,duration,channels,sample_rate',
        '-of', 'json', str(path)]))['streams']
    if len(result) != 2:
        raise ValueError('Exactly one video and one audio stream required')
    v, a = result
    if (v.get('codec_type'), v.get('codec_name'), v.get('width'), v.get('height'),
            v.get('avg_frame_rate'), v.get('nb_frames'), v.get('duration')) != (
            'video', 'h264', 1920, 1080, '24/1', str(FRAMES), '120.000000'):
        raise ValueError('Video must be 120 seconds, 2880 frames, 1080p H264')
    if (a.get('codec_type'), a.get('codec_name'), a.get('channels'), a.get('sample_rate')) != ('audio', 'aac', 1, '24000'):
        raise ValueError('24 kHz mono AAC required')
    if abs(float(a['duration']) - DURATION) > .001:
        raise ValueError('Audio duration mismatch')
    return {'duration_s': DURATION, 'frames': FRAMES, 'width': 1920, 'height': 1080,
            'fps': 24, 'audio_duration_s': float(a['duration'])}


def video_hash(path):
    return command(['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file,pipe',
                    '-i', str(path), '-map', '0:v:0', '-c', 'copy', '-f', 'hash',
                    '-hash', 'sha256', 'pipe:1']).decode('ascii').strip()


def mux(source, narration, output):
    inspect(source)
    before = video_hash(source)
    # The known input soundtrack is the original vector demo score only.
    # Preserve it, duck it during narration, and avoid video re-encoding.
    filters = ('[1:a]asplit=2[side][voice];'
               '[0:a]volume=0.60[music];'
               '[music][side]sidechaincompress=threshold=0.004:ratio=10:attack=20:release=250[ducked];'
               '[voice]volume=0.90[narrator];'
               '[ducked][narrator]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=0:latency=1,'
               'apad=whole_len=2880000,atrim=end_sample=2880000,asetpts=N/SR/TB[mix]')
    command(['ffmpeg','-nostdin','-v','error','-xerror','-n',
        '-protocol_whitelist','file,pipe','-i',str(source),
        '-protocol_whitelist','file,pipe','-i',str(narration),
        '-filter_complex',filters,'-map','0:v:0','-map','[mix]',
        '-c:v','copy','-c:a','aac','-b:a','96k','-ar','24000','-ac','1',
        '-t','120','-map_metadata','-1','-map_chapters','-1','-movflags','+faststart',str(output)])
    details = inspect(output)
    if video_hash(output) != before:
        raise ValueError('Video bitstream changed')
    return dict(details, video_bitstream_sha256=before.removeprefix('SHA256='))


def narrated_book(html, audio):
    # The input HTML is exact-hash pinned, not arbitrary uploaded HTML.
    s = html.decode('utf-8')
    for marker in ('</head>', '</main>', '</script></body></html>'):
        if s.count(marker) != 1:
            raise ValueError('Reader template mismatch')
    if 'Content-Security-Policy' in s or 'narrationAudio' in s or 'function go(' not in s:
        raise ValueError('Unexpected reader template')
    csp = ('<meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; '
           'img-src data:; media-src data:; script-src &apos;unsafe-inline&apos;; style-src &apos;unsafe-inline&apos;; '
           'base-uri &apos;none&apos;; form-action &apos;none&apos;">')
    controls = ('<section style="margin:1rem auto;max-width:650px;text-align:center">'
        '<p>OPERATOR PREVIEW - audio content and rights unverified. Not for sale.</p>'
        '<audio id="narrationAudio" controls preload="metadata" style="width:100%" src="data:audio/wav;base64,'
        + base64.b64encode(audio).decode('ascii') + '"></audio>'
        '<label><input type="checkbox" id="narrationFollow" checked> \u0425\u0443\u0443\u0434\u0441\u044b\u0433 \u0434\u0443\u0443 \u0434\u0430\u0433\u0430\u0436 \u0441\u043e\u043b\u0438\u0445</label>'
        '<p id="narrationStatus" aria-live="polite"></p></section>')
    sync = ("\nconst voiceAudio=$('narrationAudio');function voiceSync(){const t=voiceAudio.currentTime,"
            "p=t<.5?0:Math.min(12,Math.floor(t/10)+1);$('narrationStatus').textContent=(p+1)+' / 13';"
            "if($('narrationFollow').checked)go(p,false)}"
            "for(const e of ['timeupdate','seeked','ended'])voiceAudio.addEventListener(e,voiceSync);"
            "$('narrationFollow').addEventListener('change',voiceSync);\n")
    return s.replace('</head>',csp+'</head>').replace('</main>',controls+'</main>').replace('</script></body></html>',sync+'</script></body></html>').encode('utf-8')


def build(job, video, book):
    started = time.monotonic()
    root = batch.private_root(job)
    target = root / OUTPUT
    if target.exists() or target.is_symlink():
        raise FileExistsError('Existing delivery preserved')
    with closing(batch.open_db(root)) as conn:
        with batch.transaction(conn):
            report = batch.report(conn)
            if (report['model_id'] != batch.MODEL or report['story_sha256'] != batch.STORY_SHA
                    or report['completed_scenes'] != 12 or report['uncertain_scenes']
                    or report['reserved_input_characters'] != 414):
                raise ValueError('Complete bound Turbo ledger required')
            archive = batch.package_bytes(conn)
    video_raw = source_bytes(video, VIDEO_SHA, 100 * 1024 * 1024)
    book_raw = source_bytes(book, BOOK_SHA, 24 * 1024 * 1024)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        audio = z.read('narration-120s.wav')
    with tempfile.TemporaryDirectory(prefix='.delivery-', dir=root) as temp:
        work = Path(temp)
        (work/'source.mp4').write_bytes(video_raw)
        (work/'narration.wav').write_bytes(audio)
        (work/'reader.html').write_bytes(book_raw)
        (work/'narrated.html').write_bytes(narrated_book(book_raw,audio))
        details = mux(work/'source.mp4',work/'narration.wav',work/'movie.mp4')
        names = ['reader.html','narrated.html','narration.wav','movie.mp4']
        receipt = dict(details, mode='PRIVATE_VECTOR_OPERATOR_PREVIEW',
            provider_model_requested=batch.MODEL, provider_verified=False,
            semantic_verified=False, commercial_rights_verified=False, release_allowed=False,
            source_video_sha256=VIDEO_SHA, source_book_sha256=BOOK_SHA, story_sha256=batch.STORY_SHA,
            scene_count=12, pages=13, generation_calls=0,
            artifacts={name:batch.digest((work/name).read_bytes()) for name in names},
            assembly_seconds=round(time.monotonic()-started,3))
        out = work/OUTPUT
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
            for name in names: z.write(work/name,name)
            z.writestr('receipt.json',json.dumps(receipt,indent=2)+'\n')
        batch.publish_bytes(root, OUTPUT, out.read_bytes())
    return receipt


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--job-dir',type=Path,required=True)
    p.add_argument('--video',type=Path,required=True)
    p.add_argument('--book',type=Path,required=True)
    a=p.parse_args()
    try: print(json.dumps(build(a.job_dir,a.video,a.book),indent=2))
    except (ValueError,OSError) as e: raise SystemExit(str(e)) from None
