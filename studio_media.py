"""Local preview assembler for the audio and animation packages, never a provider or release gate.
Inputs are operator-supplied rendered media bound to an existing 13-page EPUB.
No network, payment changes, voice generation, or identity/rights approval is performed.
"""
import argparse
import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import time
import wave
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

RATE, FPS, PAGES = 24000, 24, 13
SAMPLES_PER_FRAME = RATE // FPS
MAX_AUDIO = RATE * 2 * 120 + 4096
MAX_CLIP = 128 * 1024 * 1024
MAX_BOOK = 64 * 1024 * 1024
NS = '{http://www.idpf.org/2007/opf}'


def sha256(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def local_file(path, limit):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError('Missing, linked or oversized local asset')
    return path


def command(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=120).stdout


def ffmpeg(*args):
    return command(['ffmpeg', '-nostdin', '-v', 'error', '-n', '-filter_threads', '1', *map(str,args)])


def probe(path, count=False):
    return json.loads(command(['ffprobe','-v','error','-protocol_whitelist','file,pipe',
        *(['-count_frames'] if count else []), '-show_entries',
        'stream=codec_name,codec_type,width,height,avg_frame_rate,nb_read_frames,duration:format=duration',
        '-of','json',str(path)]))


def stream(info, kind):
    selected = [s for s in info['streams'] if s['codec_type'] == kind]
    if len(selected) != 1:
        raise ValueError('Expected exactly one '+kind+' stream')
    return selected[0]


def validate_inputs(book, source, manifest):
    """Read and verify the existing media contract before claiming or assembling work."""
    book, source = Path(book), Path(source)
    if source.is_symlink() or not source.is_dir(): raise ValueError('Local source directory required')
    if not isinstance(manifest, dict) or set(manifest) != {'schema','mode','package_id','book_sha256','pages'} or manifest['schema'] != 1 or manifest['mode'] not in ('SYNTHETIC_TEST','OPERATOR_PREVIEW_ONLY'):
        raise ValueError('Preview manifest required')
    package = manifest['package_id']
    if package not in ('audio','animation'): raise ValueError('Unsupported media package')
    animation = package == 'animation'
    book_hash = sha256(local_file(book, MAX_BOOK))
    if book_hash != manifest['book_sha256']: raise ValueError('Book hash mismatch')
    with zipfile.ZipFile(book) as z:
        if z.getinfo('mimetype').file_size != 20 or z.read('mimetype') != b'application/epub+zip' or z.getinfo('EPUB/package.opf').file_size > 1_000_000:
            raise ValueError('Invalid book')
        spine = ET.fromstring(z.read('EPUB/package.opf')).find(NS+'spine')
        if spine is None or len(spine.findall(NS+'itemref')) != PAGES: raise ValueError('13-page book required')
    pages = manifest['pages']
    if not isinstance(pages,list) or len(pages)!=PAGES: raise ValueError('13 ordered media pages required')
    timeline=[]; chunks=[]; clips=[]; samples=frames=0
    for i, p in enumerate(pages):
        expected={'page','audio_sha256'} | ({'video_sha256'} if animation else set())
        if not isinstance(p,dict) or set(p)!=expected or type(p['page']) is not int or p['page']!=i: raise ValueError('Invalid page order or schema')
        stem=f'page-{i:02}'
        raw=local_file(source/(stem+'.wav'), MAX_AUDIO).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=p['audio_sha256']: raise ValueError('Narration hash mismatch')
        with wave.open(io.BytesIO(raw),'rb') as w:
            n=w.getnframes()
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,RATE,'NONE') or not RATE//4<=n<=RATE*120:
                raise ValueError('Expected 24 kHz mono signed 16-bit PCM WAV, 0.25-120 seconds')
            pcm=w.readframes(n)
            if len(pcm)!=2*n: raise ValueError('Truncated narration')
        end_sample=samples+n; end_frame=(end_sample+SAMPLES_PER_FRAME-1)//SAMPLES_PER_FRAME
        timeline.append({'page':i,'start_sample':samples,'end_sample':end_sample,'start_frame':frames,'end_frame':end_frame})
        samples,frames=end_sample,end_frame;chunks.append(pcm)
        if animation:
            clip=local_file(source/(stem+'.mp4'), MAX_CLIP)
            if sha256(clip)!=p['video_sha256']: raise ValueError('Clip hash mismatch')
            clips.append(clip)
    if samples>RATE*900: raise ValueError('Total duration limit')
    return book_hash, timeline, chunks, clips, samples, frames


