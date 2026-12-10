import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from puzzle_library.story_contract import normalize_idea, validate_story, selected_idea
from puzzle_library.ollama_story import request_for, generate_story

IDEA = {'age': 5, 'gender': 'girl', 'temperament': 'curious',
        'interest': 'animals', 'setting': 'forest', 'lesson': 'Helping friends',
        'characters': {'main': [{'id': 'hero', 'name': 'Hero'}],
                       'support': [{'id': 'friend', 'name': 'Friend'}]}}


def manuscript():
    return {'title': '\u041d\u0430\u0440\u0430\u043d', 'cover_prompt': 'Two fictional characters in a forest',
            'cover_characters': ['hero', 'friend'],
            'pages': [{'page_id': f'page{i:02}', 'text_mn': '\u041d\u0430\u0440\u0430\u043d \u043d\u0430\u0439\u0437\u0442\u0430\u0439\u0433\u0430\u0430 \u044f\u0432\u043b\u0430\u0430.',
                       'image_prompt': 'A forest scene', 'characters': ['hero', 'friend'],
                       'setting': 'forest', 'objects': ['leaf']} for i in range(1, 13)]}


class StoryContractTests(unittest.TestCase):
    def setUp(self):
        self.idea = normalize_idea(IDEA)

    def test_13_pages_and_two_cast(self):
        self.assertEqual(len(validate_story(manuscript(), self.idea)['pages']), 12)

    def test_age_and_temperament_independent_of_gender(self):
        a = normalize_idea(IDEA)
        b = normalize_idea(dict(IDEA, gender='boy'))
        self.assertEqual(a['reading_rule'], b['reading_rule'])
        self.assertEqual(a['temperament'], b['temperament'])
        self.assertNotEqual(a['reading_rule'], normalize_idea(dict(IDEA, age=9))['reading_rule'])

    def test_no_invalid_profile_or_cast(self):
        for change in ({'age': True}, {'age': 11}, {'gender': 'invalid'},
                       {'temperament': 'invalid'}, {'characters': {'main': [], 'support': []}},
                       {'characters': {'main': [{'id': 'hero', 'name': 'Hero'}],
                                       'support': [{'id': 'hero', 'name': 'Other'}]}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                normalize_idea(dict(IDEA, **change))

    def test_raw_personal_data_not_forwarded(self):
        self.assertNotIn('photo', normalize_idea(dict(IDEA, photo='private-data')))
        self.assertNotIn('name', self.idea['characters']['main'][0])

    def test_bad_page_order_path_and_count(self):
        for page_id in ('../escape', 'page02', 'page13'):
            story = manuscript(); story['pages'][0]['page_id'] = page_id
            with self.assertRaises(ValueError): validate_story(story, self.idea)
        story = manuscript(); story['pages'].pop()
        with self.assertRaises(ValueError): validate_story(story, self.idea)

    def test_unknown_duplicate_and_missing_cast(self):
        for ids in (['unknown'], ['hero', 'hero'], []):
            story = manuscript(); story['pages'][0]['characters'] = ids
            with self.assertRaises(ValueError): validate_story(story, self.idea)
        story = manuscript(); story['cover_characters'] = ['unknown']
        with self.assertRaises(ValueError): validate_story(story, self.idea)

    def test_wrong_language_and_long_text(self):
        for text in ('English only', '\u0410'*1000, ''):
            story = manuscript(); story['pages'][0]['text_mn'] = text
            with self.assertRaises(ValueError): validate_story(story, self.idea)

    def test_all_cast_used(self):
        story = manuscript(); story['cover_characters'] = ['hero']
        for p in story['pages']: p['characters'] = ['hero']
        with self.assertRaises(ValueError): validate_story(story, self.idea)

    def test_rejects_unexpected_schema(self):
        story = manuscript(); story['pages'][0]['approved'] = True
        with self.assertRaises(ValueError): validate_story(story, self.idea)

    def test_three_on_one_page_holds(self):
        idea = copy.deepcopy(IDEA)
        idea['characters']['support'].append({'id': 'third', 'name': 'Third'})
        story = manuscript(); story['pages'][0]['characters'].append('third')
        with self.assertRaises(ValueError): validate_story(story, normalize_idea(idea))

    def test_cast_intake_must_be_fictional_and_match(self):
        intake = {'schema_version': 1, 'stage': 'STORY_IDEA_SELECTED_NOT_STORY_APPROVED',
                  'approval': {'guardian_selected': True, 'story_approved': False},
                  'selected_idea': copy.deepcopy(IDEA),
                  'cast': {'mode': 'synthetic_only', 'production_enabled': False,
                           'characters': [{'draft_id': 'hero', 'narrative_role': 'main', 'reference_mode': 'fictional_description'},
                                          {'draft_id': 'friend', 'narrative_role': 'support', 'reference_mode': 'fictional_description'}]}}
        self.assertEqual(selected_idea(intake), IDEA)
        intake['cast']['characters'][0]['reference_mode'] = 'authorized_individual_photo'
        with self.assertRaises(ValueError): selected_idea(intake)
        intake['cast']['characters'][0]['reference_mode'] = 'fictional_description'
        intake['cast']['characters'][0]['draft_id'] = 'other'
        with self.assertRaises(ValueError): selected_idea(intake)

    def test_request_has_exact_schema_and_independent_personality(self):
        profile, messages, schema = request_for(IDEA)
        self.assertEqual(json.loads(messages[1]['content']), profile)
        self.assertEqual(profile['temperament'], 'curious')
        self.assertEqual(schema['properties']['pages']['minItems'], 12)
        self.assertEqual(schema['properties']['pages']['maxItems'], 12)
        self.assertIn('never infer personality', messages[0]['content'])

    def test_unapproved_model_and_intake_block_before_runtime(self):
        with self.assertRaises(SystemExit) as err: generate_story(IDEA, model='unknown')
        self.assertEqual(json.loads(err.exception.code)['status'], 'BLOCKED')
        with self.assertRaises(SystemExit) as err: generate_story({})
        self.assertEqual(json.loads(err.exception.code)['reason'], 'INVALID_STORY_INTAKE')

    def test_pipeline_default_blocks_before_output_or_inference(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / 'output'
            r = subprocess.run([sys.executable, '-m', 'puzzle_library.pipeline', '--intake',
                                str(Path(d) / 'missing.json'), '--output', str(output)],
                               cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(json.loads(r.stdout)['reason'], 'USE_APPROVED_STUDIO_IMAGE_WORKFLOW')
            self.assertFalse(output.exists())

    def test_pipeline_rejects_stale_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / 'output'; output.mkdir()
            old = output / 'cover.png'; old.write_bytes(b'previous approved asset')
            r = subprocess.run([sys.executable, '-m', 'puzzle_library.pipeline', '--skip-comfy', '--intake',
                                str(Path(d) / 'missing.json'), '--output', str(output)],
                               cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(json.loads(r.stdout)['reason'], 'INVALID_OR_STALE_INTAKE')
            self.assertEqual(old.read_bytes(), b'previous approved asset')


if __name__ == '__main__':
    unittest.main()
