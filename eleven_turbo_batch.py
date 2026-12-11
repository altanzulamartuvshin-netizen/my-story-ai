"""Server-side operator preview for the fixed fictional Naran cartoon.
No browser secrets, other model fallback, automatic retry, or commercial approval.
Each possibly billed scene is reserved durably before opening its connection.
The character ceiling is a local request bound, not an account credit guarantee.
"""
import argparse
import asyncio
import base64
from contextlib import closing, contextmanager
import hashlib
import io
import json
import logging
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import tempfile
from urllib.parse import urlencode
import wave
import zipfile

MODEL = 'eleven_v4_turbo'
RATE = 24000
MAX_MP3 = 1024 * 1024
OUTPUT = 'eleven_turbo_preview.zip'
BUNDLE = 'eleven_turbo_preview.msturbo'
FIXTURE = Path(__file__).with_name('eleven_story_fixture.json')
STORY_SHA = 'e0879018cb0feb9c271470ca14c685245466798b5b8deb32cc20c92f5574afd5'
URL = 'wss://api.elevenlabs.io/v1/text-to-dialogue/stream-input?' + urlencode({
    'model_id': MODEL, 'language_code': 'mn', 'output_format': 'mp3_44100_128'})


def digest(data):
    return hashlib.sha256(data).hexdigest()


def captions():
    raw = FIXTURE.read_bytes()
    if digest(raw) != STORY_SHA:
        raise ValueError('Fictional story integrity mismatch')
    lines = json.loads(raw)
    if len(lines) != 12 or sum(map(len, lines)) != 414:
        raise ValueError('Unexpected story')
    return lines


def plan():
    lines = captions()
    return {'model_id': MODEL, 'language_code': 'mn', 'scene_count': len(lines),
            'input_characters': sum(map(len, lines)), 'per_scene_characters': list(map(len, lines)),
            'story_sha256': STORY_SHA, 'generation_allowed': False,
            'billing_note': 'Input character ceiling only. Actual provider charges depend on account and terms.'}


def valid_voice(voice):
    if not isinstance(voice, str) or not re.fullmatch(r'[A-Za-z0-9]{20}', voice):
        raise ValueError('Explicit approved voice ID required')


async def request_audio(text, voice, key, *, connector=None):
    """Documented single-voice Text to Dialogue websocket; no reconnect loop."""
    valid_voice(voice)
    if text not in captions() or not key:
        raise PermissionError('Fixed fictional text and API key required')
    if connector is None:
        from websockets.asyncio.client import connect
        # websockets 16.0 follows cross-origin redirects by default. Never
        # forward the authenticated upgrade request (including xi-api-key).
        class NoRedirect(connect):
            def process_redirect(self, exc):
                return exc
        connector = NoRedirect
    logger = logging.Logger('story-eleven-private', level=logging.CRITICAL)
    logger.addHandler(logging.NullHandler())
    chunks = bytearray()
    async with asyncio.timeout(90):
        async with connector(URL, additional_headers={'xi-api-key': key},
                             open_timeout=10, close_timeout=3, max_size=2*MAX_MP3,
                             max_queue=4, compression=None, logger=logger) as ws:
            for message in ({'voices': [voice]}, {'inputs': [{'text': text, 'voice_id': voice}]}, {'close_socket': True}):
                await ws.send(json.dumps(message, ensure_ascii=False))
            for _ in range(2048):
                raw = await ws.recv()
                if not isinstance(raw, str):
                    raise ValueError('Unexpected binary message')
                frame = json.loads(raw)
                if not isinstance(frame, dict) or any(frame.get(k) for k in ('error','error_code','error_message')):
                    raise ValueError('Provider error')
                if 'audio' in frame:
                    value = frame['audio']
                    if not isinstance(value,str) or len(value) > 4*((MAX_MP3-len(chunks)+2)//3):
                        raise ValueError('Audio exceeds size bound')
                    chunks.extend(base64.b64decode(value, validate=True))
                    if len(chunks)>MAX_MP3:
                        raise ValueError('Audio exceeds size bound')
                if frame.get('is_final') is True:
                    if not chunks:
                        raise ValueError('Empty final audio')
                    return bytes(chunks)
    raise ValueError('Missing final audio')


def wav_bytes(pcm):
    out = io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setparams((1,2,RATE,0,'NONE','not compressed'))
        w.writeframes(pcm)
    return out.getvalue()


def validate_wav(raw):
    if not isinstance(raw,bytes) or not 44 <= len(raw) <= 44+9*RATE*2:
        raise ValueError('Invalid WAV size or duration')
    try:
        with wave.open(io.BytesIO(raw),'rb') as w:
            count = w.getnframes()
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype()) != (1,2,RATE,'NONE') or not RATE//4<=count<=9*RATE:
                raise ValueError('WAV format or duration invalid')
            pcm = w.readframes(count)
        if len(pcm)!=2*count or wav_bytes(pcm)!=raw:
            raise ValueError('Noncanonical or incomplete WAV')
        values = memoryview(pcm).cast('h')
        if __import__('sys').byteorder!='little':
            import array
            values=array.array('h',pcm);values.byteswap()
        peak=max(map(abs,values))
        if not 100<=peak<32760 or math.sqrt(sum(x*x for x in values)/count)<30:
            raise ValueError('Silent or clipped audio')
        return pcm
    except (wave.Error, EOFError) as exc:
        raise ValueError('Invalid WAV') from exc