def assemble(book, source, manifest, output):
    """Build MP3 and optional MP4 preview; publish only after successful verification."""
    start = time.monotonic()
    book, source, output = Path(book), Path(source), Path(output)
    if output.exists() or output.is_symlink(): raise FileExistsError(output)
    book_hash, timeline, chunks, clips, samples, frames = validate_inputs(book, source, manifest)
    package = manifest['package_id']
    animation = package == 'animation'
    pages = manifest['pages']
    validation_ms=round((time.monotonic()-start)*1000,2)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='story-media-',dir=output.parent) as d:
        work=Path(d); wav=work/'narration.wav'; mp3=work/'narration.mp3'
        with wave.open(str(wav),'wb') as w:
            w.setparams((1,2,RATE,0,'NONE','not compressed'));w.writeframes(b''.join(chunks))
        t=time.monotonic()
        ffmpeg('-protocol_whitelist','file,pipe','-i',wav,'-map_metadata','-1','-c:a','libmp3lame','-b:a','96k',mp3)
        decoded=command(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',str(mp3),'-f','s16le','-ac','1','-ar',str(RATE),'pipe:1'])
        if len(decoded)!=samples*2: raise ValueError('MP3 decoded duration mismatch')
        audio_ms=round((time.monotonic()-t)*1000,2)
        result={'schema':1,'mode':manifest['mode'],'package_id':package,'book_sha256':book_hash,
                'release_allowed':False,'pages':PAGES,'audio_samples':samples,'sample_rate':RATE,
                'timeline':timeline,'audio_duration_s':samples/RATE,'validation_ms':validation_ms,'audio_ms':audio_ms}
        names=['narration.mp3']
        if animation:
            t=time.monotonic();segments=[]
            for i,(clip,row) in enumerate(zip(clips,timeline)):
                src=work/f'input-{i:02}.mp4';shutil.copyfile(clip,src)
                if sha256(src)!=pages[i]['video_sha256']: raise ValueError('Clip changed after validation')
                n=row['end_frame']-row['start_frame']; seg=work/f'segment-{i:02}.mp4'
                v=stream(probe(src),'video')
                if not (1<=int(v['width'])<=4096 and 1<=int(v['height'])<=4096): raise ValueError('Clip dimensions out of range')
                ffmpeg('-protocol_whitelist','file,pipe','-f','mov','-i',src,'-map','0:v:0','-an','-sn','-dn','-vf',
                    'fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1',
                    '-frames:v',n,'-map_metadata','-1','-map_chapters','-1','-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-pix_fmt','yuv420p',seg)
                if int(stream(probe(seg,True),'video')['nb_read_frames'])!=n: raise ValueError('Clip shorter than scheduled narration')
                segments.append(seg.name)
            playlist=work/'segments.txt';playlist.write_text(''.join(f"file '{name}'\n" for name in segments),encoding='ascii')
            mp4=work/'animation.mp4'
            ffmpeg('-protocol_whitelist','file,pipe','-f','concat','-safe','1','-i',playlist,'-protocol_whitelist','file,pipe','-i',wav,
                '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','96k','-map_metadata','-1','-map_chapters','-1','-movflags','+faststart',mp4)
            info=probe(mp4,True);v=stream(info,'video');a=stream(info,'audio')
            actual_frames=int(v['nb_read_frames']);delta_ms=abs(float(v['duration'])-float(a['duration']))*1000
            if actual_frames!=frames or v['codec_name']!='h264' or a['codec_name']!='aac' or delta_ms>42: raise ValueError('Final video sync or format failed')
            result.update(video_frames=actual_frames,video_duration_s=float(v['duration']),av_delta_ms=round(delta_ms,3),video_ms=round((time.monotonic()-t)*1000,2))
            names.append('animation.mp4')
        result['artifacts']={name:sha256(work/name) for name in names}
        result['elapsed_ms']=round((time.monotonic()-start)*1000,2)
        (work/'receipt.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        output.mkdir() # refuse to overwrite; receipt is published last
        try:
            for name in names+['receipt.json']:(work/name).rename(output/name)
        except Exception:
            shutil.rmtree(output);raise
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('book',type=Path);p.add_argument('source',type=Path);p.add_argument('manifest',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    print(json.dumps(assemble(a.book,a.source,json.loads(local_file(a.manifest,65536).read_text(encoding='utf8')),a.output),indent=2))
