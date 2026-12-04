"""Regression tests for observed Mongolian draft failures, no live calls."""
import copy
import unittest
import config, engine, knowledge, live_drafts, story_language, studio
from unittest.mock import patch
import test_extended_cloud as extended


def plan():
    return knowledge.plan('БААТАР',3,'RECON-HELP',0,interior_pages=12)


class Language(unittest.TestCase):
    def test_valid_plan_is_not_claimed_semantically_verified(self):
        self.assertEqual(story_language.inspect(plan()),[])
        self.assertIsNone(story_language.require(plan()))

    def test_observed_real_smoke_failures(self):
        p=plan()
        bad=['БААТАР өнгөний сэтгэлгээг сурахыг хүсэв.',
             'БААТАР сэтгэлээ гуталтай дүрсэлж байна.',
             'Тэд зургуудыг гэртээ хаяж явлаа.',
             'БААТАР дүүдээ дуудах, хамт зурна.']
        for i,t in enumerate(bad):p['pages'][i]['text']=t
        self.assertIn('OBSERVED_SMOKE_ERROR',story_language.inspect(p))
        with self.assertRaises(story_language.EditorialHold):story_language.require(p)

    def test_distinct_but_repetitive_pages(self):
        p=plan()
        for i in range(5):p['pages'][i]['text']=f'БААТАР нэгэн шинэ зураг {i} зурлаа.'
        self.assertIn('REPETITIVE_PHRASING',story_language.inspect(p))

    def test_mixed_language_and_duplicate(self):
        p=plan();p['pages'][0]['text']='БААТАР happy байлаа.';p['pages'][1]['text']=p['pages'][0]['text']
        self.assertTrue({'NON_MONGOLIAN_TEXT','DUPLICATE_TEXT'}<=set(story_language.inspect(p)))

    def test_localized_name_is_not_mistaken_for_foreign_text(self):
        p=knowledge.plan('Ari',3,'RECON-HELP',0,interior_pages=12)
        self.assertEqual(story_language.inspect(p,hero='Ari'),[])

    def test_speech_bubble_rejected(self):
        p=plan();p['pages'][0]['props']=['speech bubble']
        self.assertIn('UNWANTED_TEXT_PROP',story_language.inspect(p))

    def test_approved_digest_does_not_bypass_language_gate(self):
        p=plan();p['pages'][1]['text']='БААТАР сэтгэлээ гуталтай дүрсэлжээ.'
        order={'mode':'FREE_CF_BOOK','plan':p,'profile':{'nickname':'БААТАР'}}
        order['story_approval_sha256']=engine.story_digest(order)
        self.assertFalse(engine.story_ready(order))
        order['mode']='DEMO_FIXTURE';self.assertTrue(engine.story_ready(order))


class BeforeImage(unittest.TestCase):
    setUp=extended.ExtendedCloud.setUp
    tearDown=extended.ExtendedCloud.tearDown
    draft=extended.ExtendedCloud.draft
    order=extended.ExtendedCloud.order
    remote=extended.ExtendedCloud.remote
    extended_child=extended.ExtendedCloud.extended_child

    def test_bad_cached_story_cannot_create_order(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            d=self.draft()
            import json
            with studio.db() as c:
                plans=json.loads(c.execute('SELECT plans FROM live_drafts WHERE id=?',(d['draft_id'],)).fetchone()[0])
                plans[0]['pages'][0]['text']='БААТАР сэтгэлээ гуталтай дүрсэлжээ.'
                c.execute('UPDATE live_drafts SET plans=? WHERE id=?',(json.dumps(plans),d['draft_id']))
            with self.assertRaises(story_language.EditorialHold):self.order()
            self.assertEqual(len(self.calls),1)
            with engine.db() as c:self.assertEqual(c.execute("SELECT COUNT(*) FROM usage WHERE kind='image'").fetchone()[0],0)

    def test_worker_rechecks_mutated_story_before_images(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            o,_=self.order();i=o['id'];studio.queue(self.user,i,'styles',{'confirm_api_calls':True})
            r=studio.get_order(self.user,i);raw=engine.load(i,r['engine_token']);raw['plan']['pages'][0]['text']='БААТАР сэтгэлээ гуталтай дүрсэлжээ.';engine.save(raw)
            self.assertTrue(studio.work_one());self.assertEqual(studio.order_view(self.user,i)['job']['state'],'FAILED');self.assertEqual(len(self.calls),1)
            with engine.db() as c:self.assertEqual(c.execute("SELECT COUNT(*) FROM usage WHERE kind='image'").fetchone()[0],0)

if __name__=='__main__':unittest.main()
