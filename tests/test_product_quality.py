"""Real receipt import; all submitted labels here are synthetic software tests."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import config,engine,studio,product_quality as q


class ProductQuality(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.data=patch.object(config,'DATA',self.root/'data');self.data.start();studio.init()
        self.admin={'id':studio.create_user('quality_admin','synthetic-password-admin','admin'),'role':'admin'}
        self.customer={'id':studio.create_user('quality_customer','synthetic-password-customer'),'role':'customer'}
        self.forbidden=[patch.object(engine,k,side_effect=AssertionError('No inference or reservation')) for k in ('provider','reserve','capacity')]
        self.forbidden+=[patch.object(studio.pipe,'repair',side_effect=AssertionError('No active repair'))]
        self.mocks=[p.start() for p in self.forbidden]
        with studio.db() as c:self.initial=q.import_reviews(c,self.admin,1)
    def tearDown(self):
        for mock in self.mocks:mock.assert_not_called()
        for p in reversed(self.forbidden):p.stop()
        self.data.stop();self.tmp.cleanup()
    def view(self):
        with studio.db() as c:return q.view(c,self.admin)
    def body(self,key='page10'):
        page=next(p for p in self.view()['pages'] if p['page_id']==key)
        return {'page_id':key,'version':page['version'],'binding_sha256':page['binding_sha256'],
            'labels':{r['id']:'UNKNOWN' for r in page['cases']},'scene_verdict':'UNKNOWN','note':'SYNTHETIC_TEST_NOT_HUMAN'}
    def save(self,body):
        with studio.db() as c:return q.save_review(c,self.admin,body,2)

    def test_lossless_idempotent_58_import_and_blind_api(self):
        value=self.initial;cases=[r for p in value['pages'] for r in p['cases']]
        self.assertEqual(len(cases),58);self.assertEqual(len({r['id'] for r in cases}),58)
        self.assertEqual(sum(r['kind']=='SIGNAL' for r in cases),6);self.assertEqual(sum(r['kind']=='CHARACTER' for r in cases),52)
        self.assertEqual(value['pending'],58);self.assertTrue(all(p['comparison'] is None for p in value['pages']))
        self.assertTrue(all(r['human_label']=='UNKNOWN' and r['status']=='PENDING' for r in cases))
        with studio.db() as c:
            self.assertEqual(q.import_reviews(c,self.admin,3),value)
            self.assertEqual(c.execute('SELECT count(*) FROM quality_work_drafts').fetchone()[0],8)
            self.assertEqual(c.execute('SELECT count(*) FROM orders').fetchone()[0],0)
        self.assertNotIn('cosine_to_approved_references',json.dumps(value))

    def test_save_restore_compare_after_save_and_cas(self):
        body=self.body();body['note']='SYNTHETIC_TEST <script>never executed</script>'
        value=self.save(body);p=next(x for x in value['pages'] if x['page_id']=='page10')
        self.assertEqual(p['version'],1);self.assertIsNotNone(p['comparison']);self.assertEqual(p['note'],body['note'])
        self.assertEqual(p['comparison']['identity'],'UNKNOWN');self.assertEqual(p['review_status'],'REVIEWED')
        self.assertTrue(all(x['comparison'] is None for x in value['pages'] if x['page_id']!='page10'))
        studio.init();self.assertEqual(self.view(),value)
        with self.assertRaises(ValueError):self.save(body)
        for changes in ({'binding_sha256':'0'*64},{'version':False},{'labels':{}},{'scene_verdict':'PASS'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):self.save(self.body()|changes)

    def test_changed_real_image_marks_review_stale_and_denies_draft(self):
        self.save(self.body());copies=self.root/'images';shutil.copytree(q.IMAGES,copies)
        with patch.object(q,'IMAGES',copies):
            (copies/'page10.png').write_bytes(b'corrupted isolated copy')
            value=self.view();p=next(p for p in value['pages'] if p['page_id']=='page10')
            self.assertFalse(p['current']);self.assertEqual(p['review_status'],'STALE');self.assertIsNone(p['comparison'])
            with self.assertRaises(ValueError):self.save(self.body())
            with studio.db() as c,self.assertRaises(ValueError):q.draft(c,self.admin,{'page_id':'page10','review_digest':'old'},4)
        self.assertEqual(next(p for p in self.view()['pages'] if p['page_id']=='page10')['review_status'],'REVIEWED')

    def test_contract_context_and_receipt_mutation_invalidate(self):
        self.save(self.body())
        with patch.object(q,'source',side_effect=ValueError('Contract revision changed')):
            p=next(p for p in self.view()['pages'] if p['page_id']=='page10')
            self.assertEqual(p['review_status'],'STALE');self.assertIsNone(p['comparison'])
        source=self.root/'source';shutil.copytree(q.SOURCE,source)
        (source/'receipts/moon/page10.json').write_bytes(b'{}')
        with patch.object(q,'SOURCE',source):
            self.assertFalse(self.view()['current'])
            with self.assertRaises(ValueError):self.save(self.body())

    def test_admin_only_and_bound_draft_plan_without_mutations(self):
        with studio.db() as c:
            for fn in (lambda:q.view(c,self.customer),lambda:q.import_reviews(c,self.customer,1),
                       lambda:q.save_review(c,self.customer,{},1),lambda:q.draft(c,self.customer,{},1)):
                with self.assertRaises(PermissionError):fn()
        body=self.body();body['scene_verdict']='ISSUE';self.save(body)
        page=next(p for p in self.view()['pages'] if p['page_id']=='page10')
        request={'page_id':'page10','review_digest':page['review_digest']}
        with studio.db() as c:
            draft=q.draft(c,self.admin,request,3)
            plan=q.draft(c,self.admin,request|{'models':['moondream2','florence2','dinov2']},3,plan=True)
        self.assertEqual(draft['status'],'DRAFT');self.assertFalse(draft['generation_authorized']);self.assertFalse(draft['reservation_authorized'])
        self.assertEqual(len(draft['preserve']['other_images_sha256']),14)
        self.assertEqual(draft['expectations']['page_id'],'page10');self.assertEqual(draft['contract_status'],'EXPERIMENT_ONLY_NOT_PRODUCTION_APPROVAL')
        self.assertIn('NO_MODEL_EXECUTION',plan['execution']);self.assertFalse(self.view()['release_authorized'])
        self.save(self.body()|{'note':'SYNTHETIC revised review'})
        with studio.db() as c,self.assertRaises(ValueError):q.draft(c,self.admin,request,4)
        self.assertTrue(all(not d['current'] for p in self.view()['pages'] if p['page_id']=='page10' for d in p['drafts']))

    def test_source_case_tamper_and_invalid_image_path_denied(self):
        with studio.db() as c:c.execute('DELETE FROM quality_cases WHERE id=(SELECT id FROM quality_cases LIMIT 1)')
        self.assertFalse(self.view()['current'])
        for key in ('../master','page13','page01.png','C:/secret'):
            with self.subTest(key=key),self.assertRaises(ValueError):q.image_bytes(key)

    def test_saved_review_digest_and_imported_snapshot_tamper_are_stale(self):
        self.save(self.body())
        with studio.db() as c:c.execute("UPDATE quality_page_reviews SET digest=? WHERE page_id='page10'",('0'*64,))
        page=next(p for p in self.view()['pages'] if p['page_id']=='page10')
        self.assertEqual(page['review_status'],'STALE');self.assertIsNone(page['comparison'])
        with studio.db() as c:
            row=c.execute('SELECT snapshot FROM quality_datasets').fetchone();snapshot=json.loads(row[0]);snapshot['report']['identity']='PASS'
            c.execute('UPDATE quality_datasets SET snapshot=?',(json.dumps(snapshot),))
        self.assertFalse(self.view()['current'])
