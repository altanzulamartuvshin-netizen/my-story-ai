"""Real SHA binding plus deterministic advisory comparison; NOT a vision PASS."""
import copy
import json
from pathlib import Path
import unittest

import continuity_store as store
import product_quality as q
import visual_continuity as vc
import providers


class NaranContinuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=q.source();text=q.story_review.manuscript()
        cls.plan={'title':text['title'],'cover_scene':'Хавтасны мөчийг батална.',
                  'pages':[{'text':p['text'],'scene':cls.source['contract']['pages'][i]['scene']['action']} for i,p in enumerate(text['pages'])]}
        cls.registry=store.seed(cls.plan,cls.source['contract'])
        cls.cases=json.loads(Path('samples/w08_naran_regression.json').read_bytes())['cases']

    def test_original_fifteen_assets_and_six_requested_regression_pages_bound(self):
        self.assertEqual(len(self.source['manifest']['images']),15)
        for key in self.source['manifest']['images']:
            with self.subTest(asset=key):self.assertTrue(q.image_bytes(key,self.source))
        self.assertEqual({r['page_id'] for r in self.cases},{'page01','page02','page09','page10','page11','cover'})
        for case in self.cases:
            with self.subTest(page=case['page_id']):
                self.assertEqual(self.source['manifest']['images'][case['page_id']]['sha256'],case['image_sha256'])
                out=vc.compare_observations(self.registry,case['page_id'],case['image_sha256'],[case])
                result=next(r for r in out if r['entity_id']==case['entity_id'] and r['feature']==case['feature'])
                self.assertEqual(result['status'],case['expected_status']);self.assertEqual(result['identity'],'UNKNOWN')
                if case['expected_status']=='MISMATCH':self.assertEqual(result['source'],'AI_ADVISORY_ONLY')

    def test_all_scenes_exclude_forbidden_alive_state_and_keep_unapproved_references_pending(self):
        catalog={k:{'sha256':v['sha256'],'verified':True,'provenance_hold':k=='cover'} for k,v in self.source['manifest']['images'].items()}
        compiled=vc.compile_inputs(self.registry,self.plan,{},catalog,providers.reference_capability('FREE_CF_BOOK'))
        for key,packet in compiled['inputs'].items():
            with self.subTest(page=key):
                self.assertFalse(packet['ready']);self.assertFalse(packet['generation_authorized'])
                self.assertNotIn('alive',packet['prompt']);self.assertNotIn('object_live_bird',[e['entity_id'] for e in packet['page']['entities']])
                self.assertEqual(packet['identity'],'UNKNOWN')
        self.assertEqual(vc.approval_status(next(e for e in self.registry['entities'] if e['entity_id']=='cast_mother'),{},catalog),'PENDING')
        self.assertEqual(vc.approval_status(next(e for e in self.registry['entities'] if e['entity_id']=='place_workroom'),{},catalog),'PENDING')
        self.assertIn('COVER_STORY_MOMENT_PENDING',compiled['inputs']['cover']['blockers'])
        # The forbidden registry entry still exists for validation; it is never a positive input.
        self.assertEqual(next(e for e in self.registry['entities'] if e['entity_id']=='object_live_bird')['initial_state'],'alive')

    def test_torn_repaired_blue_sequence_and_no_cover_timeline_rewind(self):
        expected={'page01':'folding','page04':'torn','page07':'torn','page08':'repaired','page09':'blue_wings','page10':'blue_wings','page11':'blue_wings'}
        for page in self.registry['pages']:
            if page['page_id'] in expected:self.assertEqual(page['object_states']['object_paper_bird'],expected[page['page_id']])
        self.assertEqual(vc.continuity_checks(self.registry),[])
        changed=copy.deepcopy(self.registry);changed['pages'][9]['object_states']['object_paper_bird']='folding'
        self.assertTrue(vc.continuity_checks(changed))


if __name__=='__main__':unittest.main()