def normalize_mp3(data):
    if not isinstance(data,bytes) or not 0<len(data)<=MAX_MP3:
        raise ValueError('Invalid MP3 size')
    # Decode at most 9.1 seconds; any output longer than 9 seconds is rejected,
    # not trimmed to fit the scene. Explicit mp3/pipe input prevents URL fetching.
    try:
        p=subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','pipe',
            '-f','mp3','-i','pipe:0','-map','0:a:0','-ac','1','-ar',str(RATE),'-t','9.1',
            '-f','s16le','pipe:1'],input=data,capture_output=True,check=True,timeout=15)
    except (subprocess.SubprocessError,OSError) as exc:
        raise ValueError('MP3 decode failed') from exc
    if not RATE//2<=len(p.stdout)<=9*RATE*2 or len(p.stdout)%2:
        raise ValueError('Scene duration must be 0.25-9 seconds')
    raw=wav_bytes(p.stdout);validate_wav(raw);return raw


def private_root(root, create=False):
    root=Path(root)
    if create:
        root.mkdir(mode=0o700,exist_ok=True)
    if root.is_symlink() or not root.is_dir() or root.stat().st_mode & 0o077:
        raise ValueError('Owner-private job directory required (0700)')
    if hasattr(os,'getuid') and root.stat().st_uid != os.getuid():
        raise ValueError('Job directory owner mismatch')
    # No shared-user writable directory or redirected job database.
    for name in ('state.sqlite3','state.sqlite3-journal','state.sqlite3-wal','state.sqlite3-shm',OUTPUT,BUNDLE):
        p=root/name
        if p.is_symlink() or (p.exists() and (not stat.S_ISREG(p.stat().st_mode) or p.stat().st_nlink!=1)):
            raise ValueError('Unexpected job file type')
    return root


@contextmanager
def transaction(c):
    c.execute('BEGIN IMMEDIATE')
    try:
        yield
        c.commit()
    except BaseException:
        c.rollback()
        raise


def open_db(root, create=False):
    path=root/'state.sqlite3'
    if create and not path.exists():
        try:
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        except FileExistsError:
            pass
    if not path.is_file() or path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError('Private state database required')
    c=sqlite3.connect(path,timeout=5,isolation_level=None)
    c.row_factory=sqlite3.Row
    return c


