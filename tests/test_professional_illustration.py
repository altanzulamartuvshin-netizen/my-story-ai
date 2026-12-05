"""Software contracts; synthetic labels are discarded and never human evidence."""
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
from PIL import Image

import config,studio,providers
import illustration_quality as iq
import illustration_store as store
import reference_sheets as sheets
import visual_continuity as vc
import test_visual_continuity as prior
import test_product_quality as fixtures


class ProfessionalCore(unittest.TestCase):
    def setUp(self):
        self.plan,self.registry,_,_=prior.other_story();self.board=iq.seed(self.plan,self.registry)
        for p in self.board['pages']:
            for body in p['anatomy']:body.update(body_plan='quadruped',counts={'legs':4})
            p['emotion']={'feeling':'focused','expression':'attentive fox face','gaze':'at the copper lantern','gesture':'carefully carry the lantern'}
            p['composition'].update(shot='WIDE',camera='low three quarter',positions={'cast_main':'left beside the stone bench'},focal_action='Carry the lit lantern across the courtyard.',visual_focus=['cast_main'])

    def test_other_story_nonhuman_and_camera_do_not_invent_missing_limbs(self):
        iq.validate(self.board,self.plan,self.registry)
        self.assertEqual(iq.anatomy_count(4,2,'PARTIAL',source='OPERATOR_REVIEW',confirmed=True),'UNKNOWN')
        self.assertEqual(iq.anatomy_count(4,0,'OCCLUDED',source='OPERATOR_REVIEW',confirmed=True),'UNKNOWN')
        self.assertEqual(iq.anatomy_count(4,5,'VISIBLE',source='USER_OBSERVATION',confirmed=False),'UNKNOWN')
        self.assertEqual(iq.anatomy_count(4,5,'VISIBLE',source='AI_ADVISORY_ONLY',confirmed=True),'UNKNOWN')
        self.assertEqual(iq.anatomy_count(4,5,'PARTIAL',source='OPERATOR_REVIEW',confirmed=True),'FAIL')
        self.assertEqual(iq.anatomy_count(4,3,'VISIBLE',source='OPERATOR_REVIEW',confirmed=True),'FAIL')

    def test_independent_checks_presence_is_not_interaction_and_all_automatic_unknown(self):
        p=self.board['pages'][1];ids=iq.checks(p)
        payload={'labels':{k:{f:'UNKNOWN' for f in v} for k,v in ids.items()},'note':'SYNTHETIC_NOT_HUMAN'}
        payload['labels']['anatomy']['cast_main:extra_limbs']='ISSUE'
        result=iq.review_outcome(iq.validate_review(payload,p))
        self.assertEqual(result['operator']['anatomy'],'FAIL');self.assertEqual(result['quality'],'FAIL')
        self.assertEqual(result['operator']['interaction'],'UNKNOWN')
        self.assertTrue(all(v=='UNKNOWN' for v in result['automatic'].values()));self.assertFalse(result['release_authorized'])
        payload['labels']['anatomy']['cast_main:extra_limbs']='OCCLUDED'
        self.assertEqual(iq.review_outcome(payload)['quality'],'UNKNOWN')

    def test_multiple_characters_all_anatomy_and_actions_required(self):
        extra=copy.deepcopy(self.registry['entities'][0]);extra.update(entity_id='cast_helper',primary=False,label='Clockwork owl')
        self.registry['entities'].append(extra)
        for s in [self.registry['cover'],*self.registry['pages']]:s['present_ids'].append('cast_helper')
        board=iq.seed(self.plan,self.registry)
        self.assertEqual(len(board['pages'][0]['anatomy']),2)
        self.assertEqual(len(iq.checks(board['pages'][0])['anatomy']),12)
        board['pages'][0]['anatomy'].pop()
        with self.assertRaises(ValueError):iq.validate(board,self.plan,self.registry)

    def test_storyboard_approval_is_intent_and_emotion_composition_directions_enter_prompt(self):
        p=self.board['pages'][1];packet=iq.input_for_page(p,{},vc.digest(self.board))
        self.assertIn('STORYBOARD_APPROVAL_PENDING',packet['blockers'])
        self.assertIn('attentive fox face',packet['prompt_clause']);self.assertIn('low three quarter',packet['prompt_clause'])
        self.assertIn('Presence alone does not satisfy',packet['prompt_clause'])
        self.assertIn('no isolated portrait',packet['prompt_clause'])
        self.assertFalse(packet['image_improvement_proven']);self.assertFalse(packet['generation_authorized'])


