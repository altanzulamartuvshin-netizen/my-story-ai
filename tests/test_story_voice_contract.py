import copy
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from story_voice_contract import compile_contract, validate, utterances, order_view, sha
import config
import studio
import engine

CAST = {
    "narrator": {"voice_id": "N"*20, "label": "Narrator test"},
    "girl": {"voice_id": "G"*20, "label": "Girl test"},
    "mother": {"voice_id": "M"*20, "label": "Mother test"},
    "rabbit": {"voice_id": "R"*20, "label": "Rabbit test"},
}
TITLE = "Бяцхан од"
PAGES = ["Бяцхан од гэрэлтэв. Тэр одыг харлаа.",
         "Туулай аа, туслаач! Би чамд тусална. Баярлалаа."]
ASSIGNMENTS = [[{"role":"narrator","text":TITLE}],
    [{"role":"narrator","text":"Бяцхан од гэрэлтэв. "},{"role":"mother","text":"Тэр одыг харлаа."}],
    [{"role":"girl","text":"Туулай аа, туслаач! "},{"role":"rabbit","text":"Би чамд тусална. "},
     {"role":"girl","text":"Баярлалаа."}]]


def contract(revision=1):
    return compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,revision)


class VoiceContract(unittest.TestCase):
    def test_exact_script_and_voice_id_binding(self):
        c=contract()
        self.assertEqual(validate(c),c)
        self.assertEqual([a["role"] for a in utterances(c)],["narrator","narrator","mother","girl","rabbit","girl"])
        self.assertEqual([a["voice_id"] for a in utterances(c)],["N"*20,"N"*20,"M"*20,"G"*20,"R"*20,"G"*20])
        self.assertEqual(c["source_sha256"],sha([TITLE,*PAGES]))
        self.assertNotEqual(c["binding_sha256"],contract(2)["binding_sha256"])

    def test_omission_reorder_wrong_role_and_voice_rejected(self):
        c=contract()
        for mutate in (
            lambda x:x["pages"][2]["lines"].pop(),
            lambda x:x["pages"][2]["lines"].reverse(),
            lambda x:x["pages"][2]["lines"][1].update(voice_id="M"*20),
            lambda x:x["pages"][2]["lines"][1].update(role="mother"),
            lambda x:x["cast"]["rabbit"].update(voice_id="M"*20),
            lambda x:x["pages"][2].update(text="Old version."),
            lambda x:x.update(model_id="eleven_v4_turbo"),
        ):
            damaged=copy.deepcopy(c);mutate(damaged)
            with self.assertRaises(ValueError):validate(damaged)

    def test_exact_coverage_and_no_guessing(self):
        for mut in (
            lambda x:x[2].pop(),
            lambda x:x[2][1].update(role="unknown"),
            lambda x:x[2][1].update(text="Би өөр зүйл хэлнэ. "),
        ):
            bad=copy.deepcopy(ASSIGNMENTS);mut(bad)
            with self.assertRaises(ValueError):compile_contract(TITLE,PAGES,bad,CAST,1)
        bad=copy.deepcopy(CAST);bad["rabbit"]["voice_id"]=bad["girl"]["voice_id"]
        with self.assertRaises(ValueError):compile_contract(TITLE,PAGES,ASSIGNMENTS,bad,1)

    def test_private_pronunciation_changes_spoken_not_source(self):
        original=contract()
        rules=[{"source":"Туулай аа","spoken":"Туулаай"}]
        corrected=compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,1,rules)
        self.assertEqual(corrected["schema"],2)
        self.assertEqual(corrected["source_sha256"],original["source_sha256"])
        self.assertNotEqual(corrected["binding_sha256"],original["binding_sha256"])
        self.assertEqual(utterances(corrected)[3]["text"],"Туулай аа, туслаач! ")
        self.assertEqual(utterances(corrected)[3]["spoken"],"Туулаай, туслаач!")
        self.assertEqual(utterances(corrected)[3]["voice_id"],"G"*20)
        self.assertEqual(validate(corrected),corrected)
        for bad in ([{"source":"Зохиолд байхгүй","spoken":"Өөр үг"}],
                    [{"source":"Туулай аа","spoken":"Өөр. Өгүүлбэр"}],
                    rules+[{"source":"Туулай","spoken":"Туулаай"}], rules+rules):
            with self.assertRaises(ValueError):compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,1,bad)
        damaged=copy.deepcopy(corrected);damaged["pages"][2]["lines"][0]["spoken"]="Туулай аа, туслаач!"
        with self.assertRaises(ValueError):validate(damaged)

    def test_cartoon_effect_is_explicit_role_bound_and_invalidates_binding(self):
        original=contract()
        effects={"rabbit":"cartoon_young_v1"}
        changed=compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,1,voice_effects=effects)
        self.assertEqual(changed["schema"],3)
        self.assertEqual(changed["source_sha256"],original["source_sha256"])
        self.assertNotEqual(changed["binding_sha256"],original["binding_sha256"])
        for l in utterances(changed):
            self.assertEqual(l.get("voice_effect"),effects.get(l["role"]))
        self.assertEqual(validate(changed),changed)
        for invalid in ({"narrator":"cartoon_young_v1"},{"rabbit":"arbitrary"},{"unknown":"cartoon_young_v1"}):
            with self.assertRaises(ValueError):compile_contract(TITLE,PAGES,ASSIGNMENTS,CAST,1,voice_effects=invalid)
        damaged=copy.deepcopy(changed);damaged["pages"][2]["lines"][1].pop("voice_effect")
        with self.assertRaises(ValueError):validate(damaged)


