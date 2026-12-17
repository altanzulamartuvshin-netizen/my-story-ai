"""Extended fictional-book release gates, no real provider or biometric inference."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import character_qa, config, engine, strict_character, studio
import test_extended_cloud as extended


class Signals(unittest.TestCase):
    def test_policy_covers_extended_live_and_legacy_strict(self):
        for mode in ('FREE_CF_BOOK','LOCAL_QWEN','LOCAL_FLUX'):
            self.assertTrue(character_qa.requires_detailed_review({'mode':mode,'plan':{'pages':[{}]*12}}))
        self.assertFalse(character_qa.requires_detailed_review({'mode':'DEMO_FIXTURE','plan':{'pages':[{}]*12}}))
        self.assertFalse(character_qa.requires_detailed_review({'mode':'FREE_CF_BOOK','plan':{'pages':[{}]*9}}))
        self.assertTrue(character_qa.requires_detailed_review({'mode':'LOCAL_QWEN','plan':{'pages':[{}]*9},'strict_character':True}))

    def test_blank_and_similar_image_signals_are_not_identity_judgments(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths=[Path(tmp)/f'{i}.png' for i in range(3)]
            for i,p in enumerate(paths):
                im=Image.new('RGB',(768,768),(100+i*20,100,100))
                if i:ImageDraw.Draw(im).rectangle((100,100,300,300),fill='white')
                im.save(p)
            self.assertTrue(character_qa.image_signals(paths[0])[0])
            self.assertFalse(character_qa.image_signals(paths[1])[0])
            hashes=[(str(i),character_qa.image_signals(p)[1]) for i,p in enumerate(paths)]
            self.assertIn(['1','2'],character_qa.near_pairs(hashes))

    def test_blank_page_fails_technical_gate_but_similarity_is_advisory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);keys=['master','angle']+character_qa.page_keys(12);assets={}
            for i,key in enumerate(keys):
                p=root/(key+'.png');im=Image.new('RGB',(768,768),(i*12,120,150))
                if key!='page12':ImageDraw.Draw(im).rectangle((100,100,300,300),fill='white')
                im.save(p);assets[key]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
            assets['angle']['reference_sha256']=[assets['master']['sha256']]
            for k in character_qa.page_keys(12):assets[k]['reference_sha256']=[assets['master']['sha256'],assets['angle']['sha256']]
            order={'mode':'FREE_CF_BOOK','plan':{'pages':[{}]*12},'assets':assets}
            def path(o,k):return root/(k+'.png')
            qa=character_qa.inspect(order,path)
            self.assertEqual(qa['technical_signals']['blank_pages'],['page12'])
            self.assertFalse(qa['technical_pass']);self.assertEqual(qa['visual_status'],'NOT_REVIEWED')
            p=path(order,'page12');im=Image.new('RGB',(768,768),(232,120,150));ImageDraw.Draw(im).rectangle((100,100,300,300),fill='white');im.save(p)
            assets['page12']['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
            qa=character_qa.inspect(order,path)
            self.assertTrue(qa['technical_pass']);self.assertTrue(qa['technical_signals']['near_duplicate_pairs']);self.assertEqual(qa['visual_status'],'NOT_REVIEWED')


class DetailedRelease(unittest.TestCase):
    setUp=extended.ExtendedCloud.setUp
    tearDown=extended.ExtendedCloud.tearDown
    draft=extended.ExtendedCloud.draft
    order=extended.ExtendedCloud.order
    remote=extended.ExtendedCloud.remote
    extended_child=extended.ExtendedCloud.extended_child
    job=extended.ExtendedCloud.job
    legacy_checkpoint=extended.ExtendedCloud.legacy_checkpoint

    def test_13_page_release_requires_all_143_explicit_character_decisions(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            o,_=self.order();self.legacy_checkpoint(o);i=o['id'];o=self.job(self.job(o,'styles'),'style:B')
            o=studio.action(self.user,i,{'action':'approve','approve':True,'revision':o['revision'],'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}})
            o=studio.action(self.user,i,{'action':'approve_story','story_sha256':o['story_sha256']})
            o=self.job(o,'preview_book');o=studio.action(self.user,i,{'action':'approve_book_preview','preview_sha256':o['preview_sha256'],'visual_review':True})
            studio.action(self.admin,i,{'action':'authorize_pilot','confirm_test_only':True});o=self.job(o,'build')
            self.assertTrue(o['detailed_character_review_required']);self.assertFalse(o['strict_character'])
            keys=character_qa.page_keys(12);ratings={k:dict.fromkeys(character_qa.WEIGHTS,5) for k in keys}
            checks={k:dict.fromkeys(strict_character.CHECKS,True) for k in keys}
            request={'action':'finish_live','confirm_pilot_only':True,'review_digest':o['review_digest'],'review':{'pages':ratings,'language_ok':True,'layout_ok':True}}
            for invalid in (None, {k:v for k,v in checks.items() if k!='page12'}):
                with self.assertRaises(ValueError):studio.action(self.admin,i,{**request,'character_review':invalid})
            checks['page12']['hair']=False
            with self.assertRaises(ValueError):studio.action(self.admin,i,{**request,'character_review':checks})
            current=studio.order_view(self.user,i);self.assertEqual(current['state'],'BOOK_REVIEW');self.assertEqual(current['quality']['visual_status'],'OPERATOR_REVIEW_FAIL')
            checks['page12']['hair']=True
            with self.assertRaises(ValueError):studio.action(self.admin,i,{**request,'review_digest':'old','character_review':checks})
            final=studio.action(self.admin,i,{**request,'character_review':checks})
            self.assertEqual(final['state'],'READY');self.assertEqual(final['release_class'],'PILOT_REVIEWED')
            self.assertEqual(final['quality']['human_review']['review_type'],'OPERATOR_ATTESTATION_NOT_INDEPENDENT_VALIDATION')
            self.assertEqual(sum(len(v['checks']) for v in final['quality']['human_review']['character_pages'].values()),143)
            self.assertEqual(len(self.calls),19,'no additional provider calls for review')

if __name__=='__main__':unittest.main()
