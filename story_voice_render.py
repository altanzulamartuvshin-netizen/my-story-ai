"""Private, per-utterance Eleven v4 pipeline for a reviewed story contract.

No default voices, mixed-speaker calls, fallback models, speculative retries,
or implicit approval. The legacy single-narrator fixture is unchanged.
"""
import argparse
from contextlib import closing
import io
import json
import math
import sys
import array
import os
from pathlib import Path
import sqlite3
import subprocess
import urllib.request
import wave

from eleven_turbo_batch import (digest, private_root, open_db, transaction,
    publish_bytes, wav_bytes, RATE, MAX_MP3)
from eleven_v4_book import speech_request, NoRedirect
from story_voice_contract import validate, utterances, sha, canonical, MODEL, LANGUAGE, FORMAT, YOUNG_CARTOON
from studio_media import probe, stream, local_file

MAX_OUTPUT = 80 * 1024 * 1024

MAX_UTTERANCE_SECONDS = 30

def validate_wav(raw):
    """Canonical PCM; reject silence, clipping, oversized or truncated utterances."""
    if not isinstance(raw,bytes) or not 44<=len(raw)<=44+RATE*2*MAX_UTTERANCE_SECONDS:
        raise ValueError("Invalid utterance WAV length")
    try:
        with wave.open(io.BytesIO(raw),"rb") as w:
            n=w.getnframes()
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,RATE,"NONE") or not RATE//4<=n<=RATE*MAX_UTTERANCE_SECONDS:
                raise ValueError("Invalid utterance WAV format")
            pcm=w.readframes(n)
        if len(pcm)!=2*n or wav_bytes(pcm)!=raw:
            raise ValueError("Truncated or noncanonical audio")
        samples=array.array("h",pcm)
        if sys.byteorder!="little":samples.byteswap()
        peak=max(map(abs,samples))
        if not 100<=peak<32760 or math.sqrt(sum(x*x for x in samples)/n)<30:
            raise ValueError("Silent/clipped utterance")
        return pcm
    except (wave.Error,EOFError) as exc:
        raise ValueError("Invalid WAV") from exc

YOUNG_CARTOON_FILTER = "rubberband=pitch=1.224:tempo=1:formant=shifted:pitchq=quality,alimiter=limit=0.97:level=false"

def effect_preflight(contract):
    if contract.get("voice_effects"):
        result=subprocess.run(["ffmpeg","-nostdin","-v","error","-filters"],capture_output=True,check=True,timeout=10).stdout
        if b"rubberband" not in result or b"alimiter" not in result:
            raise RuntimeError("Required cartoon voice filter unavailable; no paid request sent")

def normalize_mp3(raw, effect=None):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_MP3:
        raise ValueError("Invalid provider MP3")
    if effect not in (None,YOUNG_CARTOON):
        raise ValueError("Unknown voice effect; no fallback")
    effect_args=["-af",YOUNG_CARTOON_FILTER] if effect==YOUNG_CARTOON else []
    decoded=subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-protocol_whitelist","pipe",
        "-f","mp3","-i","pipe:0","-map","0:a:0",*effect_args,"-ac","1","-ar",str(RATE),
        "-t",str(MAX_UTTERANCE_SECONDS+0.1),"-f","s16le","pipe:1"],
        input=raw,capture_output=True,check=True,timeout=30).stdout
    # Read just beyond the bound and reject, never cut accepted output.
    if len(decoded)>RATE*2*MAX_UTTERANCE_SECONDS or len(decoded)%2:
        raise ValueError("Utterance exceeds duration limit")
    wav=wav_bytes(decoded);validate_wav(wav);return wav


def _provider(line, key, *, opener=None):
    """One voice ID in the URL and one exact spoken fragment, no alternate voice."""
    request = speech_request(line["spoken"], line["voice_id"])
    req = urllib.request.Request(request["url"], method="POST",
        data=json.dumps(request["body"], ensure_ascii=False).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=60) as response:
        if response.status != 200 or response.headers.get_content_type() != "audio/mpeg":
            raise ValueError("Provider must return complete MP3")
        data = response.read(MAX_MP3 + 1)
        if not 0 < len(data) <= MAX_MP3:
            raise ValueError("Provider audio length invalid")
        return data


