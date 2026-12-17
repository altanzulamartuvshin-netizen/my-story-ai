"""Fault injection using synthetic images and mocked remote responses; no real inference."""
import pathlib, unittest, copy, sqlite3
from unittest.mock import patch
from pypdfium2 import PdfDocument
import config, engine, studio, studio_pipeline as pipe
import test_personalization05 as harness

class ReceiptRecovery(unittest.TestCase):
    def setUp(self):
        self.h=harness.Personalization();self.h.setUp();self.addCleanup(self.h.tearDown)
        c=self.h.create();self.h.refs(c)
        self.o=self.h.legacy_checkpoint(studio.order_add(self.h.a,self.h.order_body(c)))
        r=studio.get_order(self.h.a,self.o['id']);self.i=r['id'];self.t=r['engine_token']
    def raw(self):return engine.load(self.i,self.t)
    def first(self):
        o=self.raw();o['revision']=1;o['state']='PREPARING';engine.save(o)
        refs=[engine.root(o)/'photo-1.png'];return o,refs,pipe.provider(o)
    def test_failed_commit_does_not_publish_partial_asset(self):
        o,refs,p=self.first();save=engine.save
        def fail(candidate):
            if candidate.get('assets',{}).get('styleA'):raise sqlite3.OperationalError('injected commit failure')
            save(candidate)
        with patch.object(engine,'save',side_effect=fail):
            with self.assertRaises(sqlite3.OperationalError):pipe.produce(o,'styleA',p,refs,'synthetic test')
        durable=self.raw();self.assertNotIn('styleA',durable['assets']);self.assertEqual(durable['image_receipts'][-1]['status'],'FAILED_OR_UNKNOWN')
        self.assertTrue((engine.root(o)/'r1-styleA.png').exists());self.assertEqual(len(self.h.calls),1)
        with self.assertRaisesRegex(ValueError,'Cloud provider paused'):engine.check_cloud_stop()
        with self.assertRaises(ValueError):pipe.validated_asset(durable,'styleA')
    def test_crash_between_file_and_commit_stays_unknown(self):
        o,refs,p=self.first();save=engine.save
        class SimulatedCrash(BaseException):pass
        def crash(candidate):
            if candidate.get('assets',{}).get('styleA'):raise SimulatedCrash()
            save(candidate)
        with patch.object(engine,'save',side_effect=crash):
            with self.assertRaises(SimulatedCrash):pipe.produce(o,'styleA',p,refs,'synthetic test')
        durable=self.raw();self.assertNotIn('styleA',durable['assets']);self.assertEqual(durable['image_receipts'][-1]['status'],'RESERVED_UNKNOWN')
        studio.init();self.assertEqual(self.raw()['state'],'PREVIEW_FAILED')
        with self.assertRaises(ValueError):engine.check_cloud_stop()
        self.assertEqual(len(self.h.calls),1)
    def test_commit_ack_lost_reconciles_existing_receipt(self):
        o,refs,p=self.first();save=engine.save
        def lost_ack(candidate):
            save(candidate)
            if candidate.get('assets',{}).get('styleA'):raise sqlite3.OperationalError('injected lost acknowledgement')
        with patch.object(engine,'save',side_effect=lost_ack):
            path=pipe.produce(o,'styleA',p,refs,'synthetic test')
        durable=self.raw();self.assertEqual(path,pipe.validated_asset(durable,'styleA'))
        self.assertEqual(durable['image_receipts'][-1]['status'],'ASSET_VALIDATED');self.assertEqual(len(self.h.calls),1)
        engine.check_cloud_stop()
        with self.assertRaisesRegex(ValueError,'already registered'):pipe.produce(o,'styleA',p,refs,'synthetic test')
        self.assertEqual(len(self.h.calls),1)
    def test_fully_committed_asset_cannot_be_reused_with_wrong_lineage(self):
        o,refs,p=self.first();pipe.produce(o,'styleA',p,refs,'synthetic test');o=self.raw()
        for field,value in [('receipt_id','wrong'),('generation_revision',99),('policy_sha256','wrong'),('prompt_sha256','wrong'),('reference_sha256',['wrong'])]:
            with self.subTest(field=field):
                tampered=copy.deepcopy(o);tampered['assets']['styleA'][field]=value
                with self.assertRaises(ValueError):pipe.validated_asset(tampered,'styleA')
        legacy=copy.deepcopy(o);legacy['assets']['styleA'].pop('receipt_id');legacy['assets']['styleA'].pop('generation_revision');legacy['image_receipts'][0].pop('receipt_id');legacy['image_receipts'][0].pop('revision')
        self.assertTrue(pipe.validated_asset(legacy,'styleA').is_file())
        legacy['image_receipts'][0]['status']='RESERVED_UNKNOWN'
        with self.assertRaises(ValueError):pipe.validated_asset(legacy,'styleA')
        self.assertEqual(len(self.h.calls),1)
    def test_finished_styles_and_character_resume_without_provider(self):
        o=self.h.job(self.o,'styles');self.assertEqual(len(self.h.calls),3)
        durable=self.raw();durable['state']='PREPARING';engine.save(durable);studio.init()
        with patch.object(config,'LIVE',False),patch.object(pipe,'provider',side_effect=AssertionError('provider must not be constructed')):
            o=self.h.job(o,'styles');self.assertEqual(o['state'],'STYLE_PREVIEW')
        o=self.h.job(o,'style:B');self.assertEqual(len(self.h.calls),8)
        durable=self.raw();durable['state']='PREPARING';engine.save(durable);studio.init()
        with patch.object(config,'LIVE',False),patch.object(pipe,'provider',side_effect=AssertionError('provider must not be constructed')):
            o=self.h.job(o,'style:B');self.assertEqual(o['state'],'PREVIEW_READY')
        self.assertEqual(len(self.h.calls),8)
    def test_resume_pdf_after_render_failure_without_ai(self):
        o=self.h.job(self.o,'styles');o=self.h.job(o,'style:A');o=self.h.approve(o,sheet_review=True)
        studio.action(self.h.admin,self.i,{'action':'authorize_pilot','confirm_test_only':True})
        with patch.object(pipe.renderer,'render',side_effect=OSError('injected rendering failure')):
            o=self.h.job(o,'build','FAILED')
        durable=self.raw();self.assertEqual(durable['state'],'BUILD_FAILED');self.assertEqual(len(self.h.calls),16)
        old={k:durable['assets'][k]['sha256'] for k in ['cover']+[f'page{x:02d}' for x in range(1,10)]}
        engine.stop_cloud('image','test: later provider unavailable');studio.init()
        with patch.object(config,'LIVE',False),patch.object(config,'IMAGE_LIMIT',0),patch.object(pipe,'provider',side_effect=AssertionError('provider must not be constructed')):
            o=self.h.job(o,'build');self.assertEqual(o['state'],'BOOK_REVIEW')
        durable=self.raw();self.assertEqual(len(self.h.calls),16)
        with PdfDocument(engine.asset(durable,'book')) as pdf:self.assertEqual(len(pdf),10)
        self.assertTrue(engine.asset(durable,'flipbook').is_file());self.assertTrue(engine.asset(durable,'guide').is_file());self.assertTrue(all(durable['assets'][k]['sha256']==v for k,v in old.items()))
        self.assertEqual(durable['quality']['visual_status'],'NOT_REVIEWED')
    def test_wrong_receipt_rejected_before_next_api_attempt(self):
        o=self.h.job(self.o,'styles');durable=self.raw();durable['state']='PREVIEW_FAILED';durable['assets']['styleA']['receipt_id']='wrong';durable['assets'].pop('styleC');engine.save(durable)
        o=self.h.job(o,'styles','FAILED');self.assertIn('receipt',o['job']['error']);self.assertEqual(len(self.h.calls),3)

if __name__=='__main__':unittest.main()
