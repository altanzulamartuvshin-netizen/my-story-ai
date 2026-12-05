"""Six named Naran regressions use bound operator evidence, never invented vision."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import character_qa
import engine
import studio
import scene_contract
import test_scene_contract as w02

ROOT = Path(__file__).resolve().parents[1]
KNOWN = {
    'page07': ['required_ids:cast_mother', 'required_ids:object_tape'],
    'page08': ['required_ids:cast_mother', 'action'],
    'page09': ['state:object_paper_bird'],
    'page10': ['forbidden_ids:object_live_bird'],
    'page11': ['forbidden_ids:object_live_bird'],
    'page12': ['required_ids:cast_mother'],
}


class Quality(unittest.TestCase):
    def setUp(self):
        self.fixture = w02.DraftStorage();self.fixture.setUp()
        self.i = self.fixture.i;self.admin = self.fixture.ad
        o = self.fixture.load()
        for key in ['master', 'angle'] + list(KNOWN):o['assets'][key] = dict(o['assets']['page07'])
        o['approval'] = {'fixture_only': True, 'revision': o['revision'],
            'master_sha256': o['assets']['master']['sha256'], 'angle_sha256': o['assets']['angle']['sha256'],
            'plan_sha256': engine.story_digest(o)}
        o['review_digest'] = character_qa.review_digest(o);engine.save(o)
        self.snapshot = self.fixture.unchanged()
        studio.action(self.admin, self.i, self.fixture.request)

    def tearDown(self):self.fixture.tearDown()

    def body(self, page='page07', **extra):
        o = self.fixture.load()
        return {'action': 'run_offline_visual_qa', 'page_id': page, 'revision': o['revision'],
            'story_sha256': engine.story_digest(o), 'review_digest': o['review_digest'],
            'contract_revision': 1, 'qa_revision': 0} | extra

    def run_report(self, page='page07'):
        return studio.action(self.admin, self.i, self.body(page))['offline_visual_qa'][page]

    def check_known(self, page):
        report = self.run_report(page)
        self.assertEqual(report['automatic_status'], 'UNKNOWN')
        self.assertTrue(all(row['automatic_status'] == 'UNKNOWN' for row in report['checks']))
        self.assertEqual(report['reference_status'], 'VERIFIED_SHA256_ONLY')
        checks = {row['check_id']: 'UNKNOWN' for row in report['checks']}
        for key in KNOWN[page]:checks[key] = 'UNKNOWN' if page == 'page09' else 'MISMATCH'
        value = studio.action(self.admin, self.i, self.body(page, action='save_offline_visual_review',
            qa_revision=report['qa_revision'], binding_sha256=report['binding_sha256'], checks=checks,
            note='Тестийн синтетик зурагт холбосон операторын жишээ; жинхэнэ Нарангийн зургийг таньсан дүн биш.'))
        saved = value['offline_visual_qa'][page]
        self.assertEqual(saved['operator_status'], 'UNKNOWN' if page == 'page09' else 'OPERATOR_OBSERVED_ISSUE')
        self.assertEqual(saved['automatic_status'], 'UNKNOWN')
        self.assertEqual(self.fixture.unchanged(), self.snapshot)

    def test_naran_07_missing_mother_and_tape(self):self.check_known('page07')
    def test_naran_08_mother_absent_from_joint_repair(self):self.check_known('page08')
    def test_naran_09_unclear_blue_wings_remain_unknown(self):self.check_known('page09')
    def test_naran_10_live_bird_instead_of_paper(self):self.check_known('page10')
    def test_naran_11_live_bird_instead_of_paper(self):self.check_known('page11')
    def test_naran_12_missing_mother_in_gratitude(self):self.check_known('page12')

    def test_known_checkpoint_is_not_new_pixel_evidence(self):
        checkpoint = json.loads((ROOT / 'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json').read_text(encoding='utf-8'))
        self.assertEqual(checkpoint['image_attempts'], checkpoint['image_attempt_limit'])
        self.assertEqual(checkpoint['image_attempt_limit'], 20)
        self.assertEqual(set(KNOWN), {key for key, value in checkpoint['visual_findings'].items() if value.startswith('FAIL:')})
        for key in KNOWN:self.assertNotEqual(self.fixture.load()['assets'][key]['sha256'], checkpoint['assets'][key]['sha256'])

    def test_admin_notes_excluded_from_customer_detail_list_and_action(self):
        self.check_known('page07')
        studio.action(self.admin, self.i, self.fixture.repair_body())
        for value in (studio.order_view(self.fixture.a, self.i), studio.orders(self.fixture.a)[0]):
            self.assertNotIn('scene_contract', value)
            self.assertNotIn('offline_visual_qa', value)
            self.assertNotIn('admin_note', json.dumps(value))
        with self.assertRaises(PermissionError):studio.action(self.fixture.a, self.i, self.body())
        with self.assertRaises(PermissionError):studio.order_view(self.fixture.b, self.i)

    def test_cas_and_stale_asset_reference_contract_fail_closed(self):
        report = self.run_report()
        checks = {row['check_id']: 'UNKNOWN' for row in report['checks']}
        request = self.body(action='save_offline_visual_review', qa_revision=1,
                            binding_sha256=report['binding_sha256'], checks=checks, note='')
        for changes in ({'revision': 99}, {'story_sha256': '0' * 64}, {'qa_revision': 0},
                        {'contract_revision': 0}, {'binding_sha256': '0' * 64},
                        {'checks': {'fabricated': 'MATCH'}}, {'review_digest': 'old'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                studio.action(self.admin, self.i, request | changes)
        o = self.fixture.load();o['assets']['master']['reference_sha256'] = ['changed'];engine.save(o)
        self.assertFalse(studio.order_view(self.admin, self.i)['offline_visual_qa']['page07']['current'])
        with self.assertRaises(ValueError):studio.action(self.admin, self.i, request)

    def test_pixels_do_not_become_semantic_pass_even_at_20_of_20(self):
        with patch.object(engine, 'provider') as provider, patch.object(engine, 'reserve') as reserve, \
             patch.object(engine, 'capacity') as capacity, patch.object(studio.pipe, 'repair') as repair:
            report = self.run_report()
            self.assertTrue(report['technical']['exact_reference_reuse'])
            self.assertEqual(report['technical']['status'], 'ISSUE')
            self.assertEqual(report['automatic_status'], 'UNKNOWN')
            self.assertEqual(report['operator_status'], 'NOT_REVIEWED')
            for mocked in (provider, reserve, capacity, repair):mocked.assert_not_called()
        self.assertEqual(self.fixture.unchanged(), self.snapshot)

    def test_seed_uses_current_plan_without_mutation_and_requires_admin(self):
        with studio.db() as c:c.execute('DELETE FROM scene_contract_drafts WHERE order_id=?', (self.i,))
        body = self.body(action='create_scene_contract', contract_revision=0)
        with self.assertRaises(PermissionError):studio.action(self.fixture.a, self.i, body)
        result = studio.action(self.admin, self.i, body)
        draft = result['scene_contract']['contract']
        self.assertEqual(draft, scene_contract.seed(self.fixture.load(), result['story_sha256']))
        self.assertEqual(draft['status'], 'DRAFT')
        self.assertEqual(self.fixture.unchanged(), self.snapshot)
        with self.assertRaises(ValueError):studio.action(self.admin, self.i, body)

    def test_contract_edit_marks_cached_pixel_report_stale(self):
        report=self.run_report()
        request=copy.deepcopy(self.fixture.request);request['contract_revision']=1
        request['contract']['pages'][6]['scene']['action']='Ээж туузыг авчирч өгнө.'
        studio.action(self.admin,self.i,request)
        self.assertFalse(studio.order_view(self.admin,self.i)['offline_visual_qa']['page07']['current'])
        with self.assertRaises(ValueError):studio.action(self.admin,self.i,self.body(qa_revision=report['qa_revision']))
        self.assertEqual(self.fixture.unchanged(),self.snapshot)

    def test_unverified_reference_cannot_be_attested_as_character_match(self):
        order=self.fixture.load();order['approval']['master_sha256']='0'*64
        order['review_digest']=character_qa.review_digest(order);engine.save(order)
        report=self.run_report();self.assertEqual(report['reference_status'],'UNKNOWN')
        checks={row['check_id']:'UNKNOWN' for row in report['checks']};checks['character']='MATCH'
        with self.assertRaises(ValueError):
            studio.action(self.admin,self.i,self.body(action='save_offline_visual_review',qa_revision=1,
                binding_sha256=report['binding_sha256'],checks=checks,note=''))

    def test_actual_asset_bytes_are_verified_before_reporting(self):
        path=engine.asset(self.fixture.load(),'page07');original=path.read_bytes()
        try:
            path.write_bytes(b'corrupted synthetic test image')
            with self.assertRaises(ValueError):self.run_report()
            self.assertEqual(studio.order_view(self.admin,self.i)['offline_visual_qa'],{})
        finally:path.write_bytes(original)
        self.assertEqual(self.fixture.unchanged(),self.snapshot)

    def test_complete_operator_matches_are_never_automatic_pixel_pass(self):
        report=self.run_report();checks={row['check_id']:'MATCH' for row in report['checks']}
        result=studio.action(self.admin,self.i,self.body(action='save_offline_visual_review',qa_revision=1,
            binding_sha256=report['binding_sha256'],checks=checks,note='Тестийн бүрэн бөглөсөн ажиглалт.'))
        self.assertEqual(result['offline_visual_qa']['page07']['operator_status'],'OPERATOR_REVIEWED')
        self.assertEqual(result['offline_visual_qa']['page07']['automatic_status'],'UNKNOWN')
        self.assertEqual(result['state'],'BOOK_REVIEW')
        self.assertEqual(self.fixture.unchanged(),self.snapshot)

    def test_visual_reports_cascade_on_order_deletion(self):
        self.run_report()
        studio.action(self.fixture.a,self.i,{'action':'delete'})
        with studio.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM offline_visual_qa').fetchone()[0],0)