def _expected(contract):
    lines = utterances(contract)
    return {row["id"]: row for row in lines}


def _first(lines):
    first = {}
    for line in lines.values():
        first.setdefault(line["role"], line["id"])
    return first


def _job(c, contract, *, create=False):
    expected = _expected(contract)
    binding = contract["binding_sha256"]
    if create:
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name IN ('job','v4_job')").fetchone():
            raise ValueError("Cannot reuse a legacy narration directory")
        c.execute("CREATE TABLE IF NOT EXISTS voice_job(id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL, audition TEXT)")
        c.execute("""CREATE TABLE IF NOT EXISTS voice_attempts(line INTEGER PRIMARY KEY, role TEXT NOT NULL,
            voice TEXT NOT NULL, spoken_sha TEXT NOT NULL, state TEXT NOT NULL, wav BLOB, audio_sha TEXT)""")
        c.execute("INSERT OR IGNORE INTO voice_job VALUES (1,?,NULL)", (binding,))
    row = c.execute("SELECT * FROM voice_job WHERE id=1").fetchone()
    if not row or row["binding"] != binding:
        raise ValueError("Obsolete story/voice revision; use a new private job")
    attempts = {}
    for a in c.execute("SELECT * FROM voice_attempts ORDER BY line"):
        line = expected.get(a["line"])
        if not line or (a["role"], a["voice"], a["spoken_sha"]) != (line["role"], line["voice_id"], sha(line["spoken"])):
            raise ValueError("Speaker or manuscript receipt mismatch")
        if a["state"] == "COMPLETE":
            if not isinstance(a["wav"], bytes) or digest(a["wav"]) != a["audio_sha"]:
                raise ValueError("Audio receipt hash mismatch")
            validate_wav(a["wav"])
        elif a["state"] != "RESERVED" or a["wav"] is not None or a["audio_sha"] is not None:
            raise ValueError("Invalid attempt state")
        attempts[a["line"]] = a
    first = _first(expected)
    auditions = {role: attempts[i]["audio_sha"] for role, i in first.items()
                 if i in attempts and attempts[i]["state"] == "COMPLETE"}
    approved = (len(auditions) == len(first) and row["audition"] == sha(auditions))
    return expected, attempts, auditions, approved


def _summary(c, contract):
    lines, attempts, auditions, approved = _job(c, contract)
    return {"binding_sha256": contract["binding_sha256"], "model_id": MODEL,
        "language_code": LANGUAGE, "utterances": len(lines),
        "completed": sum(r["state"] == "COMPLETE" for r in attempts.values()),
        "uncertain": [i for i, r in attempts.items() if r["state"] == "RESERVED"],
        "audition_sha256_by_role": auditions, "auditions_approved": approved,
        "semantic_verified": False, "release_allowed": False}