def setup(c,voice,limit):
    identity=json.dumps([MODEL,STORY_SHA,voice,limit],separators=(',',':'))
    with transaction(c):
        c.execute('CREATE TABLE IF NOT EXISTS job (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS attempts (scene INTEGER PRIMARY KEY, chars INTEGER NOT NULL, status TEXT NOT NULL, wav BLOB, sha TEXT)')
        row=c.execute('SELECT identity FROM job WHERE id=1').fetchone()
        if row is None:
            c.execute('INSERT INTO job VALUES (1,?)',(identity,))
        elif row[0]!=identity:
            raise ValueError('Job voice, story, model or authorized budget changed')


def checked_rows(c):
    rows=c.execute('SELECT * FROM attempts ORDER BY scene').fetchall()
    lines=captions()
    for i,r in enumerate(rows,1):
        if i>len(lines) or r['scene']!=i or r['chars']!=len(lines[i-1]):
            raise ValueError('Attempt ledger integrity mismatch')
        if r['status']=='COMPLETE':
            if not isinstance(r['wav'],bytes) or digest(r['wav'])!=r['sha']:
                raise ValueError('Cached WAV integrity mismatch')
            validate_wav(r['wav'])
        elif r['status']!='RESERVED' or r['wav'] is not None or r['sha'] is not None or i!=len(rows):
            raise ValueError('Attempt ledger integrity mismatch')
    return rows


def report(c):
    rows=checked_rows(c)
    model,story,voice,limit=json.loads(c.execute('SELECT identity FROM job WHERE id=1').fetchone()[0])
    return {'model_id':model,'story_sha256':story,'voice_id':voice,'approved_input_characters':limit,
            'reserved_input_characters':sum(r['chars'] for r in rows),
            'completed_scenes':sum(r['status']=='COMPLETE' for r in rows),
            'uncertain_scenes':[r['scene'] for r in rows if r['status']=='RESERVED'],
            'commercial_rights_verified':False,'semantic_verified':False,'release_allowed':False}


def audition_approved(c, rows):
    if not rows or rows[0]['status'] != 'COMPLETE':
        return False
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='audition_approval'").fetchone():
        return False
    row = c.execute('SELECT identity, sha FROM audition_approval WHERE id=1').fetchone()
    identity = c.execute('SELECT identity FROM job WHERE id=1').fetchone()[0]
    return row is not None and tuple(row) == (identity, rows[0]['sha'])


def audition_status(c):
    rows = checked_rows(c)
    return {'audition_approved': audition_approved(c, rows),
            'audition_sha256': rows[0]['sha'] if rows and rows[0]['status']=='COMPLETE' else None}


def approve_audition(root, expected_sha):
    """Explicit operator attestation for the exact first recording, never an automatic QA pass."""
    if not isinstance(expected_sha, str) or not re.fullmatch(r'[a-f0-9]{64}', expected_sha):
        raise ValueError('Exact audition SHA-256 required')
    with closing(open_db(private_root(root))) as c:
        with transaction(c):
            rows = checked_rows(c)
            if not rows or rows[0]['status'] != 'COMPLETE' or rows[0]['sha'] != expected_sha:
                raise ValueError('Audition audio does not match')
            if any(row['status']=='RESERVED' for row in rows):
                raise RuntimeError('Uncertain provider attempt requires reconciliation; no approval')
            identity = c.execute('SELECT identity FROM job WHERE id=1').fetchone()[0]
            model, story, voice, limit = json.loads(identity)
            valid_voice(voice)
            if model != MODEL or story != STORY_SHA or type(limit) is not int or not 414<=limit<=10000:
                raise ValueError('Job identity mismatch')
            c.execute('CREATE TABLE IF NOT EXISTS audition_approval (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL, sha TEXT NOT NULL)')
            prior = c.execute('SELECT identity, sha FROM audition_approval WHERE id=1').fetchone()
            if prior is None:
                c.execute('INSERT INTO audition_approval VALUES (1,?,?)',(identity,expected_sha))
            elif tuple(prior) != (identity,expected_sha):
                raise ValueError('Existing audition approval differs; preserved')
        return {**audition_status(c), 'provider_called':False, 'semantic_verified':False, 'release_allowed':False}


