import unittest
from pathlib import Path
from legacy_cloudflare_adapter import LegacyCloudflareAdapter,bind_legacy

class FakeProvider:
    def __init__(self,delta=1):self.n=0;self.delta=delta;self.calls=[]
    def edit(self,refs,prompt):
        self.n+=self.delta;self.calls.append((refs,prompt));return b'image'

class TestAdapter(unittest.TestCase):
    def refs(self):return dict(room_anchor=Path('room'),identity_master=Path('master'),prev_page=Path('previous'),repair_source=None,single_reference=False)
    def test_room_anchor_default(self):
        p=FakeProvider();a=LegacyCloudflareAdapter(p,lambda:None,lambda:p.n)
        self.assertEqual(a.generate(self.refs(),'scene'),b'image');self.assertEqual(p.calls[0][0],[Path('room')]);self.assertEqual(p.n,1)
    def test_two_roles(self):
        p=FakeProvider();a=LegacyCloudflareAdapter(p,lambda:None,lambda:p.n,max_refs=2);a.generate(self.refs(),'scene')
        self.assertEqual(p.calls[0][0],[Path('room'),Path('master')]);self.assertIn('SECONDARY',p.calls[0][1])
    def test_collage_fallback(self):
        p=FakeProvider();a=LegacyCloudflareAdapter(p,lambda:None,lambda:p.n,max_refs=2);r=self.refs();r.update(repair_source=Path('collage'),single_reference=True);a.generate(r,'repair')
        self.assertEqual(p.calls[0][0],[Path('room')])
    def test_repair_source(self):
        p=FakeProvider();a=LegacyCloudflareAdapter(p,lambda:None,lambda:p.n,max_refs=2);r=self.refs();r['repair_source']=Path('candidate');a.generate(r,'repair')
        self.assertEqual(p.calls[0][0],[Path('candidate'),Path('room')])
    def test_ledger_mismatch(self):
        p=FakeProvider(2);a=LegacyCloudflareAdapter(p,lambda:None,lambda:p.n)
        with self.assertRaisesRegex(ValueError,'attempt count mismatch'):a.generate(self.refs(),'scene')
        self.assertEqual(len(p.calls),1)
    def test_budget_denial_no_call(self):
        p=FakeProvider()
        def check():raise ValueError('quota')
        a=LegacyCloudflareAdapter(p,check,lambda:p.n)
        with self.assertRaises(ValueError):a.generate(self.refs(),'scene')
        self.assertEqual(p.calls,[])
    def test_real_photo_denied(self):
        with self.assertRaises(ValueError):bind_legacy({'mode':'FREE_CF_BOOK','external_consent':True,'synthetic_only':False},confirmed_zero_cost=True,confirmed_free_quota=True)

if __name__=='__main__':unittest.main()
