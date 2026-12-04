"""Synthetic supporting-cast gate, scene use and attempt accounting (no live provider)."""
import copy
import unittest
from unittest.mock import patch
import cast_policy, config, engine, fixture_visual, knowledge, studio
from test_exec06 import Base

class CastPolicy(Base):
    def body(self, companion, **changes):
        q={'age_months':48,'profile_mode':'description','guardian':True,
           'local_processing_consent':True,'pages':13,'hair_color':'black',
           'interest':'art','companion':companion}
        q.update(changes)
        return {'nickname':'Наран','age':q['age_months']//12,'fictional':True,'consent':True,'questionnaire':q}
    def order_for(self,child,mode='DEMO_FIXTURE',user=None):
        return studio.order_add(user or self.a,{'child_id':child['id'],'topic_id':'SEED-FEELINGS-01',
            'idea':0,'idempotency':'cast-proof-001122','mode':mode,'confirm_api_calls':True,'external_consent':True})
    def test_invalid_cast_and_privacy_gate(self):
        valid={'kind':'general','role':'cat','nickname':'Мий','look':''}
        for raw in ([valid,valid],{'kind':'general','role':'unknown'}, {**valid,'nickname':'a@b.com'},
                    {**valid,'nickname':'12345678'}, {**valid,'look':'black_hair'},
                    {**valid,'photo':'not allowed'}, {'kind':'personalized','role':'cat','nickname':'Мий','look':'black_hair'}):
            with self.subTest(raw=raw),self.assertRaises(ValueError):studio.child_add(self.a,self.body(raw))
        for changes in ({'pages':10},{'profile_mode':'photo'}):
            with self.assertRaises(ValueError):studio.child_add(self.a,self.body(valid,**changes))
        self.assertFalse(studio.child_view(self.a,studio.child_add(self.a,self.body(None))['id'])['questionnaire']['answers'].get('companion'))
    def test_personalized_saved_but_no_order_or_external_draft(self):
        raw={'kind':'personalized','role':'mother','nickname':'Сар','look':'brown_hair'}
        child=studio.child_add(self.a,self.body(raw))
        self.assertEqual(studio.child_view(self.a,child['id'])['questionnaire']['answers']['companion'],raw)
        with self.assertRaises(PermissionError):studio.child_view(self.b,child['id'])
        with patch.object(config,'ready',return_value=True),patch.object(engine,'capacity') as cap,patch.object(studio.live_drafts,'generate') as generate:
            for mode in ('DEMO_FIXTURE','FREE_CF_BOOK','FREE_CLOUD_TEMPLATE','LOCAL_FLUX','LOCAL_QWEN'):
                with self.assertRaisesRegex(ValueError,'Хувьчилсан'):self.order_for(child,mode)
            with self.assertRaisesRegex(ValueError,'Хувьчилсан'):
                studio.make_draft(self.a,child,{'topic_id':'SEED-FEELINGS-01','external_consent':True,'confirm_api_calls':True})
            cap.assert_not_called();generate.assert_not_called()
        self.assertEqual(studio.orders(self.a),[])
    def test_general_cast_story_scene_and_fixture_image(self):
        raw={'kind':'general','role':'cat','nickname':'Мий','look':''}
        child=studio.child_add(self.a,self.body(raw));o=self.order_for(child)
        self.assertEqual(o['companion'],raw)
        self.assertEqual(o['budget']['nominal_image_tasks'],18)
        self.assertEqual(o['budget']['image_attempts_reserved'],0)
        self.assertEqual(o['budget']['provider_cost_usd'],0)
        self.assertIsNone(o['budget']['additional_character_price_mnt'])
        self.assertFalse(o['budget']['commercial_price_verified'])
        pages=o['plan']['pages'];self.assertIn('Мий',pages[10]['text']);self.assertIn('CAST_PILOT_CAT',pages[10]['scene'])
        self.assertNotIn('Мий',pages[10]['scene'])
        self.assertEqual(sum('CAST_PILOT_' in p['scene'] for p in pages),1)
        plan=knowledge.plan('Наран',4,'SEED-FEELINGS-01',0,'art',12)
        self.assertEqual(pages[:10],plan['pages'][:10]);self.assertEqual(pages[11],plan['pages'][11]);self.assertEqual(o['plan']['cover_scene'],plan['cover_scene'])
        before=fixture_visual.art(plan['pages'][10]['scene'],studio.pipe.STYLES)
        after=fixture_visual.art(pages[10]['scene'],studio.pipe.STYLES)
        self.assertNotEqual(before,after)
        with patch.object(config,'ready',return_value=True),patch.object(engine,'capacity') as cap:
            for mode in ('FREE_CF_BOOK','FREE_CLOUD_TEMPLATE','LOCAL_FLUX','LOCAL_QWEN'):
                with self.assertRaisesRegex(ValueError,'fixture'):self.order_for(child,mode)
            cap.assert_not_called()
        with self.assertRaises(PermissionError):studio.order_view(self.b,o['id'])
        studio.init();self.assertEqual(studio.order_view(self.a,o['id'])['companion'],raw)
    def test_budget_attempts_from_durable_reservations_not_successes(self):
        c=studio.child_add(self.a,self.body(None));o=self.order_for(c)
        row=studio.get_order(self.a,o['id']);raw=engine.load(o['id'],row['engine_token']);raw['mode']='FREE_CF_BOOK'
        with engine.db() as db:
            db.execute('INSERT INTO usage(order_id,kind,created) VALUES (?,?,?)',(o['id'],'image',0))
            db.execute('INSERT INTO usage(order_id,kind,created) VALUES (?,?,?)',(o['id'],'image',1))
            db.execute('INSERT INTO usage(order_id,kind,created) VALUES (?,?,?)',(o['id'],'text',2))
        raw['cost_attempts']={'image':0,'text':0}
        budget=cast_policy.budget(raw,revision_available=True)
        self.assertEqual((budget['image_attempts_reserved'],budget['text_attempts_reserved']),(2,1))
        self.assertEqual(budget['image_attempt_cap_remaining'],config.MAX_ORDER_IMAGES-2)
        self.assertEqual(budget['character_revision_extra_tasks'],2)
        self.assertIsNone(budget['provider_cost_usd']);self.assertFalse(budget['quota_guaranteed'])

if __name__=='__main__':unittest.main()
