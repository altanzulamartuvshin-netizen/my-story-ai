import copy
import unittest

import knowledge
import live_drafts
import story_language
import story_privacy


class GeneratedPrivacyTests(unittest.TestCase):
    def test_mongolian_number_variants_and_unicode(self):
        for value in ['утас 9911 2233', 'утас ９９１１-２２３３', 'АБ 12345678', '９９１１\u200b２２３３', 'a@example.test', 'www.example.test']:
            with self.subTest(value=value):
                self.assertTrue(story_privacy.inspect(value))
        self.assertIn('MN_REGISTRATION', story_privacy.inspect('Регистр АБ 12345678'))
        self.assertEqual(story_privacy.inspect('Гурван найз 12 од олов.'), [])
        self.assertEqual(story_privacy.inspect('Page 1, red coat at 5 o’clock'), [])

    def test_generated_scene_metadata_guard_and_stable_codes(self):
        plan = knowledge.plan('БААТАР', 3, 'RECON-HELP', 0, interior_pages=12)
        plan['pages'][0]['scene'] = 'Call 9911 2233 for details'
        self.assertIn('CONTACT_NUMBER', story_language.inspect(plan))
        with self.assertRaises(story_language.EditorialHold) as err:
            story_language.require(plan)
        self.assertNotIn('9911', str(err.exception))

    def test_bad_shapes_fail_closed(self):
        for plan in [None, {'pages': 12}, {'pages': [None]*12}]:
            self.assertTrue(story_language.inspect(plan))

    def test_all_draft_surfaces_and_both_page_counts(self):
        for count in (9, 12):
            raw = {'ideas': [knowledge.plan('БААТАР', 3, 'RECON-HELP', i, interior_pages=count)|{'summary': f'Өөр адал явдал {i}'} for i in range(3)]}
            if count == 12:
                for i, idea in enumerate(raw['ideas']):
                    for page in idea['pages']: page['props'] = [('colored pencils','watering can','toy blocks')[i]]
            # Existing fixture scenes are generic English; validate the baseline before mutation.
            live_drafts.validate(raw, interior_pages=count)
            for key in ('summary', 'cover_scene'):
                bad = copy.deepcopy(raw)
                bad['ideas'][0][key] += ' 9911-2233'
                with self.assertRaises(story_language.EditorialHold):
                    live_drafts.validate(bad, interior_pages=count)
