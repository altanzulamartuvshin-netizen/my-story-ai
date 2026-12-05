"""Story context and category isolation. Submitted labels are synthetic unit data."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import studio,product_quality as q,story_review
import test_product_quality as fixtures


class StoryReview(unittest.TestCase):
    def setUp(self):self.f=fixtures.ProductQuality();self.f.setUp()
    def tearDown(self):self.f.tearDown()
    def page(self,key='page12'):return next(p for p in self.f.view()['pages'] if p['page_id']==key)
    def legacy(self):
        body=self.f.body('page12');page=self.page();body['labels']={r['id']:'CONSISTENT' if r['kind']=='CHARACTER' else 'UNKNOWN' for r in page['cases']}
        self.f.save(body)
    def row(self):
        with studio.db() as c:
            row=c.execute("SELECT * FROM quality_page_reviews WHERE page_id='page12'").fetchone()
            return tuple(row) if row else None
    def story_body(self,key='page12'):
        page=self.page(key);info=page['story_review']
        return {'page_id':key,'version':info['version'],'binding_sha256':info['binding_sha256'],
            'checks':dict(info['checks']),'signals':{r['id']:'UNKNOWN' for r in page['cases'] if r['kind']=='SIGNAL'},
            'overall':'UNKNOWN','note':'SYNTHETIC_UNIT_NOT_HUMAN'}
    def save_story(self,body):
        with studio.db() as c:return story_review.save(c,self.f.admin,body,3)

    def test_exact_original_words_neighbors_requirements_and_unapproved_mother(self):
        context=self.page('page07')['story_review']['context']
        self.assertEqual(context['current']['text'],'Ээж нь наалддаг тууз авчрав.')
        self.assertEqual(context['previous']['page_id'],'page06');self.assertEqual(context['next']['page_id'],'page08')
        self.assertEqual({r['id'] for r in context['required_objects']},{'object_paper_bird','object_tape'})
        self.assertNotIn('object_live_bird',{r['id'] for r in context['required_objects']})
        self.assertEqual(context['supporting_references'][0]['message'],'Лавлах дүр батлагдаагүй')
        self.assertEqual(context['supporting_references'][0]['approved_images'],[])
        self.assertEqual(self.page('cover')['story_review']['context']['next']['page_id'],'page01')
        self.assertIsNone(self.page()['story_review']['context']['next'])

    def test_view_and_additive_migration_preserve_legacy_four_row_exactly(self):
        self.legacy();before=self.row()
        for _ in range(2):
            page=self.page();self.assertEqual(page['character_review_status'],'REVIEWED')
            self.assertTrue(all(r['human_label']=='CONSISTENT' for r in page['cases'] if r['kind']=='CHARACTER'))
            self.assertIsNone(page['comparison']['automatic']);self.assertFalse(page['story_review']['current'])
        with studio.db() as c:c.executescript((q.ROOT/'migrations/008_story_quality_review.sql').read_text())
        self.assertEqual(self.row(),before)

    def test_story_save_reload_does_not_touch_character_row(self):
        self.legacy();before=self.row();body=self.story_body();body['checks']['action']='MISMATCH';body['overall']='ISSUE'
        value=self.save_story(body);self.assertEqual(self.row(),before)
        page=next(p for p in value['pages'] if p['page_id']=='page12')
        self.assertTrue(page['story_review']['current']);self.assertEqual(page['story_review']['checks']['action'],'MISMATCH')
        self.assertIsNotNone(page['story_review']['comparison']);self.assertEqual(self.row(),before)
        with self.assertRaises(ValueError):self.save_story(body)

    def test_story_only_never_invents_character_ratings(self):
        self.save_story(self.story_body('page07'));page=self.page('page07')
        self.assertTrue(all(r['status']=='PENDING' for r in page['cases'] if r['kind']=='CHARACTER'))
        self.assertIsNone(page['comparison']['character'])
        with studio.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM quality_page_reviews').fetchone()[0],0)

    def test_character_only_save_does_not_rate_signals_or_story(self):
        page=self.page('page07');body={'page_id':'page07','scope':'CHARACTER','version':page['version'],
            'binding_sha256':page['binding_sha256'],'labels':{r['id']:'CONSISTENT' for r in page['cases'] if r['kind']=='CHARACTER'},'note':'SYNTHETIC_UNIT'}
        self.f.save(body);page=self.page('page07')
        self.assertTrue(all(r['status']=='PENDING' for r in page['cases'] if r['kind']=='SIGNAL'))
        self.assertFalse(page['story_review']['current']);self.assertIsNone(page['comparison']['automatic'])

    def test_story_source_failure_leaves_saved_character_ratings_current(self):
        self.legacy();before=self.row();broken=self.f.root/'broken.json';broken.write_bytes(b'{}')
        with patch.object(story_review,'MANUSCRIPT',broken):
            page=self.page();self.assertEqual(page['character_review_status'],'REVIEWED');self.assertEqual(page['story_review']['status'],'BLOCKED')
        self.assertEqual(self.row(),before)

    def test_story_customer_invalid_checks_and_stale_pixel_are_rejected(self):
        body=self.story_body()
        with studio.db() as c,self.assertRaises(PermissionError):story_review.save(c,self.f.customer,body,2)
        for change in ({'checks':{}},{'binding_sha256':'0'*64},{'version':False},{'overall':'PASS'}):
            with self.subTest(change=change),self.assertRaises(ValueError):self.save_story(body|change)
        with patch.object(q,'image_bytes',side_effect=ValueError('changed image')):
            with self.assertRaises(ValueError):self.save_story(body)

    def test_combined_digest_makes_work_draft_stale_after_story_edit(self):
        self.legacy();body=self.story_body();body['overall']='ISSUE';self.save_story(body);page=self.page()
        with studio.db() as c:draft=q.draft(c,self.f.admin,{'page_id':'page12','review_digest':page['review_digest']},4)
        self.assertFalse(draft['generation_authorized']);old=page['review_digest'];self.save_story(self.story_body()|{'note':'SYNTHETIC revised'})
        with studio.db() as c,self.assertRaises(ValueError):q.draft(c,self.f.admin,{'page_id':'page12','review_digest':old},5)
