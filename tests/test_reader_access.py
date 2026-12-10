"""Reader controls and print-proof entitlement; no provider or paid service."""
import unittest
from reader_access import online_controls, print_proof_available

class ReaderAccess(unittest.TestCase):
    def setUp(self):
        self.order={'state':'READY','mode':'DEMO_FIXTURE','assets':{'print':{'preflight':{'preflight_pass':True,'dpi_ok':True,'printer_validated':False}}}}
        self.row={'payment_state':'SANDBOX_PAID'}
        self.raw=b'<html><main>book</main></html>'
        self.id='a'*32
    def test_native_proof_does_not_require_printer_certification(self):
        self.assertTrue(print_proof_available(self.order,self.row))
        self.assertFalse(self.order['assets']['print']['preflight']['printer_validated'])
    def test_unpaid_refunded_pending_and_failed_preflight_blocked(self):
        for state in ('UNPAID','REFUNDED','OPEN'):
            self.assertFalse(print_proof_available(self.order,{'payment_state':state}))
        self.assertFalse(print_proof_available({**self.order,'state':'BOOK_REVIEW'},self.row))
        self.order['assets']['print']['preflight']['dpi_ok']=False
        self.assertFalse(print_proof_available(self.order,self.row))
    def test_two_buttons_and_no_mutation(self):
        result=online_controls(self.raw,self.id,self.order,self.row).decode()
        self.assertIn('/asset/book',result)
        self.assertIn('/asset/printproof',result)
        self.assertIn('Хэвлэлийн газрын баталгаа биш',result)
        self.assertEqual(self.raw,b'<html><main>book</main></html>')
    def test_disabled_print_when_proof_missing(self):
        result=online_controls(self.raw,self.id,{**self.order,'assets':{}},self.row).decode()
        self.assertIn('id="printPdf" disabled',result)
        self.assertNotIn('/asset/printproof',result)
    def test_epub_link_requires_ready_entitled_render(self):
        self.order['plan']={'title':'Наран','pages':[{}]*12}
        self.order['assets']['flipbook']={'file':'flipbook.html','sha256':'f'*64}
        self.assertIn('/asset/epub',online_controls(self.raw,self.id,self.order,self.row).decode())
        self.assertNotIn('/asset/epub',online_controls(self.raw,self.id,self.order,{'payment_state':'REFUNDED'}).decode())
        self.assertNotIn('/asset/epub',online_controls(self.raw,self.id,{**self.order,'state':'BOOK_REVIEW'},self.row).decode())
    def test_malformed_order_id_rejected_and_legacy_html_preserved(self):
        with self.assertRaises(ValueError):online_controls(self.raw,'<invalid>',self.order,self.row)
        self.assertEqual(online_controls(b'<html></html>',self.id,self.order,self.row),b'<html></html>')

if __name__=='__main__':unittest.main()
