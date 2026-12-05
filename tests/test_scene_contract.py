"""W02 expected-scene data and isolated storage; no image recognition or inference."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import character_qa
import config
import engine
import providers
import scene_contract as sc
import studio
from test_exec06 import Base
from test_own_story import TEXTS

FIXTURE = json.loads((Path(__file__).resolve().parents[1] /
                      'samples/scene_contract_paper_bird_v1.json').read_text(encoding='utf-8'))


def validate(contract):
    return sc.validate(contract, plan_sha256=engine.story_digest({'plan': FIXTURE['plan']}),
                       revision=0, page_count=12)


class ExpectedScenes(unittest.TestCase):
    def test_valid_synthetic_scenario_and_exact_existing_manuscript(self):
        self.assertEqual([p['text'] for p in FIXTURE['plan']['pages']], TEXTS)
        self.assertEqual(engine.validate_plan(FIXTURE['plan']), FIXTURE['plan'])
        self.assertEqual(validate(FIXTURE['contract']), FIXTURE['contract'])
        pages = FIXTURE['contract']['pages']
        for number in (7, 8, 12):
            self.assertIn('cast_mother', pages[number - 1]['required_ids'])
        self.assertIn('object_tape', pages[6]['required_ids'])
        self.assertIn('object_tape', pages[7]['required_ids'])
        self.assertEqual([pages[i]['scene']['state']['object_paper_bird'] for i in (3, 7, 8)],
                         ['torn', 'repaired', 'blue_wings'])
        for number in (10, 11):
            self.assertIn('object_live_bird', pages[number - 1]['forbidden_ids'])
        self.assertFalse(sc.LIVE_MULTI_CAST_ENABLED)

    def invalid(self, mutate):
        contract = copy.deepcopy(FIXTURE['contract'])
        mutate(contract)
        with self.assertRaises(ValueError):
            validate(contract)

    def test_duplicate_missing_unknown_and_extra_cast_references(self):
        mutations = [
            lambda c: c['cast'].append(copy.deepcopy(c['cast'][0])),
            lambda c: c['places'].append(copy.deepcopy(c['places'][0])),
            lambda c: c['objects'].append(copy.deepcopy(c['objects'][0])),
            lambda c: c['cast'].pop(),
            lambda c: c['pages'][6]['required_ids'].append('object_unknown'),
            lambda c: c['pages'][6]['required_ids'].append('object_tape'),
            lambda c: c['pages'][6]['scene']['cast_ids'].remove('cast_mother'),
            lambda c: c['pages'][7]['scene']['cast_ids'].remove('cast_mother'),
            lambda c: c['pages'][11]['scene']['cast_ids'].remove('cast_mother'),
            lambda c: c['pages'][6]['scene']['object_ids'].remove('object_tape'),
            lambda c: c['pages'][7]['scene']['object_ids'].remove('object_tape'),
            lambda c: c['pages'][0]['scene']['cast_ids'].append('cast_mother'),
            lambda c: c['pages'][0]['scene'].update(place_id='place_unknown'),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.invalid(mutation)

    def test_forbidden_bird_wrong_page_and_state_continuity(self):
        mutations = [
            lambda c: c['pages'][9]['scene']['object_ids'].append('object_live_bird'),
            lambda c: c['pages'][10]['scene']['object_ids'].append('object_live_bird'),
            lambda c: c['pages'][6].update(page_id='cover'),
            lambda c: c['pages'][6].update(page_id='page08'),
            lambda c: c['pages'][6].update(current_page=True),
            lambda c: c['pages'][6].update(current_page=13),
            lambda c: c['pages'][8]['scene']['state'].update(object_paper_bird='torn'),
            lambda c: c['pages'][8]['scene']['state'].update(object_paper_bird='unknown'),
            lambda c: c['pages'][8]['scene']['state'].pop('object_tape'),
            lambda c: c['pages'][7]['allowed_changes'].clear(),
            lambda c: c['objects'][0]['allowed_changes'].clear(),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.invalid(mutation)

    def test_stale_binding_and_bounded_malformed_data(self):
        mutations = [lambda c: c.update(plan_sha256='0' * 64),
                     lambda c: c.update(revision=1), lambda c: c.update(revision=False),
                     lambda c: c.update(version=2), lambda c: c.update(version=True),
                     lambda c: c.update(instructions='not a contract field'),
                     lambda c: c['pages'].pop(), lambda c: c['cast'][0].update(fictional=False),
                     lambda c: c['pages'][0]['scene'].update(action='x' * 241),
                     lambda c: c['pages'][0]['scene'].update(action='x\n'),
                     lambda c: c.update(pages=[{}] * 100000)]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.invalid(mutation)
        for raw in (None, [], 'text', {'x': object()}, {'x': float('nan')}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate(raw)


class DraftStorage(Base):
    def setUp(self):
        super().setUp()
        ch = studio.child_add(self.a, {'nickname': 'Наран', 'age': 4, 'fictional': True,
            'consent': True, 'questionnaire': {'age_months': 48, 'profile_mode': 'description',
            'guardian': True, 'local_processing_consent': True, 'pages': 13, 'hair_color': 'brown'}})
        self.order = studio.order_add(self.a, {'child_id': ch['id'], 'topic_id': 'SEED-FEELINGS-01',
            'idea': 0, 'idempotency': 'w02-synthetic-contract', 'mode': 'DEMO_FIXTURE',
            'own_story': {'title': FIXTURE['plan']['title'], 'texts': TEXTS[:],
                          'cover_scene': '', 'scenes': [], 'rights_confirmed': True}})
        self.i = self.order['id']
        self.row = studio.get_order(self.a, self.i)
        o = self.load()
        # Synthetic stored review checkpoint, not a production approval or visual PASS.
        engine.put(o, 'page07', providers.fixture_art('master', 0), persist=False)
        o['state'] = 'BOOK_REVIEW'
        # A synthetic cloud-mode checkpoint at 20/20; no live provider is enabled.
        o['mode'] = 'FREE_CF_BOOK'
        o['models'] = list(config.model_identity(o['mode']))
        o['approval'] = {'fixture_only': True, 'plan_sha256': engine.story_digest(o)}
        o['story_approval_sha256'] = engine.story_digest(o)
        o['quality'] = {'visual_status': 'NOT_REVIEWED'}
        o['review_digest'] = character_qa.review_digest(o)
        engine.save(o)
        with engine.db() as c:
            for n in range(20):
                c.execute('INSERT INTO usage(order_id,kind,created) VALUES (?,?,?)', (self.i, 'image', n))
        self.request = {'action': 'save_scene_contract', 'revision': o['revision'],
                        'story_sha256': engine.story_digest(o), 'contract_revision': 0,
                        'contract': copy.deepcopy(FIXTURE['contract'])}
        self.request['contract']['revision'] = o['revision']
        self.snapshot = self.unchanged()

    def load(self):
        return engine.load(self.i, self.row['engine_token'])

    def unchanged(self):
        with engine.db() as c:
            raw = c.execute('SELECT data FROM orders WHERE id=?', (self.i,)).fetchone()['data']
            usage = [tuple(r) for r in c.execute('SELECT * FROM usage')]
        files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in engine.root(self.load()).iterdir() if p.is_file()}
        return raw, usage, files

    def repair_body(self):
        o = self.load()
        return {'action': 'draft_scene_repair', 'revision': o['revision'],
                'story_sha256': engine.story_digest(o), 'review_digest': o['review_digest'],
                'contract_revision': 1, 'page_id': 'page07', 'target_ids': ['cast_mother', 'object_tape'],
                'repair_revision': 0,
                'reason': 'Операторын туршилтын ажиглалт; эх зурагт хийсэн автомат дүгнэлт биш.',
                'observation': 'OPERATOR_OBSERVED_ISSUE'}

    def test_durable_draft_at_cap_no_provider_reservation_or_asset_changes(self):
        with patch.object(engine, 'provider') as provider, patch.object(engine, 'reserve') as reserve, \
                patch.object(engine, 'capacity') as capacity, patch.object(studio.pipe, 'repair') as repair:
            result = studio.action(self.ad, self.i, self.request)
            self.assertEqual(result['scene_contract']['contract']['status'], 'DRAFT')
            self.assertEqual(result['scene_contract']['reviews'], {})
            result = studio.action(self.ad, self.i, self.repair_body())
            draft = result['scene_contract']['reviews']['page07']
            self.assertEqual(draft['observation'], 'OPERATOR_OBSERVED_ISSUE')
            self.assertEqual(draft['pixel_validation'], 'UNKNOWN')
            self.assertFalse(draft['preview']['inference_authorized'])
            self.assertTrue(draft['current'])
            for fn in (provider, reserve, capacity, repair):
                fn.assert_not_called()
        self.assertEqual(self.unchanged(), self.snapshot, 'engine JSON, usage and all file bytes untouched')
        with self.assertRaises(ValueError):
            studio.action(self.ad, self.i, self.repair_body())  # stale concurrent repair edit
        studio.init()
        self.assertEqual(studio.order_view(self.ad, self.i)['scene_contract']['reviews']['page07'], draft)

    def test_access_revision_digest_and_contract_cas(self):
        for user in (self.a, self.b):
            with self.assertRaises(PermissionError):
                studio.action(user, self.i, self.request)
        studio.action(self.ad, self.i, self.request)
        for changes in ({'revision': 999}, {'story_sha256': '0' * 64}, {'contract_revision': False}):
            with self.subTest(save_changes=changes), self.assertRaises(ValueError):
                studio.action(self.ad, self.i, self.request | changes)
        for changes in ({'revision': 999}, {'revision': False}, {'story_sha256': '0' * 64},
                        {'contract_revision': 0}, {'review_digest': 'old'}, {'page_id': 'cover'},
                        {'page_id': 'page13'}, {'target_ids': ['cast_unknown']},
                        {'observation': 'PASS'}, {'reason': ''}, {'repair_revision': True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                studio.action(self.ad, self.i, self.repair_body() | changes)
        with self.assertRaises(ValueError):
            studio.action(self.ad, self.i, self.request)  # concurrent editor loses CAS
        proposed = copy.deepcopy(self.request)
        proposed['contract_revision'] = 1
        proposed['contract']['status'] = 'APPROVED'
        with self.assertRaises(ValueError):
            studio.action(self.ad, self.i, proposed)
        self.assertEqual(self.unchanged(), self.snapshot)

    def test_stale_contract_and_changed_review_metadata_fail_closed(self):
        studio.action(self.ad, self.i, self.request)
        studio.action(self.ad, self.i, self.repair_body())
        proposed = copy.deepcopy(self.request)
        proposed['contract_revision'] = 1
        studio.action(self.ad, self.i, proposed)
        self.assertFalse(studio.order_view(self.ad, self.i)['scene_contract']['reviews']['page07']['current'])
        o = self.load()
        o['plan']['pages'][0]['scene'] = 'Different current scene'
        engine.save(o)
        self.assertEqual(studio.order_view(self.ad, self.i)['scene_contract']['binding_status'], 'STALE')
        body = self.repair_body() | {'contract_revision': 2}
        with self.assertRaises(ValueError):
            studio.action(self.ad, self.i, body)

    def test_legacy_validation_serialization_digest_and_143_gate_untouched(self):
        before = self.unchanged()
        o = self.load()
        expected = hashlib.sha256(json.dumps(o['plan'], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(engine.story_digest(o), expected)
        self.assertIsNone(studio.order_view(self.a, self.i)['scene_contract'])
        studio.init()
        self.assertEqual(self.unchanged(), before)
        import strict_character
        self.assertEqual(len(character_qa.page_keys(12)) * len(strict_character.CHECKS), 143)

    def test_asset_metadata_digest_changed_without_review_refresh_is_stale(self):
        studio.action(self.ad, self.i, self.request)
        studio.action(self.ad, self.i, self.repair_body())
        o = self.load()
        o['assets']['page07']['reference_sha256'] = ['0' * 64]
        engine.save(o)
        self.assertFalse(studio.order_view(self.ad, self.i)['scene_contract']['reviews']['page07']['current'])
        with self.assertRaises(ValueError):
            studio.action(self.ad, self.i, self.repair_body() | {'repair_revision': 1})

    def test_drafts_cascade_on_owner_order_deletion(self):
        studio.action(self.ad, self.i, self.request)
        studio.action(self.ad, self.i, self.repair_body())
        studio.action(self.a, self.i, {'action': 'delete'})
        with studio.db() as c:
            for table in ('scene_contract_drafts', 'scene_repair_drafts'):
                self.assertEqual(c.execute(f'SELECT count(*) FROM {table}').fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
