"""Bridge the reviewed local voice job into the exact V5 animation timeline.

Reads only the current, fully approved voice journal and canonical WAVs. Emits
a PCM timeline and a hash-bound per-frame mouth guide; does not synthesize
anything, render video, publish media, or approve identity/release. One-line
audition and silent previs flows are independent.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

import film3d_contract as film
from eleven_turbo_batch import RATE, private_root, wav_bytes
import story_voice_contract as voice
import story_voice_render as render

ORDER_INPUT_LIMIT = 1_000_000
JSON_INPUT_LIMIT = 1_000_000
V5_SHOTS, V5_LINES = 14, 20
SAMPLES_PER_FRAME = RATE // film.FPS
EXPECTED_REVIEW_FIELDS = {
    'schema', 'binding_sha256', 'narration_mp3_sha256', 'review_sha256',
    'human_line_review', 'review_status', 'automated_voice_verification', 'release_allowed',
}


def load_json(path, limit=JSON_INPUT_LIMIT):
    return json.loads(film.local_bytes(path, limit))


def _reviewed_lines(order, voice_job):
    """Require the active order approval and compare exact stored human review.

    The provider journal is opened mode=ro. Do not call assemble() or
    approve_full_review(): those routines can publish export files.
    """
    ready = voice.order_view(order)
    film.require(ready['status'] == 'APPROVED_FOR_PRIVATE_AUDITION',
                 'Current reviewed order voice contract required')
    contract = ready['contract']
    root = private_root(voice_job).absolute()
    db = root/'state.sqlite3'
    film.require(db.is_file(), 'Approved voice journal required')
    receipt = load_json(root/'voice_review.json')
    film.require(isinstance(receipt,dict) and set(receipt)==EXPECTED_REVIEW_FIELDS
                 and receipt['schema']==1
                 and receipt['binding_sha256']==contract['binding_sha256']
                 and receipt['review_status']=='HUMAN_REVIEWED_PRIVATE_PREVIEW'
                 and receipt['automated_voice_verification'] is False
                 and receipt['release_allowed'] is False, 'Reviewed audio receipt required')
    previous = load_json(root/'voice_receipt.json')
    film.require(isinstance(previous,dict) and previous.get('schema')==1
                 and previous.get('binding_sha256')==contract['binding_sha256']
                 and previous.get('source_sha256')==contract['source_sha256']
                 and previous.get('model_id')==contract['model_id']
                 and previous.get('language_code')==contract['language_code']
                 and previous.get('sample_rate')==RATE
                 and previous.get('release_allowed') is False
                 and previous.get('tracks',{}).get('narration',{}).get('mp3_sha256')==receipt['narration_mp3_sha256']
                 and film.digest(film.local_bytes(root/'narration.mp3', render.MAX_OUTPUT))==receipt['narration_mp3_sha256'],
                 'Narration/review binding mismatch')
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA query_only=ON')
        conn.execute('BEGIN')
        lines, rows, _, auditions_approved = render._job(conn, contract)
        film.require(auditions_approved and set(lines)==set(rows)
                     and all(r['state']=='COMPLETE' for r in rows.values()),
                     'Every utterance and audition must already be complete and approved')
        checked = {str(i):{'audio_sha256':r['audio_sha'], 'text_match':True, 'speaker_match':True}
                   for i,r in rows.items()}
        film.require(receipt['human_line_review']==checked and receipt['review_sha256']==voice.sha(checked),
                     'Every exact utterance must already have passed human listening review')
        clips = {}
        for i,line in lines.items():
            if line['role']=='narrator':
                continue  # description stays silent; never shifts the shot sequence
            data = film.local_bytes(root/f'line-{i:03d}.wav', 10_000_000)
            film.require(data==rows[i]['wav'], 'Exported line WAV does not match reviewed journal')
            clips[i] = data
    return contract, lines, clips


def compile_timeline(plan, approved_dialogue, order, voice_job, role_map, cues):
    """Return (receipt, mixed_wav), without touching the voice job or network.

    cues is keyed by V5 film line id string (not the narration job's id).
    role_map is explicit V5 role -> reviewed contract role. An overlong line
    rejects the whole artifact; adjust/re-approve the shot timing instead.
    """
    info = film.validate(plan)
    approved_hash = film.bind_dialogue(plan, approved_dialogue)
    film.require((info['shots'],info['lines'])==(V5_SHOTS,V5_LINES),
                 'Full V5 must contain all 14 shots and 20 lines')
    film.require(isinstance(cues,dict) and set(cues)=={str(i) for i in range(1,V5_LINES+1)},
                 'Every V5 utterance needs exactly one cue spec')
    contract, voiced, clips = _reviewed_lines(order, voice_job)
    film.require(isinstance(role_map,dict) and set(role_map)==set(film.ROLES)
                 and all(isinstance(x,str) and x in contract['cast'] and x!='narrator' for x in role_map.values())
                 and len(set(role_map.values()))==3, 'Three explicitly mapped reviewed character voices required')
    film.require(set(contract['cast'])=={'narrator',*role_map.values()}, 'Extra or unmatched reviewed voice role')
    audio_ids = list(clips)
    film.require(len(audio_ids)==V5_LINES, 'Reviewed job dialogue is incomplete or has extra audible lines')
    film.require(RATE%film.FPS==0, 'Integer samples per animation frame required')
    mix = bytearray(info['frames']*SAMPLES_PER_FRAME*2)
    timeline = [{'speaker':None,'viseme':'X'} for _ in range(info['frames'])]
    line_bindings = []
    shot_offset = 0
    for shot in plan['shots']:
        for line in shot['lines']:
            vid = audio_ids[line['id']-1]
            approved_line, raw = voiced[vid], clips[vid]
            film.require(approved_line['role']==role_map[line['role']]
                         and approved_line['text'].strip()==line['text'],
                         'V5 dialogue text, order or actor differs from the reviewed voice contract')
            pcm = render.validate_wav(raw)
            count = len(pcm)//2
            allowed = (line['end']-line['start'])*SAMPLES_PER_FRAME
            film.require(count<=allowed, 'Reviewed audio exceeds its V5 slot; revise the shot timing, never trim')
            spec = cues[str(line['id'])]
            film.require(isinstance(spec,dict) and spec.get('method') in ('manual','phonetic'),
                         'One real timing guide per approved voice line required; no QA fixture cues')
            frames_for_pcm = -(-count//SAMPLES_PER_FRAME)
            mouth = film.viseme_frames_for_pcm(spec,raw,frames_for_pcm)
            frame = shot_offset+line['start']
            start_sample = frame*SAMPLES_PER_FRAME
            mix[start_sample*2:(start_sample+count)*2] = pcm
            for k, shape in enumerate(mouth):
                timeline[frame+k]={'speaker':line['role'],'viseme':shape}
            line_bindings.append({'film_line':line['id'],'voice_line':vid,'shot':shot['id'],'role':line['role'],
                                  'start_sample':start_sample,'end_sample':start_sample+count,
                                  'wav_sha256':film.digest(raw),'cue_sha256':film.digest(film.canonical(spec))})
        shot_offset += shot['frames']
    wav = wav_bytes(bytes(mix))
    receipt = {'schema':1,'mode':'REVIEWED_FULL_V5_TIMING_NOT_RELEASED',
               'plan_sha256':film.digest(film.canonical(plan)), 'dialogue_sha256':approved_hash,
               'voice_binding_sha256':contract['binding_sha256'], 'sample_rate':RATE,'fps':film.FPS,
               'total_samples':len(mix)//2,'mixed_wav_sha256':film.digest(wav),'frames':timeline,
               'lines':line_bindings,'phonetics_verified':False,'release_allowed':False}
    return receipt,wav


def write_timeline(dest, receipt, wav):
    dest = Path(dest)
    private_root(dest.parent)
    film.require(not dest.exists() and not dest.is_symlink(), 'Timing package destination exists')
    # Exclusive mkdir prevents a concurrent run from replacing a prior package.
    # The matching receipt is written last; a partial package cannot be consumed.
    dest.mkdir(mode=0o700,exist_ok=False)
    with (dest/'film_audio.wav').open('xb') as out:
        out.write(wav)
    with (dest/'film_audio_timing.json').open('xb') as out:
        out.write(film.canonical(receipt))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for path in ('plan','approved_dialogue','order','voice_job','role_map','cues','dest'):
        ap.add_argument(path,type=Path)
    ap.add_argument('--private-local-only',required=True,action='store_true')
    args=ap.parse_args()
    timing,pcm=compile_timeline(load_json(args.plan,100_000),load_json(args.approved_dialogue,100_000),
                                load_json(args.order,ORDER_INPUT_LIMIT),args.voice_job,load_json(args.role_map),
                                load_json(args.cues))
    write_timeline(args.dest,timing,pcm)
    print(json.dumps({'mode':timing['mode'],'lines':len(timing['lines']),'frames':len(timing['frames']),
                      'release_allowed':False}))


def compile_with_v6(plan, approved_dialogue, order, voice_job, role_map):
    """On the private render server, use only already-reviewed bytes.
    Keep V5 timing, role and release rules. Never normalize after approval.
    """
    from story_audio_api import process
    import base64
    _, _, clips = _reviewed_lines(order, voice_job)
    film.require(len(clips) == V5_LINES, 'Incomplete V5 audio')
    cues = {}
    for i, raw in enumerate(clips.values(), 1):
        cues[str(i)] = process({'op': 'cues', 'wav': base64.b64encode(raw)})['spec']
    receipt, wav = compile_timeline(plan, approved_dialogue, order, voice_job, role_map, cues)
    return receipt, wav, cues