class SheetContracts(unittest.TestCase):
    def panel(self,key='master',size=(1024,1024),focus=None):
        return {'entity_ids':['cast_main'],'asset_key':key,'source_sha256':'a'*64,'source_size':list(size),
                'crop':[0,0,*size],'focus_box':focus,'approval_scope':'OPERATOR_APPROVED_REFERENCE'}

    def test_capacity_preserves_every_panel_and_missing_sources_block(self):
        panels=[self.panel('ref_'+str(i)) for i in range(9)]
        plan=sheets.plan(panels,['cast_mother'])
        self.assertEqual(plan['slot_count'],5);self.assertEqual(sum(len(s['panels']) for s in plan['sheets']),9)
        self.assertIn('REFERENCE_CAPACITY_EXCEEDED',plan['blockers']);self.assertIn('MISSING_APPROVED_REFERENCE:cast_mother',plan['blockers'])
        self.assertEqual(plan['semantic_legibility'],'UNKNOWN_PENDING_EXACT_511_HUMAN_REVIEW')

    def test_tiny_details_extreme_aspect_and_upscale_cannot_claim_legible(self):
        for panel in (self.panel(focus=[0,0,20,20]),self.panel(size=(8192,64)),self.panel(size=(64,64))):
            with self.subTest(panel=panel):self.assertTrue(sheets.plan([panel],[])['blockers'])
        bad=self.panel();bad['approval_scope']='PENDING'
        with self.assertRaises(ValueError):sheets.plan([bad],[])

    def test_sheet_source_crop_layout_and_actual_wire_bytes_are_bound(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'source.png';im=Image.new('RGB',(1024,1024),'blue');im.putpixel((33,44),(255,0,0));im.save(source)
            panel=self.panel();panel['source_sha256']=sheets.sha(source.read_bytes());panel['crop']=[0,0,900,900]
            spec=sheets.plan([panel],[])['sheets'][0]
            manifest=sheets.render(spec,lambda _:source.read_bytes(),Path(folder)/'cache')
            wire=Path(folder)/'cache'/manifest['wire_file'];full=Path(folder)/'cache'/manifest['file']
            self.assertEqual(sheets.sha(providers.reference_png(full)),manifest['provider_wire_sha256'])
            with Image.open(wire) as image:self.assertEqual(image.size,(511,511))
            self.assertEqual(manifest['panels'][0]['crop'],[0,0,900,900]);self.assertTrue(manifest['panels'][0]['crop_png_sha256'])
            self.assertEqual(manifest['kind'],'OFFLINE_DERIVED_REFERENCE_SHEET_NOT_NEW_AI_ART')
            with self.assertRaises(ValueError):sheets.render(spec,lambda _:b'changed source',Path(folder)/'other')
            full.write_bytes(b'changed cache')
            with self.assertRaises(ValueError):sheets.render(spec,lambda _:source.read_bytes(),Path(folder)/'cache')


class ProfessionalStorage(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.ProductQuality();self.fixture.setUp();self.admin=self.fixture.admin
    def tearDown(self):self.fixture.tearDown()
    def view(self):
        with studio.db() as c:return store.view(c,self.admin,'naran-w05')
    def write(self,body):
        with studio.db() as c:return store.update(c,self.admin,'naran-w05',body,4)
    def rows(self):
        with studio.db() as c:return {t:[tuple(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY page_id')] for t in ('quality_page_reviews','quality_story_reviews')}

    def test_thirteen_storyboards_partial_approved_sheet_and_source_blindness(self):
        value=self.view();self.assertEqual(len(value['pages']),13)
        self.assertTrue(all(p['review']['source_comparison'] is None for p in value['pages'].values()))
        self.assertTrue(all(not p['input']['ready'] for p in value['pages'].values()))
        ref=value['pages']['page07']['input']['reference_plan']
        self.assertIn('cast_mother',ref['required_missing_entity_ids'])
        self.assertEqual(ref['slot_count'],1)
        self.assertEqual({p['asset_key'] for p in ref['sheets'][0]['panels']},{'master','angle'})
        self.assertTrue(all(p['approval_scope']=='HISTORICAL_OWNER_APPROVED_MASTER_ANGLE' for p in ref['sheets'][0]['panels']))

    def test_page10_user_report_automatic_unknown_confirmed_critical_fail_and_preserved_legacy(self):
        legacy=self.fixture.body('page12');legacy['labels']={k:('CONSISTENT' if len(k)==64 else 'UNKNOWN') for k in legacy['labels']};self.fixture.save(legacy)
        before=self.rows();value=self.view();page=value['pages']['page10'];payload=copy.deepcopy(page['review']['payload'])
        payload['labels']['anatomy']['cast_child:extra_limbs']='ISSUE';payload['note']='SYNTHETIC_TEST_NOT_HUMAN'
        body={'action':'save_review','binding_sha256':value['binding_sha256'],'page_id':'page10','version':0,'review_binding':page['review']['binding_sha256'],'payload':payload}
        result=self.write(body);review=result['pages']['page10']['review']
        self.assertEqual(review['result']['quality'],'FAIL');self.assertEqual(review['result']['automatic']['anatomy'],'UNKNOWN')
        self.assertTrue(any(r['feature']=='extra_limbs' and r['source']=='USER_OBSERVATION' and r['confirmation']=='NOT_OPERATOR_CONFIRMED' for r in review['source_comparison']))
        self.assertEqual(self.rows(),before)
        draft=self.write({'action':'repair','binding_sha256':value['binding_sha256'],'page_id':'page10','review_digest':review['review_digest'],'region':[.1,.6,.9,.99]})
        self.assertEqual(draft['status'],'DRAFT');self.assertFalse(draft['generation_authorized']);self.assertEqual(len(draft['preserve_other_asset_sha256']),14)
        self.assertNotIn(payload['note'],json.dumps(draft))
        with self.assertRaises(ValueError):self.write(body)

    def test_storyboard_save_reload_cas_and_review_becomes_stale(self):
        value=self.view();body={'action':'save_storyboard','binding_sha256':value['binding_sha256'],'version':0,'storyboard':value['storyboard']}
        result=self.write(body);self.assertEqual(result['version'],1)
        self.assertEqual(self.view()['storyboard'],value['storyboard'])
        with self.assertRaises(ValueError):self.write(body)
        page=result['pages']['page01'];self.write({'action':'save_review','binding_sha256':result['binding_sha256'],'page_id':'page01','version':0,'review_binding':page['review']['binding_sha256'],'payload':page['review']['payload']})
        board=copy.deepcopy(result['storyboard']);board['pages'][1]['composition']['camera']='higher three quarter'
        result=self.write(body|{'version':1,'storyboard':board})
        self.assertEqual(result['pages']['page01']['review']['status'],'STALE')

    def test_admin_only_and_exact_sheet_binding_required(self):
        with studio.db() as c:
            with self.assertRaises(PermissionError):store.view(c,self.fixture.customer,'naran-w05')
            with self.assertRaises(PermissionError):store.update(c,self.fixture.customer,'naran-w05',{},1)
        value=self.view();sid=next(iter(value['sheet_reviews']));info=value['sheet_reviews'][sid]
        body={'action':'review_sheet','binding_sha256':value['binding_sha256'],'sheet_id':sid,'sheet_binding':info['binding_sha256'],'version':0,'decision':'READABLE'}
        with self.assertRaises(ValueError):self.write(body)
        result=self.write(body|{'decision':'UNKNOWN'})
        self.assertEqual(result['sheet_reviews'][sid]['decision'],'UNKNOWN')
        result=self.write(body|{'decision':'UNREADABLE','version':1})
        self.assertTrue(any(b.startswith('BLOCKED_511_UNREADABLE') for b in result['pages']['page01']['input']['blockers']))
        with self.assertRaises(ValueError):self.write(body|{'confirm_exact_511':True})

    def test_user_claim_and_ai_advisory_and_prior_operator_are_not_merged(self):
        value=self.view();page=value['pages']['page10']
        value=self.write({'action':'save_review','binding_sha256':value['binding_sha256'],'page_id':'page10','version':0,'review_binding':page['review']['binding_sha256'],'payload':page['review']['payload']})
        sources={r['source'] for r in value['pages']['page10']['review']['source_comparison']}
        self.assertEqual(sources,{'USER_OBSERVATION','AI_ADVISORY_ONLY'})
        self.assertEqual(value['pages']['page10']['review']['previous_operator_review']['source'],'PERSISTED_W07_OPERATOR_REVIEW')
        self.assertEqual(value['pages']['page10']['review']['result']['quality'],'UNKNOWN')


class ProfessionalPipeline(unittest.TestCase):
    def test_confirmed_fail_and_unreviewed_quality_block_additional_release_gate(self):
        page={'input':{'blockers':[]},'review':{'result':{'quality':'FAIL'},'current':True,'payload':{'labels':{}}}}
        value={'storyboard_approval':'APPROVED_DECLARATION','pages':{'page10':page},'sheet_reviews':{}}
        with tempfile.TemporaryDirectory() as folder,patch.object(config,'DATA',Path(folder)),patch.object(store,'enrolled',return_value=True),patch.object(store,'view',return_value=value):
            studio.init()
            with self.assertRaisesRegex(ValueError,'quality FAIL'):store.require_quality_for_release({'id':'a'*32})
            page['review']['result']['quality']='UNKNOWN';page['review']['current']=False
            with self.assertRaisesRegex(ValueError,'UNKNOWN/PENDING'):store.require_quality_for_release({'id':'a'*32})
    def test_explicit_synthetic_trial_uses_sheet_mapping_and_exact_wire_bytes(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(config,'DATA',Path(folder)):
            studio.init();raw=io.BytesIO();Image.new('RGB',(1024,1024),'green').save(raw,'PNG')
            panel=SheetContracts().panel();panel['source_sha256']=sheets.sha(raw.getvalue())
            spec=sheets.plan([panel],[])['sheets'][0];manifest=sheets.render(spec,lambda _:raw.getvalue(),config.DATA/'w09-reference-sheets')
            packet={'ready_for_authorized_trial':True,'professional_input_sha256':'f'*64,'reference_plan':{'slot_count':1,'sheets':[manifest]},'prompt_clause':'EMOTION focused; COMPOSITION wide courtyard'}
            page={'input':packet,'review':{'result':{'quality':'UNKNOWN'}}}
            order={'id':'a'*32,'assets':{},'professional_trial_authorization':{'owner_approval_sha256':'e'*64,'input_sha256_by_page':{'page01':'f'*64}}}
            old={'prompt':'Preserve child. REFERENCE_ORDER: old mapping','references':[{'asset_key':'master'}]}
            with patch.object(store,'view',return_value={'pages':{'page01':page}}):
                result=store.pipeline(order,{'page01':old})['page01']
            self.assertIn('REFERENCE_SHEETS',result['prompt']);self.assertNotIn('old mapping',result['prompt'])
            self.assertIn('wide courtyard',result['prompt'])
            paths=store.transport_paths(result);self.assertEqual(len(paths),1)
            self.assertEqual(sheets.sha(providers.reference_png(paths[0])),manifest['provider_wire_sha256'])
    def test_new_policy_missing_w08_or_w09_blocks_before_provider_or_reservation(self):
        order={'id':'a'*32,'illustration_policy':iq.POLICY,'assets':{}}
        with tempfile.TemporaryDirectory() as folder,patch.object(config,'DATA',Path(folder)):
            studio.init()
            import studio_pipeline as pipe
            provider=Mock()
            with patch.object(pipe.engine,'save') as save,self.assertRaises(ValueError):pipe.produce(order,'page10',provider,[],'bypass')
            provider.edit.assert_not_called();save.assert_not_called()
    def test_original_143_criteria_and_new_no_implicit_trial_authorization(self):
        import strict_character,character_qa
        self.assertEqual(len(character_qa.page_keys(12))*len(strict_character.CHECKS),143)
        page={'input':{'ready_for_authorized_trial':True,'professional_input_sha256':'f'*64},'review':{'result':{'quality':'UNKNOWN'}}}
        with patch.object(store,'view',return_value={'pages':{'page01':page}}),tempfile.TemporaryDirectory() as folder,patch.object(config,'DATA',Path(folder)):
            studio.init()
            with self.assertRaisesRegex(ValueError,'authorization NOT PROVIDED'):store.pipeline({'id':'a'*32},{'page01':{}})


if __name__=='__main__':unittest.main()
