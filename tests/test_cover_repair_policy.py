"""Synthetic regression for the dedicated repaired-cover reference policy.

No provider calls, original customer data or deployment. The real archived
book is additionally verified by a separate, owner-local reproduction.
"""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw
import character_qa as qa


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CoverRepairPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        names = ['master', 'angle', 'cover_candidate', 'cover'] + [f'page{i:02}' for i in range(1, 13)]
        for i, name in enumerate(names):
            p = cls.root / (f'r2-{name}.png')
            image = Image.new('RGB', (768, 768), (15*i, 110, 210))
            ImageDraw.Draw(image).rectangle((i+5, 20, 200+i, 300), fill='white')
            image.save(p)
        for name in ['preview.pdf', 'preview-cover-repair1.pdf', 'book.pdf']:
            (cls.root/name).write_bytes(('fixture only: '+name).encode())
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        def meta(file): return {'file':file, 'sha256':sha(self.root/file)}
        model=['fixture-image-model','fixture-text-model']
        master=meta('r2-master.png'); angle=meta('r2-angle.png'); angle['reference_sha256']=[master['sha256']]
        both=[master['sha256'],angle['sha256']]
        plan={'cover_scene':'A fictional young child holding a handmade paper bird with blue wings beside a sunny window, warm picture book art.','pages':[{'text':'Зохиомол шалгалт.'} for _ in range(12)]}
        digest=hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        cover=meta('r2-cover_candidate.png')|{'reference_sha256':both[:1],'generation_revision':2,'models':model,'receipt_id':'new'}
        old=meta('r2-cover.png')|{'reference_sha256':both,'generation_revision':2,'models':model,'receipt_id':'old'}
        preview=meta('preview-cover-repair1.pdf')
        def receipt(m,at): return {'receipt_id':m['receipt_id'],'asset':'cover','status':'ASSET_VALIDATED','revision':2,'requested_model':model[0],'asset_sha256':m['sha256'],'reference_sha256':m['reference_sha256'],'prompt_sha256':'a'*64,'at':at}
        self.o={'revision':2,'mode':'FREE_CF_BOOK','synthetic_only':True,'reference_kind':'description','personalization':{'fictional':True,'mode':'description','source_asset_ids':[]},'plan':plan,'models':model,
                'assets':{'master':master,'angle':angle,'cover':cover,'preview':preview,'book':meta('book.pdf'),**{f'page{i:02}':meta(f'r2-page{i:02}.png')|{'reference_sha256':both} for i in range(1,13)}},
                'approval':{'revision':2,'master_sha256':master['sha256'],'angle_sha256':angle['sha256'],'plan_sha256':digest},'story_approval_sha256':digest,'preview_approval_sha256':preview['sha256'],'preview_visual_review_sha256':preview['sha256'],
                'preview_cover_repair':{'status':'READY_FOR_REVIEW','at':2,'original_cover':old,'original_preview':meta('preview.pdf')},'image_receipts':[receipt(old,1),receipt(cover,3)],'state':'BOOK_REVIEW','release_class':'PILOT_ONLY'}
    def asset(self,o,k):
        m=o['assets'][k];p=self.root/m['file']
        if sha(p)!=m['sha256']:raise ValueError('Hash mismatch')
        return p
    def inspect(self):return qa.inspect(self.o,self.asset)
    def test_exact_approved_repair(self):
        before=copy.deepcopy(self.o);r=self.inspect();self.assertTrue(r['technical_pass']);self.assertEqual(r['visual_status'],'NOT_REVIEWED');self.assertEqual(before,self.o)
    def test_wrong_approval_or_receipt_fails_closed(self):
        original=copy.deepcopy(self.o)
        for change in ('preview_approval_sha256','preview_visual_review_sha256','story_approval_sha256'):
            self.o=copy.deepcopy(original);self.o[change]='0'*64;self.assertFalse(self.inspect()['technical_pass'])
        for field,val in [('status','FAILED'),('revision',1),('asset_sha256','0'*64),('reference_sha256',['0'*64]),('requested_model','other')]:
            self.o=copy.deepcopy(original);self.o['image_receipts'][1][field]=val;self.assertFalse(self.inspect()['technical_pass'])
    def test_missing_history_and_duplicate_receipt(self):
        original=copy.deepcopy(self.o)
        self.o['preview_cover_repair']['original_cover']['sha256']='0'*64;self.assertFalse(self.inspect()['technical_pass'])
        self.o=copy.deepcopy(original);self.o['image_receipts'].append(copy.deepcopy(self.o['image_receipts'][1]));self.assertFalse(self.inspect()['technical_pass'])
        self.o=copy.deepcopy(original);self.o.pop('preview_cover_repair');self.assertFalse(self.inspect()['technical_pass'])
    def test_no_generic_single_master_bypass(self):
        self.o['assets']['page01']['reference_sha256']=[self.o['assets']['master']['sha256']];self.assertFalse(self.inspect()['technical_pass'])
    def test_existing_two_reference_policy_unchanged(self):
        self.o.pop('preview_cover_repair');self.o['assets']['cover']['reference_sha256']=[self.o['assets']['master']['sha256'],self.o['assets']['angle']['sha256']];self.assertTrue(self.inspect()['technical_pass'])
    def test_visual_review_still_required(self):
        r=self.inspect();review={'language_ok':True,'layout_ok':True,'pages':{k:{f:5 for f in qa.WEIGHTS} for k in r['pages']}};review['pages']['page06']['scene']=2
        self.assertFalse(qa.evaluate(review,r)['accepted'])

if __name__=='__main__':unittest.main()
