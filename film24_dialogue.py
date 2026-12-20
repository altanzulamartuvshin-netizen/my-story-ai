"""Private 24 fps preview. Never writes to the reviewed master or changes approvals."""
import argparse
from array import array
import io
import json
import math
from pathlib import Path
import sys
import wave
from film3d_contract import canonical, digest, viseme_frames_for_pcm

FPS = 24
RATE = 24000
STEP = RATE // FPS
ROLES = ('girl', 'mother', 'rabbit')


def assemble(plan, lines, folder):
    """Require one hash-bound, slot-sized PCM and cue sheet per spoken line."""
    if plan.get('local_only') is not True or plan.get('release_allowed') is not False:
        raise ValueError('private draft only')
    if not lines or digest(canonical(lines)) != plan.get('dialogue_sha256'):
        raise ValueError('dialogue digest')
    total = 0
    slots = []
    for i, shot in enumerate(plan['shots'], 1):
        n = shot['frames']
        if shot['id'] != i or type(n) is not int or n <= 0 or total + n > FPS * 360:
            raise ValueError('shot timing')
        end = 0
        for line in shot['lines']:
            a, b = line['start'], line['end']
            if type(a) is not int or type(b) is not int or not end <= a < b <= n:
                raise ValueError('overlap or invalid timing')
            idx = len(slots)
            if (line['id'] != idx + 1 or line['role'] not in ROLES or idx >= len(lines)
                    or lines[idx] != {k:line[k] for k in ('id','role','text')}):
                raise ValueError('line binding')
            slots.append((line, total+a, b-a))
            end = b
        total += n
    if len(slots) != len(lines):
        raise ValueError('missing line')
    frames = [dict(speaker=None, viseme='X') for _ in range(total)]
    pcm = bytearray(total*STEP*2)
    receipts = []
    for line, offset, count in slots:
        name = Path(folder) / ('%02d' % line['id'])
        wav, cues = name.with_suffix('.wav'), name.with_suffix('.json')
        for path, maximum in [(wav, 10000000), (cues, 200000)]:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
                raise ValueError('invalid input file')
        raw = wav.read_bytes()
        spec = json.loads(cues.read_bytes())
        if spec.get('method') not in ('manual', 'phonetic'):
            raise ValueError('draft requires speech cues')
        with wave.open(io.BytesIO(raw), 'rb') as w:
            if w.getparams()[:4] != (1, 2, RATE, count*STEP):
                raise ValueError('expected exact slot PCM16 mono 24 kHz')
            data = w.readframes(count*STEP)
        if len(data) != count*STEP*2:
            raise ValueError('truncated line')
        shapes = viseme_frames_for_pcm(spec, raw, count, fps=FPS)
        samples = array('h', data)
        if sys.byteorder != 'little':
            samples.byteswap()
        visible = 0
        for j, shape in enumerate(shapes):
            window = samples[j*STEP:(j+1)*STEP]
            rms = math.sqrt(sum(v*v for v in window)/STEP)
            if rms < 0.002 * 32768:
                shape = 'X'
            visible += shape not in ('A','X')
            frames[offset+j] = dict(speaker=line['role'],viseme=shape)
        if not visible:
            raise ValueError('silent or unanimated line')
        pcm[offset*STEP*2:(offset+count)*STEP*2] = data
        receipts.append(dict(line=line['id'], role=line['role'], start=offset,
                             frames=count, visible=visible, method=spec['method'],
                             wav_sha256=digest(raw), cues_sha256=digest(canonical(spec))))
    report = dict(schema=1, mode='DRAFT_24FPS_PHONETIC', release_allowed=False,
                  fps=FPS, frames=total, lines=receipts, pcm_sha256=digest(pcm),
                  motion_sha256=digest(canonical(frames)))
    return frames, bytes(pcm), report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    frames, pcm, report = assemble(json.loads((args.source/'plan.json').read_bytes()),
        json.loads((args.source/'draft_lines.json').read_bytes()), args.source/'voices')
    args.output.mkdir(exist_ok=False)
    with wave.open(str(args.output/'dialogue.wav'), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(pcm)
    (args.output/'motion.json').write_bytes(canonical(frames))
    (args.output/'receipt.json').write_bytes(canonical(report))


if __name__ == '__main__':
    main()