def execute(contract, job, *, approved_binding, consent_binding, approved_chars, key,
            confirm_existing_credits=False, stage="audition", provider=_provider):
    contract = validate(contract)
    expected = _expected(contract)
    binding = contract["binding_sha256"]
    if (approved_binding != binding or consent_binding != binding
            or confirm_existing_credits is not True or not isinstance(key, str) or not key.strip()
            or type(approved_chars) is not int or approved_chars != sum(len(l["spoken"]) for l in expected.values())):
        raise PermissionError("Exact revision approval, text-only ElevenLabs consent, character ceiling and existing credits required")
    if stage not in ("audition", "full"):
        raise ValueError("Invalid stage")
    effect_preflight(contract)
    root = private_root(job, create=True)
    with closing(open_db(root, create=True)) as c:
        with transaction(c):
            _job(c, contract, create=True)
        targets = sorted(_first(expected).values()) if stage == "audition" else sorted(expected)
        for i in targets:
            with transaction(c):
                _, attempts, _, approved = _job(c, contract)
                if any(a["state"] == "RESERVED" for a in attempts.values()):
                    raise RuntimeError("Uncertain paid request; reconcile manually, no automatic retry")
                if stage == "full" and not approved:
                    raise PermissionError("Listen to and approve every speaker audition before full generation")
                if i in attempts:
                    continue
                line = expected[i]
                c.execute("INSERT INTO voice_attempts VALUES (?,?,?,?,'RESERVED',NULL,NULL)",
                          (i, line["role"], line["voice_id"], sha(line["spoken"])))
            try:
                raw = normalize_mp3(provider(dict(line), key),line.get("voice_effect"))
            except Exception:
                raise RuntimeError("Speech generation or validation failed; reservation retained, no fallback or retry") from None
            with transaction(c):
                if c.execute("UPDATE voice_attempts SET state='COMPLETE',wav=?,audio_sha=? WHERE line=? AND state='RESERVED'",
                             (raw, digest(raw), i)).rowcount != 1:
                    raise RuntimeError("Attempt changed; stop")
        with transaction(c):
            report = _summary(c, contract)
            _, attempts, _, _ = _job(c, contract)
            for i, a in attempts.items():
                if a["state"] == "COMPLETE":
                    publish_bytes(root, f"line-{i:03}.wav", a["wav"])
            return report


def approve_auditions(contract, job, heard):
    contract = validate(contract)
    with closing(open_db(private_root(job))) as c, transaction(c):
        report = _summary(c, contract)
        if (report["uncertain"] or set(report["audition_sha256_by_role"]) != set(contract["cast"])
                or heard != report["audition_sha256_by_role"]):
            raise ValueError("Complete exact audition hashes for every speaker required")
        c.execute("UPDATE voice_job SET audition=? WHERE id=1", (sha(heard),))
        return _summary(c, contract)


def _encode(pcm):
    raw = wav_bytes(pcm)
    result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "wav", "-i", "pipe:0",
        "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", "96k", "-f", "mp3", "pipe:1"],
        input=raw, capture_output=True, check=True, timeout=90).stdout
    if not 0 < len(result) <= MAX_OUTPUT:
        raise ValueError("Failed audio assembly")
    return raw, result