class StudioVoice(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.data=patch.object(config,"DATA",Path(self.tmp.name));self.data.start();self.addCleanup(self.data.stop)
        studio.init()
        self.a={"id":studio.create_user("customer_a","synthetic-password-a"),"role":"customer"}
        self.b={"id":studio.create_user("customer_b","synthetic-password-b"),"role":"customer"}
        self.ad={"id":studio.create_user("test_admin","synthetic-password-admin","admin"),"role":"admin"}
    def create(self):
        c=studio.child_add(self.a,{"nickname":"Зохиомол","age":3,"fictional":True,"consent":True})
        b={"child_id":c["id"],"topic_id":"SEED-FEELINGS-01","idea":0,"idempotency":"voice-contract-test"}
        return c,studio.order_add(self.a,b),b

    def test_owner_stages_and_approves_exact_story_then_revision_invalidates(self):
        _,order,_=self.create();i=order["id"]
        # Set an approved current fictional manuscript directly; use the real
        # owner authorization, action handler, persistence and view.
        row=studio.get_order(self.a,i);o=engine.load(i,row["engine_token"])
        o["state"]="APPROVED";o["story_approval_sha256"]=engine.story_digest(o)
        o["approval"]={"plan_sha256":engine.story_digest(o)}
        engine.save(o)
        pages=[o["plan"]["title"],*[p["text"] for p in o["plan"]["pages"]]]
        assignments=[[{"role":"narrator","text":p}] for p in pages]
        by_role={"narrator":CAST["narrator"]}
        # Split unusually long pages without changing a character.
        for n,p in enumerate(pages[1:],1):
            if len(p)>130:
                cut=p.rfind(" ",0,120)+1
                assignments[n]=[{"role":"narrator","text":p[:cut]},{"role":"narrator","text":p[cut:]}]
        body={"action":"stage_voice_contract","story_sha256":engine.story_digest(o),"assignments":assignments,"cast":by_role}
        with self.assertRaises(PermissionError):studio.action(self.ad,i,body)
        with self.assertRaises(PermissionError):studio.action(self.b,i,body)
        v=studio.action(self.a,i,body)["story_voice"]
        self.assertEqual(v["status"],"AWAITING_APPROVAL")
        req={"action":"approve_voice_contract","binding_sha256":v["contract"]["binding_sha256"],"confirm_cast":True}
        with self.assertRaises(ValueError):studio.action(self.a,i,req)
        v=studio.action(self.a,i,{**req,"confirm_elevenlabs_text_only":True})["story_voice"]
        self.assertEqual(v["status"],"APPROVED_FOR_PRIVATE_AUDITION")
        self.assertFalse(v["generation_allowed"])
        self.assertNotIn("story_voice",studio.order_view(self.ad,i))
        o=engine.load(i,row["engine_token"]);o["plan"]["pages"][0]["text"]="Шинэ батлагдаагүй өгүүлбэр."
        engine.save(o)
        self.assertEqual(studio.order_view(self.a,i)["story_voice"]["status"],"STALE")
        with self.assertRaises(ValueError):studio.action(self.a,i,{**req,"confirm_elevenlabs_text_only":True})
