import json
import math
import os
import shutil
import struct
import tempfile
import threading
import wave
from pathlib import Path
from unittest.mock import patch

import pytest
import requests

import config
import studio
import studio_lipsync_pilot as pilot

PID = '3' * 32


def fixture(tmp):
    wav, cues = tmp / 'tone.wav', tmp / 'cue.json'
    with wave.open(str(wav), 'wb') as handle:
        handle.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        handle.writeframes(b''.join(struct.pack('<h', int(2700 * math.sin(i * .088))) for i in range(24000)))
    cues.write_text(json.dumps({'metadata': {'soundFile': '/never-disclose/private.wav'}, 'mouthCues': [
        {'start': .2, 'end': .45, 'value': 'D'},
        {'start': .5, 'end': .8, 'value': 'F'},
        {'start': 1, 'end': 1.25, 'value': 'A'}]}))
    return wav, cues


@pytest.mark.parametrize('cues', [
    [{'start': 0, 'end': 3, 'value': 'A'}],
    [{'start': 0, 'end': .5, 'value': 'X'}],
    [{'start': -.1, 'end': .5, 'value': 'B'}],
    [{'start': True, 'end': 1.2, 'value': 'B'}],
    [{'start': 0, 'end': .5, 'value': 'K'}],
    [{'start': 0, 'end': .5, 'value': 'D'}, {'start': .3, 'end': .7, 'value': 'A'}],
    [{'start': 0, 'end': .5, 'value': []}],
])
def test_reject_bad_timing_or_shape(cues):
    with pytest.raises(ValueError):
        pilot.read_cues(json.dumps({'mouthCues': cues}), 2)


def test_silence_gap_stays_closed(tmp_path):
    _, cues = fixture(tmp_path)
    parsed = pilot.read_cues(cues.read_bytes(), 1.5)
    starts = [row[0] for row in parsed]
    assert [pilot.shape_at(parsed, starts, t) for t in (0, .3, .46, .75, .96, 1.15, 1.4)] == list('XDXFXAX')


@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'), reason='FFmpeg needed')
def test_real_mux_and_local_operator_delivery(tmp_path):
    wav, cues = fixture(tmp_path)
    data = tmp_path / 'data'
    root = data / 'lipsync-pilots' / PID
    report = pilot.render(root, wav, cues, 'qa_fixture')
    assert report['frames'] == 36 and report['review'] == 'NOT_REVIEWED'
    assert report['production_ready'] is False
    _, video = pilot.preview(root)
    assert b'ftyp' in video[:32]
    assert 'private.wav' not in (root / 'mouth-cues.json').read_text()
    with pytest.raises(ValueError):
        pilot.render(root, wav, cues, 'qa_fixture')
    env = {'STORY_LIPSYNC_PILOT_PREVIEW': '1', 'STORY_PREVIEW': '0', 'STORY_BIND': '127.0.0.1',
           'STORY_CODESPACE_PILOT': '0', 'CODESPACES': 'false'}
    with patch.object(config, 'DATA', data), patch.dict(os.environ, env):
        studio.init()
        studio.create_user('lipadmin', 'fixture-password-admin', 'admin')
        studio.create_user('lipother', 'fixture-password-user')
        http = studio.ThreadingHTTPServer(('127.0.0.1', 0), studio.Handler)
        with patch.object(studio, 'PORT', http.server_address[1]):
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            address = f'http://127.0.0.1:{studio.PORT}'
            route = address + '/api/admin/lipsync-pilot/' + PID
            try:
                assert requests.get(route, timeout=5).status_code in (401, 403)
                with requests.Session() as admin, requests.Session() as other:
                    for session, user, suffix in [(admin, 'lipadmin', 'admin'), (other, 'lipother', 'user')]:
                        r = session.post(address + '/api/login', json={'username': user,
                                         'password': 'fixture-password-' + suffix}, headers={'X-Story-Local': '1'}, timeout=5)
                        assert r.status_code == 200
                    assert other.get(route, timeout=5).status_code == 403
                    assert admin.get(route, headers={'Forwarded': 'for=192.0.2.1'}, timeout=5).status_code == 403
                    assert 'хүний хэл яриа биш' in admin.get(route, timeout=5).text
                    assert admin.get(route + '/receipt.json', timeout=5).json() == report
                    response = admin.get(route + '/motion.mp4', timeout=5)
                    assert response.status_code == 200
                    assert response.headers['Content-Type'] == 'video/mp4'
                    assert response.headers['Cache-Control'] == 'no-store' and response.content == video
                    with patch.dict(os.environ, {'STORY_LIPSYNC_PILOT_PREVIEW': '0'}):
                        assert admin.get(route, timeout=5).status_code == 403
                    (root / 'mouth-cues.json').write_text('{}')
                    assert admin.get(route + '/motion.mp4', timeout=5).status_code == 400
            finally:
                http.shutdown()
                http.server_close()
                worker.join(timeout=5)
