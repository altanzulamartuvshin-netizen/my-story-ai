import copy
import io
import json
import subprocess
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import urlsplit
from story_voice_contract import utterances, compile_contract
from story_voice_render import execute, approve_auditions, assemble, verify_track, mux_movie, _provider, approve_full_review, verify_reviewed_track, normalize_mp3
from tests.test_story_voice_contract import contract, TITLE, PAGES, ASSIGNMENTS, CAST
from studio_media import sha256, probe, stream

class VoiceRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mp3 = subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
            "sine=frequency=440:sample_rate=24000:duration=0.7","-c:a","libmp3lame","-f","mp3","pipe:1"],
            check=True,capture_output=True).stdout

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.job=self.root/"job"
        self.contract=contract();self.calls=[]

    def fake(self,line,key):
        self.calls.append((line["id"],line["role"],line["voice_id"],line["spoken"]))
        return self.mp3

    def generate(self,**changes):
        c=self.contract
        args=dict(approved_binding=c["binding_sha256"],consent_binding=c["binding_sha256"],
                  approved_chars=sum(len(l["spoken"]) for l in utterances(c)),confirm_existing_credits=True,
                  key="test-key",provider=self.fake)
        args.update(changes)
        return execute(c,self.job,**args)

    def complete(self):
        audition=self.generate()
        approve_auditions(self.contract,self.job,audition["audition_sha256_by_role"])
        return self.generate(stage="full")

    def test_paid_calls_blocked_before_approval(self):
        for changes in ({"approved_binding":"old"},{"consent_binding":"old"},{"approved_chars":-1},
                        {"confirm_existing_credits":False},{"key":""}):
            with self.assertRaises(PermissionError):self.generate(**changes)
        self.assertFalse(self.job.exists());self.assertEqual(self.calls,[])
        with self.assertRaises(PermissionError):self.generate(stage="full")
        self.assertEqual(self.calls,[])

    def test_exact_role_sample_full_order_and_movie_no_stale_narration(self):
        r=self.generate()
        self.assertEqual(set(r["audition_sha256_by_role"]),{"narrator","girl","mother","rabbit"})
        self.assertEqual([x[:3] for x in self.calls],[(1,"narrator","N"*20),(3,"mother","M"*20),(4,"girl","G"*20),(5,"rabbit","R"*20)])
        self.assertEqual(self.calls[-1][3],"Би чамд тусална.")
        with self.assertRaises(ValueError):approve_auditions(self.contract,self.job,{"rabbit":"0"*64})
        with self.assertRaises(PermissionError):self.generate(stage="full")
        with self.assertRaises(ValueError):assemble(self.contract,self.job)
        approve_auditions(self.contract,self.job,r["audition_sha256_by_role"])
        r=self.generate(stage="full")
        self.assertEqual(r["completed"],6);self.assertEqual(len(self.calls),6)
        self.generate(stage="full");self.assertEqual(len(self.calls),6)
        receipt=assemble(self.contract,self.job)
        self.assertEqual([l["line"] for l in receipt["tracks"]["narration"]["timeline"]],list(range(1,7)))
        self.assertEqual([l["line"] for l in receipt["tracks"]["dialogue"]["timeline"]],[3,4,5,6])
        self.assertEqual(verify_track(self.contract,self.job,"dialogue"),receipt["tracks"]["dialogue"])
        self.assertFalse(receipt["release_allowed"])
        review={str(l["line"]):{"audio_sha256":l["audio_sha256"],"text_match":True,"speaker_match":True}
                for l in receipt["tracks"]["narration"]["timeline"]}
        with self.assertRaises(ValueError):approve_full_review(self.contract,self.job,{**review,"5":{**review["5"],"speaker_match":False}})
        with self.assertRaises(ValueError):approve_full_review(self.contract,self.job,{k:v for k,v in review.items() if k!="5"})
        with self.assertRaises(ValueError):verify_reviewed_track(self.contract,self.job,"narration")
        approve_full_review(self.contract,self.job,review)
        self.assertEqual(verify_reviewed_track(self.contract,self.job,"narration"),receipt["tracks"]["narration"])
        pic=self.root/"picture.mp4"
        self.assertEqual([r["kind"] for r in receipt["tracks"]["film"]["timeline"]],
                         ["VISUAL_ACTION","VISUAL_ACTION","DIALOGUE","DIALOGUE","DIALOGUE","DIALOGUE"])
        duration=receipt["tracks"]["film"]["samples"]/receipt["sample_rate"]
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=160x90:r=24",
            "-f","lavfi","-i","sine=frequency=880:sample_rate=24000","-t",str(duration),"-c:v","libx264",
            "-c:a","aac","-pix_fmt","yuv420p",str(pic)],check=True)
        with self.assertRaises(ValueError):mux_movie(self.contract,self.job,pic,video_binding="old",video_sha256=sha256(pic))
        movie=mux_movie(self.contract,self.job,pic,video_binding=self.contract["binding_sha256"],video_sha256=sha256(pic))
        info=probe(movie)
        self.assertAlmostEqual(float(stream(info,"audio")["duration"]),duration,delta=.05)
        self.assertEqual(json.loads((self.job/"movie_receipt.json").read_text())["film_wav_sha256"],receipt["tracks"]["film"]["wav_sha256"])

    def test_no_reuse_on_revision_or_tampered_audio(self):
        self.complete();assemble(self.contract,self.job)
        newer=contract(2)
        with self.assertRaises(ValueError):assemble(newer,self.job)
        (self.job/"dialogue.wav").write_bytes(b"old audio")
        with self.assertRaises(ValueError):verify_track(self.contract,self.job,"dialogue")

    def test_pronunciation_binds_provider_text_and_rejects_previous_audio(self):
        old=self.contract
        self.generate()
        corrected=compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,1,[{"source":"Туулай аа","spoken":"Туулаай"}])
        self.contract=corrected
        with self.assertRaises(PermissionError):self.generate(approved_binding=old["binding_sha256"])
        with self.assertRaises(ValueError):self.generate()
        self.job=self.root/"corrected";self.calls=[]
        self.generate()
        self.assertEqual(next(x for x in self.calls if x[1]=="girl")[3],"Туулаай, туслаач!")

    def test_cartoon_effect_applies_to_only_the_chosen_role_and_requires_new_job(self):
        old=self.contract
        self.generate()
        self.contract=compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,1,voice_effects={"rabbit":"cartoon_young_v1"})
        with self.assertRaises(PermissionError):self.generate(approved_binding=old["binding_sha256"])
        with self.assertRaises(ValueError):self.generate()
        self.job=self.root/"effect"
        self.generate()
        baseline=normalize_mp3(self.mp3)
        styled=normalize_mp3(self.mp3,"cartoon_young_v1")
        self.assertNotEqual(styled,baseline)
        self.assertEqual((self.job/"line-005.wav").read_bytes(),styled)
        self.assertEqual((self.job/"line-004.wav").read_bytes(),baseline)

    def test_uncertain_no_fallback(self):
        def fail(line,key):
            self.calls.append(line["id"]);raise OSError("timeout")
        with self.assertRaises(RuntimeError):self.generate(provider=fail)
        with self.assertRaises(RuntimeError):self.generate()
        self.assertEqual(self.calls,[1])

    def test_provider_exact_rabbit_endpoint_and_text(self):
        rabbit=next(l for l in utterances(self.contract) if l["role"]=="rabbit")
        r=io.BytesIO(self.mp3);r.status=200;r.headers=Message();r.headers["Content-Type"]="audio/mpeg"
        opener=Mock();opener.open.return_value=r
        self.assertEqual(_provider(rabbit,"fixture-key",opener=opener),self.mp3)
        req=opener.open.call_args.args[0]
        self.assertEqual(urlsplit(req.full_url).path,"/v1/text-to-speech/"+"R"*20)
        self.assertEqual(json.loads(req.data),{"text":rabbit["spoken"],"model_id":"eleven_v4","language_code":"mn"})

if __name__=="__main__":unittest.main()
