"""Full-quality Eleven v4, Mongolian, fixed fictional 13-page book preview.

No customer data, automatic retries, public delivery, or background generation.
Provider execution is opt-in from the private operator server; plan is offline.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import urllib.request
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
import zipfile

from eleven_turbo_batch import (digest, valid_voice, private_root, open_db,
    transaction, publish_bytes, normalize_mp3, validate_wav, MAX_MP3)
from studio_media import local_file, sha256, validate_inputs, MAX_BOOK
from story_privacy import inspect

MODEL = 'eleven_v4'
LANGUAGE = 'mn'
FORMAT = 'mp3_44100_128'
FIXTURE = Path(__file__).resolve().parent / 'cloud' / 'fixture.json'
BOOK_SHA = '1fffc74e9458ede75a889666e9f130dba3d51ac1de79ff03b9616bff7f906261'
BASE_URL = 'https://api.elevenlabs.io/v1/text-to-speech/'
PAGES = 13
XML = '{http://www.w3.org/1999/xhtml}'


def lines_for(book):
    """Only the existing public fictional EPUB can enter provider execution."""
    book = local_file(book, MAX_BOOK)
    if sha256(book) != BOOK_SHA:
        raise PermissionError('Only the pinned fictional preview book is admitted')
    fixture = json.loads(FIXTURE.read_text(encoding='utf8'))
    lines = [fixture['title'], *fixture['pages']]
    if fixture['origin'] != 'MANUALLY_EDITED_SYNTHETIC' or len(lines) != PAGES:
        raise ValueError('Fictional fixture changed')
    with zipfile.ZipFile(book) as z:
        for i, text in enumerate(lines):
            if not isinstance(text, str) or not 1 <= len(text) <= 600 or inspect(text):
                raise ValueError('Narration text did not pass privacy guard')
            name = f'EPUB/page-{i:02}.xhtml'
            if z.namelist().count(name) != 1 or z.getinfo(name).file_size > 100000:
                raise ValueError('Unexpected page')
            raw = z.read(name)
            if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
                raise ValueError('Unsafe page XML')
            images = ET.fromstring(raw).findall('.//' + XML + 'img')
            if len(images) != 1 or images[0].get('alt') != text:
                raise ValueError('Narration must match the approved page')
    return lines


def plan(book):
    lines = lines_for(book)
    return {'model_id': MODEL, 'language_code': LANGUAGE, 'output_format': FORMAT,
            'book_sha256': BOOK_SHA, 'pages': PAGES,
            'input_characters': sum(map(len, lines)), 'per_page_characters': list(map(len, lines)),
            'generation_allowed': False, 'release_allowed': False,
            'billing_note': 'Character count is a local ceiling; provider credits are separately verified.'}


def speech_request(text, voice):
    valid_voice(voice)
    if not isinstance(text, str) or not 1 <= len(text) <= 600 or inspect(text):
        raise ValueError('Invalid narration text')
    return {'method': 'POST', 'url': BASE_URL + voice + '?' + urlencode({'output_format': FORMAT}),
            'body': {'text': text, 'model_id': MODEL, 'language_code': LANGUAGE}}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Provider redirect refused')


def request_audio(text, voice, key, *, opener=None):
    """Single HTTPS request. No retry, fallback, response logging or redirect."""
    if not isinstance(key, str) or not key.strip():
        raise PermissionError('Server API key required')
    fixture = json.loads(FIXTURE.read_text(encoding='utf8'))
    if fixture.get('origin') != 'MANUALLY_EDITED_SYNTHETIC' or text not in [fixture.get('title'), *fixture.get('pages', [])]:
        raise PermissionError('Only fixed fictional text is admitted')
    request = speech_request(text, voice)
    req = urllib.request.Request(request['url'], method=request['method'],
        data=json.dumps(request['body'], ensure_ascii=False).encode('utf8'),
        headers={'xi-api-key': key, 'Content-Type': 'application/json', 'Accept': 'audio/mpeg'})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=60) as response:
        if response.status != 200 or response.headers.get_content_type() != 'audio/mpeg':
            raise ValueError('Provider response is not MP3')
        audio = response.read(MAX_MP3 + 1)
        if not 0 < len(audio) <= MAX_MP3:
            raise ValueError('MP3 size invalid')
        return audio


def identity(lines, voice, approved_chars):
    return json.dumps([MODEL, BOOK_SHA, digest(json.dumps(lines, ensure_ascii=False).encode('utf8')),
                       voice, approved_chars], separators=(',', ':'))


def checked(c, lines):
    rows = c.execute('SELECT * FROM v4_attempts ORDER BY page').fetchall()
    for i, row in enumerate(rows):
        if i >= PAGES or row['page'] != i or row['chars'] != len(lines[i]):
            raise ValueError('Narration ledger mismatch')
        if row['state'] == 'COMPLETE':
            if not isinstance(row['wav'], bytes) or digest(row['wav']) != row['sha']:
                raise ValueError('Narration cache hash mismatch')
            validate_wav(row['wav'])
        elif row['state'] != 'RESERVED' or row['wav'] is not None or row['sha'] is not None or i != len(rows)-1:
            raise ValueError('Narration ledger mismatch')
    return rows


def summary(c, lines):
    rows = checked(c, lines)
    job = c.execute('SELECT identity, audition_sha FROM v4_job WHERE id=1').fetchone()
    stored = json.loads(job['identity'])
    if not isinstance(stored, list) or len(stored) != 5:
        raise ValueError('Job identity mismatch')
    valid_voice(stored[3])
    if stored[4] != sum(map(len, lines)) or job['identity'] != identity(lines, stored[3], stored[4]):
        raise ValueError('Job identity mismatch')
    approval = job['audition_sha']
    return {'model_id': MODEL, 'book_sha256': BOOK_SHA,
            'completed_pages': sum(r['state']=='COMPLETE' for r in rows),
            'reserved_characters': sum(r['chars'] for r in rows),
            'uncertain_pages': [r['page'] for r in rows if r['state']=='RESERVED'],
            'audition_sha256': rows[0]['sha'] if rows and rows[0]['state']=='COMPLETE' else None,
            'audition_approved': bool(rows and approval and approval == rows[0]['sha']),
            'commercial_rights_verified': False, 'semantic_verified': False, 'release_allowed': False}


def status(book, job):
    lines = lines_for(book)
    with closing(open_db(private_root(job))) as c, transaction(c):
        return summary(c, lines)


def approve(book, job, expected_sha):
    if not isinstance(expected_sha, str) or not re.fullmatch('[a-f0-9]{64}', expected_sha):
        raise ValueError('Exact first page WAV SHA-256 required')
    lines = lines_for(book)
    with closing(open_db(private_root(job))) as c, transaction(c):
        r = summary(c, lines)
        if r['uncertain_pages'] or r['audition_sha256'] != expected_sha:
            raise ValueError('First page does not match, or uncertain request remains')
        c.execute('UPDATE v4_job SET audition_sha=? WHERE id=1', (expected_sha,))
        return summary(c, lines)


def publish(book, job, c, lines):
    rows = checked(c, lines)
    names = {f"page-{r['page']:02}.wav" for r in rows if r['state']=='COMPLETE'}
    if any(p.name not in names for p in job.glob('page-*.wav')) or ((job/'audio_manifest.json').exists() and len(names)!=PAGES):
        raise ValueError('Unexpected existing output; preserved')
    for row in rows:
        if row['state'] == 'COMPLETE':
            publish_bytes(job, f"page-{row['page']:02}.wav", row['wav'])
    if len(rows) == PAGES and all(r['state']=='COMPLETE' for r in rows):
        manifest = {'schema': 1, 'mode': 'OPERATOR_PREVIEW_ONLY', 'package_id': 'audio',
                    'book_sha256': BOOK_SHA,
                    'pages': [{'page': r['page'], 'audio_sha256': r['sha']} for r in rows]}
        validate_inputs(book, job, manifest)
        publish_bytes(job, 'audio_manifest.json', (json.dumps(manifest, indent=2)+'\n').encode())


def execute(book, job, *, voice, approved_chars, key, confirm_existing_credits=False,
            through_page=0, provider=request_audio):
    lines = lines_for(book)
    valid_voice(voice)
    if (confirm_existing_credits is not True or type(approved_chars) is not int
            or approved_chars != sum(map(len, lines)) or not isinstance(key,str) or not key.strip()):
        raise PermissionError('Verify existing credits, approve exact book character cap and supply server key')
    if type(through_page) is not int or not 0 <= through_page < PAGES:
        raise ValueError('Invalid last page')
    job = private_root(job, create=True)
    ident = identity(lines, voice, approved_chars)
    with closing(open_db(job, create=True)) as c:
        with transaction(c):
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='job'").fetchone():
                raise ValueError('Use a separate V4 job directory, not a legacy Turbo job')
            c.execute('CREATE TABLE IF NOT EXISTS v4_job(id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL, audition_sha TEXT)')
            c.execute('CREATE TABLE IF NOT EXISTS v4_attempts(page INTEGER PRIMARY KEY, chars INTEGER NOT NULL, state TEXT NOT NULL, wav BLOB, sha TEXT)')
            old = c.execute('SELECT identity FROM v4_job WHERE id=1').fetchone()
            if old is None:
                if any(job.glob('page-*.wav')) or (job/'audio_manifest.json').exists():
                    raise ValueError('Unexpected existing output; preserved')
                c.execute('INSERT INTO v4_job VALUES(1,?,NULL)', (ident,))
            elif old[0] != ident:
                raise ValueError('Model, book, voice or character ceiling changed')
        while True:
            with transaction(c):
                rows = checked(c, lines)
                r = summary(c, lines)
                if r['uncertain_pages']:
                    raise RuntimeError('Uncertain provider request requires reconciliation; no retry')
                publish(book, job, c, lines)
                page = len(rows)
                if page > through_page:
                    return r
                if through_page > 0 and not r['audition_approved']:
                    raise PermissionError('Approve first-page audio before remaining pages')
                c.execute("INSERT INTO v4_attempts VALUES(?,?,'RESERVED',NULL,NULL)", (page,len(lines[page])))
            try:
                wav = normalize_mp3(provider(lines[page], voice, key))
            except Exception:
                raise RuntimeError('Provider or audio validation failed; reservation kept, no retry') from None
            with transaction(c):
                n = c.execute("UPDATE v4_attempts SET state='COMPLETE',wav=?,sha=? WHERE page=? AND state='RESERVED'",
                              (wav,digest(wav),page)).rowcount
                if n != 1:
                    raise RuntimeError('Narration ledger changed; stop')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('plan','execute','status','approve-audition'))
    p.add_argument('book', type=Path)
    p.add_argument('--job-dir', type=Path)
    p.add_argument('--voice-id')
    p.add_argument('--approve-input-characters', type=int, default=0)
    p.add_argument('--confirm-existing-credits', action='store_true')
    p.add_argument('--through-page', type=int, default=0, help='0=cover, 12=last story page')
    p.add_argument('--audition-sha')
    a = p.parse_args()
    try:
        if a.mode == 'plan':
            r = plan(a.book)
        elif a.job_dir is None:
            p.error('--job-dir required')
        elif a.mode == 'status':
            r = status(a.book,a.job_dir)
        elif a.mode == 'approve-audition':
            r = approve(a.book,a.job_dir,a.audition_sha)
        else:
            r = execute(a.book,a.job_dir,voice=a.voice_id,approved_chars=a.approve_input_characters,
                key=os.environ.get('ELEVENLABS_API_KEY',''), confirm_existing_credits=a.confirm_existing_credits,
                through_page=a.through_page)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    except (ValueError, PermissionError, RuntimeError, OSError, sqlite3.Error):
        raise SystemExit('Narration operation stopped; inspect the private ledger or check prerequisites. No automatic retry.') from None


if __name__ == '__main__':
    main()