def status(root):
    with closing(open_db(private_root(root))) as c:
        with transaction(c):
            return {**report(c), **audition_status(c)}


def package_bytes(c):
    r=report(c);rows=checked_rows(c)
    if r['completed_scenes']!=12:
        raise ValueError('All 12 scenes required')
    pcm=bytearray(120*RATE*2)
    out=io.BytesIO();r['artifacts']={};r['timeline']=[]
    with zipfile.ZipFile(out,'w') as z:
        for row in rows:
            scene=row['scene'];name=f'scene-{scene:02}.wav';raw=row['wav'];samples=validate_wav(raw)
            start=((scene-1)*10*RATE+RATE//2)*2
            pcm[start:start+len(samples)]=samples
            r['timeline'].append({'scene':scene,'start_sample':start//2,'end_sample':(start+len(samples))//2})
            r['artifacts'][name]=digest(raw)
            z.writestr(zipfile.ZipInfo(name),raw,compress_type=zipfile.ZIP_DEFLATED)
        merged=wav_bytes(bytes(pcm));r['artifacts']['narration-120s.wav']=digest(merged)
        r['duration_s']=120
        z.writestr(zipfile.ZipInfo('narration-120s.wav'),merged,compress_type=zipfile.ZIP_DEFLATED)
        z.writestr(zipfile.ZipInfo('receipt.json'),json.dumps(r,indent=2)+'\n',compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def turbo_bundle(c):
    rows=checked_rows(c)
    r=report(c)
    if r['completed_scenes']!=12:
        raise ValueError('All 12 scenes required')
    meta={'schema':1,'model_id':MODEL,'story_sha256':STORY_SHA,'voice_id':r['voice_id'],
          'clips':[{'scene':row['scene'],'length':len(row['wav']),'sha256':row['sha']} for row in rows]}
    header=json.dumps(meta,separators=(',',':')).encode('utf8')
    if not 0<len(header)<=16384:
        raise ValueError('Bundle header limit')
    return b'MSTURBO1'+len(header).to_bytes(4,'little')+header+b''.join(row['wav'] for row in rows)


def publish_bytes(root,name,raw):
    target=root/name
    if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_nlink!=1)):
        raise ValueError('Unexpected output file type')
    if target.exists():
        if target.stat().st_size!=len(raw) or target.read_bytes()!=raw:
            raise ValueError('Existing output differs; preserved')
        return
    # Exclusive link; concurrent execution cannot overwrite the output.
    with tempfile.NamedTemporaryFile(dir=root,prefix='.preview-',delete=False) as f:
        p=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
    try:
        try:
            os.link(p,target)
        except FileExistsError:
            if target.is_symlink() or target.stat().st_size!=len(raw) or target.read_bytes()!=raw:
                raise ValueError('Existing output differs; preserved')
    finally:
        p.unlink()


def export_scene(root,scene):
    """Read a finished scene for human audition, without any provider call."""
    if type(scene) is not int or not 1<=scene<=12:
        raise ValueError('Invalid scene')
    root=private_root(root)
    with closing(open_db(root)) as c:
        rows=checked_rows(c)
        if scene>len(rows) or rows[scene-1]['status']!='COMPLETE':
            raise ValueError('Scene has not completed')
        name=f'scene-{scene:02}.wav'
        publish_bytes(root,name,rows[scene-1]['wav'])
        return root/name


def publish(root,c):
    outputs={OUTPUT:package_bytes(c),BUNDLE:turbo_bundle(c)}
    for name,raw in outputs.items():
        target=root/name
        if target.exists() and (target.stat().st_size!=len(raw) or target.read_bytes()!=raw):
            raise ValueError('Existing output differs; preserved')
    for name,raw in outputs.items():
        publish_bytes(root,name,raw)


async def run_batch(root,*,voice_id,approved_chars,api_key,through_scene=1,provider=request_audio):
    valid_voice(voice_id);lines=captions()
    if type(approved_chars) is not int or not 414<=approved_chars<=10000:
        raise PermissionError('Approve the full fixed 414-character ceiling explicitly')
    if type(through_scene) is not int or not 1<=through_scene<=12:
        raise ValueError('Invalid scene limit')
    if not isinstance(api_key,str) or not api_key.strip():
        raise PermissionError('Server API key required')
    root=private_root(root,create=True)
    with closing(open_db(root,create=True)) as c:
        setup(c,voice_id,approved_chars)
        while True:
            with transaction(c):
                rows=checked_rows(c)
                if any(r['status']=='RESERVED' for r in rows):
                    raise RuntimeError('Uncertain provider attempt requires reconciliation; no retry')
                if any((root/name).exists() for name in (OUTPUT,BUNDLE)) and len(rows)!=12:
                    raise ValueError('Unexpected existing output; preserved')
                scene=len(rows)+1
                if scene>through_scene:
                    break
                if through_scene>1 and not audition_approved(c,rows):
                    raise PermissionError('First-scene audition approval required; no provider request')
                text=lines[scene-1];count=len(text)
                if sum(r['chars'] for r in rows)+count>approved_chars:
                    raise PermissionError('Input character ceiling reached')
                c.execute('INSERT INTO attempts VALUES (?,?,?,NULL,NULL)',(scene,count,'RESERVED'))
            try:
                audio=await provider(text,voice_id,api_key)
                wav=normalize_mp3(audio)
            except Exception:
                raise RuntimeError('Provider or audio validation failed; attempt reserved; no automatic retry') from None
            with transaction(c):
                cur=c.execute("UPDATE attempts SET status='COMPLETE',wav=?,sha=? WHERE scene=? AND status='RESERVED'",(wav,digest(wav),scene))
                if cur.rowcount!=1:
                    raise RuntimeError('Attempt ledger changed; stop')
        r=report(c)
        if r['completed_scenes']==12:
            publish(root,c)
        return {**r, **audition_status(c)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('plan','status','execute','export-scene','approve-audition'))
    p.add_argument('--job-dir',type=Path);p.add_argument('--voice-id')
    p.add_argument('--approve-input-characters',type=int,default=0)
    p.add_argument('--through-scene',type=int,default=1);p.add_argument('--scene',type=int,default=1)
    p.add_argument('--audition-sha')
    a=p.parse_args()
    if a.mode=='plan':
        r=plan()
    else:
        if a.job_dir is None:p.error('--job-dir required')
        if a.mode=='status':r=status(a.job_dir)
        elif a.mode=='export-scene':r={'wav':str(export_scene(a.job_dir,a.scene)),'provider_called':False,'semantic_verified':False}
        elif a.mode=='approve-audition':r=approve_audition(a.job_dir,a.audition_sha)
        else:r=asyncio.run(run_batch(a.job_dir,voice_id=a.voice_id,approved_chars=a.approve_input_characters,
                    api_key=os.environ.get('ELEVENLABS_API_KEY',''),through_scene=a.through_scene))
    print(json.dumps(r,indent=2,ensure_ascii=False))


if __name__=='__main__':
    try:main()
    except (ValueError,PermissionError,RuntimeError,OSError,sqlite3.Error) as exc:
        # No provider response or secret-bearing exception is printed.
        if type(exc) in (ValueError,PermissionError,RuntimeError):print(str(exc),file=__import__('sys').stderr)
        else:print('Job I/O failed; inspect private state before retry',file=__import__('sys').stderr)
        raise SystemExit(2) from None
