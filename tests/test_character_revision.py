"""Offline candidate revision tests. No AI provider, real children or payments."""
import copy
from unittest.mock import patch
import character_revision as revisions
import config, engine, studio
from test_exec06 import Base

class CharacterRevision(Base):
    def candidate(self):
        child=studio.child_add(self.a,{'nickname':'Наран','age':4,'fictional':True,'consent':True,
            'questionnaire':{'age_months':48,'profile_mode':'description','guardian':True,
                             'local_processing_consent':True,'pages':13,'hair_color':'black',
                             'hair_style':'curly','outfit_style':'green'}})
        order=studio.order_add(self.a,{'child_id':child['id'],'topic_id':'SEED-FEELINGS-01',
                               'idea':0,'idempotency':'revision-proof-0001'})
        return self.step(self.step(order,'styles'),'style:B')
    def raw(self,o):
        return engine.load(o['id'],studio.get_order(self.a,o['id'])['engine_token'])
    def request(self,o,changes=None,**overrides):
        return studio.action(self.a,o['id'],{'action':'request_character_revision',
            'revision':o['revision'],'master_sha256':o['character_revision']['master_sha256'],
            'changes':changes if changes is not None else {'hair_color':'brown','outfit_style':'blue'},**overrides})
    def approve(self,o,**overrides):
        info=o['character_revision']
        return studio.action(self.a,o['id'],{'action':'approve','approve':True,'revision':o['revision'],
            'character_choice':info['active'],'master_sha256':info['master_sha256'],
            'angle_sha256':info['angle_sha256'],**overrides})
    def test_revision_lineage_limit_restore_and_approval(self):
        o=self.candidate();old=self.raw(o);oid=o['id'];self.assertTrue(o['character_revision']['available'])
        initial={k:engine.asset(old,k).read_bytes() for k in revisions.KEYS}
        for changes in ({},{'hair_color':'black'},{'hair_color':'free text'},{'age':5}):
            with self.assertRaises(ValueError):self.request(o,changes)
        with self.assertRaises(PermissionError):studio.action(self.b,oid,{'action':'request_character_revision'})
        with self.assertRaises(ValueError):self.request(o,revision=0)
        o=self.request(o);self.assertEqual(o['state'],'CHARACTER_REVISION_PENDING');self.assertEqual(o['revision'],2)
        self.assertFalse(o['character_revision']['available']);self.assertEqual(o['character_revision']['archived'],{'original':['master','angle']})
        pending=self.raw(o);self.assertEqual(pending['plan'],old['plan']);self.assertEqual(pending['style_lock'],old['style_lock'])
        self.assertEqual(pending['profile']['appearance']['hair_color'],'brown');self.assertEqual(pending['profile']['appearance']['hair_style'],'curly')
        self.assertIn('blue sweater and dark trousers',revisions.prompt(pending,'Watercolor'))
        self.assertNotIn('Наран',revisions.prompt(pending,'Watercolor'))
        with self.assertRaises(ValueError):self.approve(o)
        with self.assertRaises(ValueError):studio.queue(self.a,oid,'build',{})
        o=self.step(o,'style:B');new=self.raw(o)
        self.assertEqual(new['assets']['master']['reference_sha256'],[old['assets']['master']['sha256']])
        self.assertEqual(new['assets']['angle']['reference_sha256'],[new['assets']['master']['sha256']])
        for k in revisions.KEYS:
            self.assertNotEqual(new['assets'][k]['file'],old['assets'][k]['file'])
            self.assertEqual(engine.asset(revisions.archived_order(new,'original'),k).read_bytes(),initial[k])
        with self.assertRaises(ValueError):self.request(o,{'eye_color':'green'})
        o=studio.action(self.a,oid,{'action':'restore_character_original','revision':2,'restore':True})
        restored=self.raw(o);self.assertEqual(o['revision'],2);self.assertEqual(o['character_revision']['active'],'original')
        self.assertFalse(o['character_revision']['can_restore']);self.assertEqual(restored['profile'],old['profile'])
        for k in revisions.KEYS:
            self.assertEqual(engine.asset(restored,k).read_bytes(),initial[k])
            self.assertEqual(engine.asset(revisions.archived_order(restored,'revised'),k).read_bytes(),engine.asset(new,k).read_bytes())
        with self.assertRaises(ValueError):self.approve(o,character_choice='revised')
        o=self.approve(o);self.assertEqual(o['state'],'APPROVED')
        with self.assertRaises(ValueError):self.request(o,{'eye_color':'green'})
        with self.assertRaises(ValueError):studio.action(self.a,oid,{'action':'restore_character_original','revision':2,'restore':True})
    def test_pending_restore_survives_restart_without_generation(self):
        o=self.candidate();before=self.raw(o);o=self.request(o);studio.init()
        o=studio.order_view(self.a,o['id']);self.assertEqual(o['state'],'CHARACTER_REVISION_PENDING')
        with patch.object(studio.pipe,'provider',side_effect=AssertionError('no generation allowed')):
            o=studio.action(self.a,o['id'],{'action':'restore_character_original','revision':2,'restore':True})
        self.assertEqual(self.raw(o)['assets']['master'],before['assets']['master'])
        self.assertFalse(o['character_revision']['available'])
    def test_live_confirmation_and_capacity_before_mutation(self):
        o=self.candidate();raw=self.raw(o);raw['mode']='FREE_CF_BOOK';old=copy.deepcopy(raw)
        row={'payment_state':'UNPAID'};body={'revision':1,'master_sha256':raw['assets']['master']['sha256'],'changes':{'hair_color':'brown'}}
        with patch.object(config,'ready',return_value=True),patch.object(engine,'capacity') as cap:
            with self.assertRaises(ValueError):revisions.stage(raw,row,body,engine.asset)
            cap.assert_not_called();self.assertEqual(raw,old)
            cap.side_effect=ValueError('no free capacity')
            with self.assertRaises(ValueError):revisions.stage(raw,row,{**body,'confirm_api_calls':True},engine.asset)
            cap.assert_called_once_with(raw,15);self.assertEqual(raw,old)
    def test_approved_and_legacy_orders_never_revised(self):
        o=self.candidate();raw=self.raw(o)
        for changes in ({'state':'APPROVED'},{'synthetic_only':False},{'strict_character':True},{'reference_kind':None},{'revision':2}):
            self.assertFalse(revisions.available({**raw,**changes},{'payment_state':'UNPAID'}))
        self.assertFalse(revisions.available(raw,{'payment_state':'PAID'}))
        o=self.approve(o)
        self.assertFalse(o['character_revision']['available'])