def assemble(contract, job):
    """Narration, dialogue-only, and a film action timeline with silent narrator slots."""
    contract = validate(contract)
    root = private_root(job)
    with closing(open_db(root)) as c, transaction(c):
        expected, attempts, _, approved = _job(c, contract)
        if not approved or set(expected) != set(attempts) or any(a["state"] != "COMPLETE" for a in attempts.values()):
            raise ValueError("Incomplete approved utterances; no media output")
        book, dialogue, film, book_timeline, dialogue_timeline, film_timeline = [], [], [], [], [], []
        offsets = [0, 0]
        for i, line in expected.items():
            a = attempts[i]
            pcm = validate_wav(a["wav"])
            n = len(pcm)//2
            if offsets[0] + n > RATE * 900:
                raise ValueError("Audio duration limit")
            item = {"line": i, "page": line["page"], "role": line["role"],
                    "voice_id": line["voice_id"], "spoken_sha256": sha(line["spoken"]),
                    "audio_sha256": a["audio_sha"]}
            book_timeline.append(dict(item, start_sample=offsets[0], end_sample=offsets[0]+n))
            book.append(pcm); offsets[0] += n
            # The movie keeps the exact same time slots as the approved
            # manuscript, but replaces narration with quiet action slots.
            audible=line["role"]!="narrator"
            film_timeline.append(dict(item,start_sample=offsets[0]-n,end_sample=offsets[0],
                                      kind="DIALOGUE" if audible else "VISUAL_ACTION"))
            film.append(pcm if audible else bytes(len(pcm)))
            if audible:
                dialogue_timeline.append(dict(item, start_sample=offsets[1], end_sample=offsets[1]+n))
                dialogue.append(pcm); offsets[1] += n
        tracks = {}
        for label, chunks, timeline in (("narration", book, book_timeline), ("dialogue", dialogue, dialogue_timeline), ("film",film,film_timeline)):
            if not chunks:
                continue
            wav, mp3 = _encode(b"".join(chunks))
            publish_bytes(root, label+".wav", wav)
            publish_bytes(root, label+".mp3", mp3)
            tracks[label] = {"wav_sha256": digest(wav), "mp3_sha256": digest(mp3),
                             "timeline": timeline, "samples": sum(len(chunk)//2 for chunk in chunks)}
        receipt = {"schema": 1, "binding_sha256": contract["binding_sha256"], "source_sha256": contract["source_sha256"],
            "model_id": MODEL, "language_code": LANGUAGE, "sample_rate": RATE, "tracks": tracks,
            "semantic_verified": False, "release_allowed": False}
        publish_bytes(root, "voice_receipt.json", canonical(receipt)+b"\n")
        return receipt


def verify_track(contract, job, track):
    """Renderer/delivery gate: current contract, exact audio bytes and exact ordered line identities."""
    contract = validate(contract)
    root = private_root(job)
    receipt = json.loads(local_file(root/"voice_receipt.json", 1024*1024).read_bytes())
    # Recompute from the journal and compare receipt plus all actual audio bytes.
    rebuilt = assemble(contract, root)
    if canonical(receipt) != canonical(rebuilt) or track not in rebuilt["tracks"]:
        raise ValueError("Stale or incomplete media receipt")
    return rebuilt["tracks"][track]


def approve_full_review(contract, job, review):
    """Human listens to each actual audio clip. Matching request IDs alone is insufficient.

    This acknowledges an operator review of private playback; it is not an
    automated speaker-recognition result, ASR proof, or commercial approval.
    """
    contract = validate(contract)
    root = private_root(job)
    track = verify_track(contract, root, "narration")
    expected = {str(row["line"]): row for row in track["timeline"]}
    if not isinstance(review, dict) or set(review) != set(expected):
        raise ValueError("Human must review every utterance")
    for key, row in expected.items():
        if review[key] != {"audio_sha256":row["audio_sha256"], "text_match":True, "speaker_match":True}:
            raise ValueError("Missing or failed exact text and speaker review")
    result={"schema":1,"binding_sha256":contract["binding_sha256"],
        "narration_mp3_sha256":track["mp3_sha256"],"review_sha256":sha(review),
        "human_line_review":review,"review_status":"HUMAN_REVIEWED_PRIVATE_PREVIEW",
        "automated_voice_verification":False,"release_allowed":False}
    publish_bytes(root,"voice_review.json",canonical(result)+b"\n")
    return result


def verify_reviewed_track(contract, job, track):
    """Delivery must use the active revision and exact bytes, plus human review."""
    contract=validate(contract)
    root=private_root(job)
    result=json.loads(local_file(root/"voice_review.json",1024*1024).read_bytes())
    if not isinstance(result,dict) or result.get("binding_sha256")!=contract["binding_sha256"]:
        raise ValueError("Stale review")
    checked=approve_full_review(contract,root,result.get("human_line_review"))
    if canonical(checked)!=canonical(result):
        raise ValueError("Review receipt mismatch")
    return verify_track(contract,root,track)


def verify_current_order_track(order, job, track):
    """Never accept a caller-supplied historical contract for an order delivery."""
    from story_voice_contract import order_view
    info=order_view(order)
    if info["status"]!="APPROVED_FOR_PRIVATE_AUDITION":
        raise ValueError("Current order has no approved voice contract")
    return verify_reviewed_track(info["contract"],job,track)


def mux_movie(contract, job, video, *, video_binding, video_sha256):
    """Current reviewed film track; leave action slots silent and discard old audio."""
    contract = validate(contract)
    root = private_root(job)
    audio = verify_reviewed_track(contract, root, "film")
    if video_binding != contract["binding_sha256"]:
        raise ValueError("Video is for another script or cast")
    video = local_file(video, 128*1024*1024)
    if digest(video.read_bytes()) != video_sha256:
        raise ValueError("Picture track hash mismatch")
    info = stream(probe(video), "video")
    seconds = audio["samples"]/RATE
    if abs(float(info["duration"])-seconds) > 0.05:
        raise ValueError("Picture track must match current dialogue timing")
    target = root/"dialogue_movie.mp4"
    if target.exists() or target.is_symlink():
        raise FileExistsError("Preserve prior movie; use a new revision directory")
    import tempfile
    with tempfile.TemporaryDirectory(dir=root) as d:
        pic = Path(d)/"picture.mp4"; pic.write_bytes(video.read_bytes())
        if digest(pic.read_bytes()) != video_sha256:
            raise ValueError("Picture changed before assembly")
        temp = Path(d)/"movie.mp4"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file,pipe","-f","mov","-i",str(pic),
            "-i",str(root/"film.wav"),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-pix_fmt","yuv420p",
            "-c:a","aac","-map_metadata","-1","-movflags","+faststart",str(temp)],check=True,timeout=180)
        final = probe(temp)
        if abs(float(stream(final,"audio")["duration"])-seconds)>0.05 or abs(float(stream(final,"video")["duration"])-seconds)>0.05:
            raise ValueError("Movie audio/video duration mismatch")
        result = local_file(temp,128*1024*1024).read_bytes()
        publish_bytes(root,target.name,result)
        publish_bytes(root,"movie_receipt.json",canonical({"binding_sha256":contract["binding_sha256"],
            "video_source_sha256":video_sha256,"film_wav_sha256":audio["wav_sha256"],
            "movie_sha256":digest(result),"release_allowed":False})+b"\n")
    return target


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("plan","audition","approve-auditions","full","assemble","review","verify","movie"))
    p.add_argument("contract", type=Path); p.add_argument("--job",type=Path)
    p.add_argument("--approved-binding"); p.add_argument("--consent-binding")
    p.add_argument("--approved-chars",type=int); p.add_argument("--confirm-existing-credits",action="store_true")
    p.add_argument("--heard",type=Path); p.add_argument("--video",type=Path)
    p.add_argument("--video-binding"); p.add_argument("--video-sha256")
    a=p.parse_args()
    try:
        payload=json.loads(local_file(a.contract,256*1024).read_bytes())
        # The owner UI exports a bound approval envelope; a plain contract
        # still requires explicit CLI approval and consent arguments.
        if isinstance(payload,dict) and set(payload)=={"contract","approved_binding","consent_binding"}:
            c=validate(payload["contract"])
            a.approved_binding=a.approved_binding or payload["approved_binding"]
            a.consent_binding=a.consent_binding or payload["consent_binding"]
        else:
            c=validate(payload)
        if a.mode=="plan":
            result={"binding_sha256":c["binding_sha256"],"source_sha256":c["source_sha256"],
                "utterances":len(utterances(c)),"input_characters":sum(len(l["spoken"]) for l in utterances(c)),
                "roles":list(c["cast"]),"generation_allowed":False}
        elif a.job is None:
            p.error("--job required")
        elif a.mode in ("audition","full"):
            result=execute(c,a.job,stage=a.mode,approved_binding=a.approved_binding,consent_binding=a.consent_binding,
                approved_chars=a.approved_chars,key=os.getenv("ELEVENLABS_API_KEY",""),confirm_existing_credits=a.confirm_existing_credits)
        elif a.mode=="approve-auditions":
            result=approve_auditions(c,a.job,json.loads(local_file(a.heard,8192).read_bytes()))
        elif a.mode=="assemble":
            result=assemble(c,a.job)
        elif a.mode=="review":
            result=approve_full_review(c,a.job,json.loads(local_file(a.heard,1024*1024).read_bytes()))
        elif a.mode=="verify":
            result={"narration":verify_reviewed_track(c,a.job,"narration")}
        else:
            result={"movie":str(mux_movie(c,a.job,a.video,video_binding=a.video_binding,video_sha256=a.video_sha256))}
        print(json.dumps(result,indent=2,ensure_ascii=False))
    except (ValueError,RuntimeError,PermissionError,OSError,sqlite3.Error,subprocess.SubprocessError,TypeError,KeyError):
        raise SystemExit("Voice workflow stopped. Check private contract, approvals and ledger. No fallback or automatic retry.") from None


if __name__ == "__main__":
    main()
