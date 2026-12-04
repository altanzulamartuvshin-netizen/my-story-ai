"""EXEC06: payments/price/refunds, print preflight, login lockout, consent withdrawal.
Synthetic data only. No provider, no network, no real money. Payment settlement here is
admin-attested bookkeeping; nothing in these tests proves a real bank or QPay integration."""
import json, pathlib, tempfile, threading, time, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter
from pypdf.generic import FloatObject
import character_qa, config, engine, knowledge, payments, print_pdf, ratelimit, studio
from test_personalization05 import artificial_reference

def synth(path,side,n=0):
    im=Image.new('RGB',(side,side),(40+n*18,120,160));ImageDraw.Draw(im).ellipse((side//4,side//4,3*side//4,3*side//4),fill='white');im.save(path);return path

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=patch.object(config,'DATA',pathlib.Path(self.tmp.name));self.data.start();studio.init()
        studio.LOGIN_LIMIT.reset();studio.SIGNUP_LIMIT.reset()
        self.a={'id':studio.create_user('customer_a','synthetic-password-a'),'role':'customer'}
        self.b={'id':studio.create_user('customer_b','synthetic-password-b'),'role':'customer'}
        self.ad={'id':studio.create_user('test_admin','synthetic-password-admin','admin'),'role':'admin'}
    def tearDown(self):self.data.stop();self.tmp.cleanup()
    def order(self,user=None,key='exec06-idempotency-key'):
        user=user or self.a
        c=studio.child_add(user,{'nickname':'Наран','age':3,'fictional':True,'consent':True})
        return c,studio.order_add(user,{'child_id':c['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'idempotency':key})
    def step(self,o,action,user=None):
        user=user or self.a;studio.queue(user,o['id'],action,{});self.assertTrue(studio.work_one())
        r=studio.order_view(user,o['id']);self.assertEqual(r['job']['state'],'DONE',r['job']);return r
    def approved(self,user=None):
        user=user or self.a;c,o=self.order(user);o=self.step(o,'styles',user);o=self.step(o,'style:B',user)
        studio.action(user,o['id'],{'action':'approve','approve':True,'revision':o['revision']});return c,studio.order_view(user,o['id'])
    def row(self,sql,*a):
        with studio.db() as c:return c.execute(sql,a).fetchone()
    def bank(self,o,user=None):
        with patch.object(config,'BANK_INSTRUCTIONS','Test Account 000-TEST'):return studio.pay_invoice(user or self.a,o['id'],'BANK_TRANSFER')

class Payments(Base):
    def test_price_is_admin_only_validated_and_snapshotted(self):
        with studio.db() as c:self.assertEqual(payments.get_price(c),5000)
        with studio.db() as c:
            for bad in (True,-1,10**7,'5000',50.5,None):
                with self.assertRaises(ValueError):payments.set_price(c,self.ad,bad)
            with self.assertRaises(PermissionError):payments.set_price(c,self.a,1)
            payments.set_price(c,self.ad,7500)
        c1,o1=self.order();self.assertEqual(o1['price_mnt'],7500)
        with studio.db() as c:payments.set_price(c,self.ad,9000)
        self.assertEqual(studio.order_view(self.a,o1['id'])['price_mnt'],7500,'existing order keeps its snapshot')
        c2,o2=self.order(key='exec06-second-key-0001');self.assertEqual(o2['price_mnt'],9000)

    def test_providers_blocked_without_operator_setup(self):
        c,o=self.order();st=payments.provider_status()
        self.assertEqual(st['QPAY']['status'],'LIVE_PAYMENT_BLOCKED');self.assertEqual(st['BANK_TRANSFER']['status'],'LIVE_PAYMENT_BLOCKED');self.assertFalse(st['SANDBOX']['available'])
        for p in ('QPAY','BANK_TRANSFER','SANDBOX','CARD'):
            with self.assertRaises(ValueError):studio.pay_invoice(self.a,o['id'],p)
        with self.assertRaises(PermissionError):studio.pay_invoice(self.b,o['id'],'BANK_TRANSFER')
        with patch.object(config,'BANK_INSTRUCTIONS','x'),self.assertRaises(PermissionError):studio.pay_invoice(self.b,o['id'],'BANK_TRANSFER')
        with studio.db() as cx:self.assertEqual(cx.execute('SELECT COUNT(*) n FROM invoices').fetchone()['n'],0)

    def test_bank_settlement_rules_and_build_gate(self):
        c,o=self.approved();inv=self.bank(o);self.assertEqual(inv['state'],'OPEN');self.assertEqual(inv['amount_mnt'],5000);self.assertIn('Test Account',inv['instructions'])
        self.assertEqual(self.bank(o)['id'],inv['id'],'second request returns the same invoice, never a second charge')
        with self.assertRaises(ValueError):studio.queue(self.a,o['id'],'build',{})                      # unpaid
        with studio.db() as cx:
            with self.assertRaises(PermissionError):payments.confirm_bank(cx,self.a,inv['id'],'BANKTXN0001',5000)   # customer cannot settle
            with self.assertRaises(PermissionError):payments.get_for_user(cx,self.b,inv['id'])
            for amount in (4999,5001,True,'5000',None):
                with self.assertRaises(ValueError):payments.confirm_bank(cx,self.ad,inv['id'],'BANKTXN0001',amount)
            for txn in ('','x',' '*8,'a'*65,'бан-гийн-гүйлгээ','TX 0001 0'):
                with self.assertRaises(ValueError):payments.confirm_bank(cx,self.ad,inv['id'],txn,5000)
            with self.assertRaises(ValueError):payments.confirm_sandbox(cx,self.ad,inv['id'])
        self.assertEqual(studio.order_view(self.a,o['id'])['payment_state'],'UNPAID')
        with studio.db() as cx:r=payments.confirm_bank(cx,self.ad,inv['id'],'BANKTXN0001',5000)
        self.assertEqual((r['state'],r['paid_kind'],r['bank_txn']),('PAID','PAID','BANKTXN0001'))
        self.assertEqual(studio.order_view(self.a,o['id'])['payment_state'],'PAID')
        with studio.db() as cx,self.assertRaises(ValueError):payments.confirm_bank(cx,self.ad,inv['id'],'BANKTXN0002',5000)   # no double settlement
        o=self.step(o,'build');self.assertEqual(o['state'],'BOOK_REVIEW')                                              # PAID unlocks build without pilot authorization
        with self.assertRaises(ValueError):studio.action(self.ad,o['id'],{'action':'authorize_pilot','confirm_test_only':True})

    def test_bank_transaction_id_cannot_pay_two_invoices(self):
        c1,o1=self.order();c2,o2=self.order(self.b,'exec06-order-key-for-b')
        i1,i2=self.bank(o1),self.bank(o2,self.b)
        with studio.db() as cx:payments.confirm_bank(cx,self.ad,i1['id'],'SAMETXN123',5000)
        with studio.db() as cx,self.assertRaises(ValueError):payments.confirm_bank(cx,self.ad,i2['id'],'SAMETXN123',5000)
        self.assertEqual(studio.order_view(self.b,o2['id'])['payment_state'],'UNPAID')

    def test_sandbox_is_a_separate_state_and_off_by_default(self):
        c,o=self.approved()
        with patch.object(config,'PAYMENT_SANDBOX',True):
            inv=studio.pay_invoice(self.a,o['id'],'SANDBOX')
            with studio.db() as cx:
                with self.assertRaises(PermissionError):payments.confirm_sandbox(cx,self.a,inv['id'])
                r=payments.confirm_sandbox(cx,self.ad,inv['id'])
        self.assertEqual(r['state'],'SANDBOX_PAID');self.assertEqual(studio.order_view(self.a,o['id'])['payment_state'],'SANDBOX_PAID')
        with patch.object(config,'PAYMENT_SANDBOX',False),studio.db() as cx:
            c2,o2=self.order(self.b,'exec06-sandbox-off-key');
            with self.assertRaises(ValueError):payments.create_invoice(cx,self.b,studio.get_order(self.b,o2['id']),'SANDBOX')

    def test_refund_request_reject_approve_and_lockout(self):
        c,o=self.approved();inv=self.bank(o)
        with studio.db() as cx:
            with self.assertRaises(ValueError):payments.request_refund(cx,self.a,inv['id'],'too early')            # unpaid invoice
            payments.confirm_bank(cx,self.ad,inv['id'],'REFUNDTX01',5000)
            for bad in ('',' ab ',None,'x'*301):
                with self.assertRaises(ValueError):payments.request_refund(cx,self.a,inv['id'],bad)
            with self.assertRaises(PermissionError):payments.request_refund(cx,self.b,inv['id'],'not mine')
            r=payments.request_refund(cx,self.a,inv['id'],'Changed my mind');self.assertEqual(r['state'],'REFUND_REQUESTED')
            with self.assertRaises(PermissionError):payments.decide_refund(cx,self.a,inv['id'],True)
            with self.assertRaises(ValueError):payments.decide_refund(cx,self.ad,inv['id'],'yes')
            r=payments.decide_refund(cx,self.ad,inv['id'],False,'Already built');self.assertEqual(r['state'],'PAID')
            self.assertEqual(r['refund_note'],'Already built')
            payments.request_refund(cx,self.a,inv['id'],'Please reconsider')
        self.assertEqual(studio.order_view(self.a,o['id'])['payment_state'],'PAID','pending/rejected refund does not change order access')
        with studio.db() as cx:r=payments.decide_refund(cx,self.ad,inv['id'],True,'Refunded outside system')
        self.assertEqual(r['state'],'REFUNDED');self.assertEqual(studio.order_view(self.a,o['id'])['payment_state'],'REFUNDED')
        with self.assertRaises(ValueError):studio.queue(self.a,o['id'],'build',{})
        with self.assertRaises(ValueError):studio.action(self.ad,o['id'],{'action':'authorize_pilot','confirm_test_only':True})
        with self.assertRaises(ValueError):self.bank(o)
        with studio.db() as cx,self.assertRaises(ValueError):payments.decide_refund(cx,self.ad,inv['id'],True)

    def test_erased_order_keeps_paid_invoice_and_cancels_open_one(self):
        c1,o1=self.order();c2,o2=self.order(self.b,'exec06-b-order-key-02')
        i1,i2=self.bank(o1),self.bank(o2,self.b)
        with studio.db() as cx:payments.confirm_bank(cx,self.ad,i1['id'],'KEEPTXN001',5000)
        studio.action(self.a,o1['id'],{'action':'delete'});studio.action(self.b,o2['id'],{'action':'delete'})
        self.assertEqual(self.row('SELECT state FROM invoices WHERE id=?',i1['id'])['state'],'PAID')
        self.assertEqual(self.row('SELECT state FROM invoices WHERE id=?',i2['id'])['state'],'CANCELLED')

class PrintMode(Base):
    def test_description_only_intake_and_story_edit(self):
        q={'age_months':48,'profile_mode':'description','guardian':True,
           'local_processing_consent':True,'pages':13,'hair_color':'black',
           'hair_style':'curly','eye_color':'brown','skin_tone':'tan','outfit_style':'green',
           'gender':'girl','appearance':'LOCAL NOTE ONLY'}
        body={'nickname':'Наран','age':4,'fictional':True,'consent':True,'questionnaire':q}
        with patch.object(config,'DESCRIPTION_ONLY',True):
            with self.assertRaises(ValueError):
                studio.child_add(self.a,{**body,'questionnaire':{**q,'profile_mode':'photo'}})
            with self.assertRaises(ValueError):
                studio.child_add(self.a,{**body,'questionnaire':{**q,'hair_color':'free text'}})
            child=studio.child_add(self.a,body)
            order=studio.order_add(self.a,{'child_id':child['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'idempotency':'intake-edit-proof-001'})
        oid=order['id']; token=studio.get_order(self.a,oid)['engine_token']
        raw=engine.load(oid,token)
        self.assertEqual(raw['reference_kind'],'description')
        self.assertEqual(raw['profile']['appearance']['hair_style'],'curly')
        prompt=studio.pipe.fictional_attributes(raw)
        self.assertIn('curly',prompt)
        self.assertNotIn('LOCAL NOTE ONLY',prompt)
        self.assertNotIn('Наран',prompt)
        order=self.step(self.step(order,'styles'),'style:B')
        order=studio.action(self.a,oid,{'action':'approve','approve':True,'revision':order['revision']})
        old=order['story_sha256']; texts=[p['text'] for p in order['plan']['pages']]
        texts[0]='Наран өнөөдөр зураг зурав.'
        with self.assertRaises(PermissionError):
            studio.action(self.b,oid,{'action':'edit_story_text','story_sha256':old,'texts':texts})
        order=studio.action(self.a,oid,{'action':'edit_story_text','story_sha256':old,'texts':texts})
        self.assertFalse(order['story_ready'])
        self.assertNotEqual(order['story_sha256'],old)
        self.assertEqual(engine.load(oid,token)['story_text_history'][0]['sha256'],old)
        with self.assertRaises(ValueError):
            studio.action(self.a,oid,{'action':'approve_story','story_sha256':old})
        order=studio.action(self.a,oid,{'action':'approve_story','story_sha256':order['story_sha256']})
        order=self.step(order,'preview_book')
        self.assertEqual(order['state'],'BOOK_PREVIEW_READY')
        with self.assertRaises(ValueError):
            studio.action(self.a,oid,{'action':'edit_story_text','story_sha256':order['story_sha256'],'texts':texts})

    def test_twelve_story_pages_require_separate_approvals(self):
        child = studio.child_add(self.a, {
            'nickname': 'Наран', 'age': 4, 'fictional': True, 'consent': True,
            'questionnaire': {'age_months': 48, 'profile_mode': 'description',
                              'guardian': True, 'local_processing_consent': True, 'pages': 13},
        })
        order = studio.order_add(self.a, {
            'child_id': child['id'], 'topic_id': 'SEED-FEELINGS-01', 'idea': 0,
            'idempotency': 'extended-book-proof-001',
        })
        oid = order['id']
        self.assertEqual(len(order['plan']['pages']), 12)
        order = self.step(self.step(order, 'styles'), 'style:B')
        self.assertNotIn('page01', order['assets'])
        self.assertNotIn('cover', order['assets'])
        order = studio.action(self.a, oid, {'action':'approve','approve':True,'revision':order['revision']})
        self.assertFalse(order['story_ready'])
        with self.assertRaises(ValueError):
            studio.queue(self.a, oid, 'preview_book', {})
        with self.assertRaises(ValueError):
            studio.action(self.a, oid, {'action':'approve_story','story_sha256':'older text'})
        order = studio.action(self.a, oid, {'action':'approve_story','story_sha256':order['story_sha256']})
        self.assertTrue(order['story_ready'])
        order = self.step(order, 'preview_book')
        self.assertEqual(order['state'], 'BOOK_PREVIEW_READY')
        self.assertNotIn('page03', order['assets'])
        token = studio.get_order(self.a, oid)['engine_token']
        first = engine.load(oid, token)
        pdf = PdfReader(str(engine.asset(first, 'preview')))
        self.assertEqual(len(pdf.pages), 3)
        for page in pdf.pages:
            self.assertIn('УРЬДЧИЛСАН ХУВИЛБАР', page.extract_text())
            images = [x.get_object() for x in page['/Resources']['/XObject'].values()]
            self.assertEqual([int(img['/Width']) for img in images], [512])
        with self.assertRaises(ValueError):
            studio.action(self.a, oid, {'action':'approve_book_preview','preview_sha256':'older preview'})
        order = studio.action(self.a, oid, {'action':'approve_book_preview','preview_sha256':order['preview_sha256']})
        with self.assertRaises(ValueError):
            studio.queue(self.a, oid, 'build', {})
        studio.action(self.ad, oid, {'action':'authorize_pilot','confirm_test_only':True})
        order = self.step(order, 'build')
        self.assertTrue(order['quality']['technical_pass'])
        self.assertEqual(len(order['quality']['pages']), 13)
        self.assertEqual(order['print_preflight']['safe_mm'], 15)
        self.assertTrue(order['print_preflight']['safe_area_ok'])
        self.assertGreaterEqual(order['print_preflight']['min_effective_dpi'],300)
        self.assertTrue(order['print_preflight']['preflight_pass'])
        self.assertFalse(order['print_preflight']['printer_validated'])
        result = engine.load(oid, token)
        self.assertEqual(len(PdfReader(str(engine.asset(result, 'book'))).pages), 13)
        for key in ('cover','page01','page02'):
            self.assertEqual(first['assets'][key]['sha256'], result['assets'][key]['sha256'])

    def render(self,side,mutate=None):
        d=pathlib.Path(self.tmp.name)/f'p{side}';d.mkdir(exist_ok=True);plan=knowledge.plan('Наран',3,'RECON-HELP',0)
        lay=print_pdf.render_print(plan,synth(d/'c.png',side),[synth(d/f'{k}.png',side,k) for k in range(1,10)],d/'p.pdf','DEMO_FIXTURE')
        if mutate:mutate(lay)
        return d/'p.pdf',lay
    def test_geometry_and_measured_dpi(self):
        pdf,lay=self.render(1800);r=print_pdf.preflight(pdf,lay);self.assertEqual(r['blockers'],[]);self.assertTrue(r['preflight_pass'])
        pg=PdfReader(str(pdf)).pages[0];mm=72/25.4
        self.assertAlmostEqual(float(pg.mediabox.width)/mm,216,places=2);self.assertAlmostEqual(float(pg.trimbox.width)/mm,210,places=2);self.assertAlmostEqual(float(pg.trimbox.left)/mm,3,places=2)
        self.assertGreaterEqual(r['min_effective_dpi'],300);self.assertFalse(r['printer_validated']);self.assertFalse(r['artwork_extends_into_bleed'])
        r2=print_pdf.preflight(*self.render(1024));self.assertTrue(r2['preflight_pass']);self.assertGreaterEqual(r2['min_effective_dpi'],300)
        self.assertEqual(r2['min_image_pixels'],1024);self.assertLessEqual(r2['placed_image_inches'],1024/300)
        self.assertFalse(r2['printer_validated'])

    def test_preflight_uses_drawn_images_on_every_page(self):
        pdf, layout = self.render(1650)
        self.assertTrue(print_pdf.preflight(pdf, layout)['dpi_ok'])
        writer = PdfWriter(clone_from=str(pdf))

        missing_page = writer.pages[2]
        content = missing_page.get_contents()
        # Leave the image in the page resources but remove its draw operation.
        content.operations = [(args, op) for args, op in content.operations if op != b'Do']
        missing_page.replace_contents(content)

        resized_page = writer.pages[4]
        content = resized_page.get_contents()
        for index, (_, operator) in enumerate(content.operations):
            if operator == b'Do':
                operands, transform = content.operations[index-1]
                self.assertEqual(transform, b'cm')
                operands[0] = FloatObject(396.01)
                break
        else:
            self.fail('fixture page has no illustration')
        content.operations = list(content.operations)
        resized_page.replace_contents(content)

        modified = pdf.with_name('modified.pdf')
        writer.write(str(modified))
        result = print_pdf.preflight(modified, layout)
        self.assertFalse(result['preflight_pass'])
        self.assertAlmostEqual(result['min_effective_dpi'], 299.99)
        self.assertTrue(any('below 300 DPI' in reason for reason in result['blockers']))
        self.assertIn('no placed illustration on pages [3]', result['blockers'])
    def test_preflight_catches_bad_files(self):
        def out_of_safe(lay):lay['pages'][3].append({'kind':'text','bbox':(print_pdf.BLEED+5,100,200,120)})
        r=print_pdf.preflight(*self.render(1800,out_of_safe));self.assertFalse(r['safe_area_ok']);self.assertTrue(any('safe area' in b and '4' in b for b in r['blockers']))
        def wrong_font(lay):lay['font_path']='/win/Fonts/arial.ttf'
        r=print_pdf.preflight(*self.render(1800,wrong_font));self.assertEqual(r['font_license'],'UNVERIFIED');self.assertFalse(r['preflight_pass'])
        bad=pathlib.Path(self.tmp.name)/'screen.pdf';c=canvas.Canvas(str(bad),pagesize=(595.28,595.28))                    # a plain 210 mm page: no bleed, no boxes
        for _ in range(10):c.drawString(50,50,'x');c.showPage()
        c.save();r=print_pdf.preflight(bad,{'pages':[[]]*10,'font_path':''});self.assertFalse(r['boxes_ok']);self.assertFalse(r['fonts_embedded']);self.assertFalse(r['preflight_pass'])
    def test_build_produces_print_asset_with_honest_preflight(self):
        c,o=self.approved();studio.action(self.ad,o['id'],{'action':'authorize_pilot','confirm_test_only':True});o=self.step(o,'build')
        pre=o['print_preflight'];self.assertIn('print',o['assets']);self.assertEqual(pre['pages'],10);self.assertTrue(pre['boxes_ok'] and pre['safe_area_ok'] and pre['fonts_embedded'])
        self.assertTrue(pre['preflight_pass'],'1024 px artwork is placed at a smaller native-resolution size')
        self.assertEqual(pre['min_image_pixels'],1024);self.assertGreaterEqual(pre['min_effective_dpi'],300)
        self.assertFalse(pre['printer_validated'])
        rec=engine.load(o['id'],studio.get_order(self.a,o['id'])['engine_token']);self.assertEqual(len(PdfReader(str(engine.asset(rec,'print'))).pages),10)
        self.assertIn('print',rec['assets']);self.assertEqual(rec['review_digest'],character_qa.review_digest(rec),'print asset is part of the review digest')
        self.assertTrue({'book','print','flipbook','guide'}<=set(rec['assets']))

class Security(Base):
    def test_login_lockout_is_per_name_equal_for_unknown_names_and_expires(self):
        t=[1000.0];studio.LOGIN_LIMIT.clock=lambda:t[0]
        try:
            for _ in range(5):
                with self.assertRaises(PermissionError):studio.login('customer_a','wrong-password-x')
            with self.assertRaises(ratelimit.RateLimited):studio.login('customer_a','synthetic-password-a')              # right password is refused while locked
            for _ in range(5):
                with self.assertRaises(PermissionError):studio.login('nobody_here','wrong-password-x')
            with self.assertRaises(ratelimit.RateLimited):studio.login('nobody_here','wrong-password-x')                  # unknown name locks identically
            self.assertTrue(studio.login('customer_b','synthetic-password-b'))                                              # other accounts unaffected
            t[0]+=901;self.assertTrue(studio.login('customer_a','synthetic-password-a'))                                    # window expires; success clears history
            for _ in range(4):
                with self.assertRaises(PermissionError):studio.login('customer_a','wrong-password-x')
            self.assertTrue(studio.login('customer_a','synthetic-password-a'))
        finally:studio.LOGIN_LIMIT.clock=time.monotonic
    def profile(self,**kw):
        return {'nickname':'ЗохиомолНэр','age':3,'fictional':True,'consent':True,'questionnaire':{'guardian':True,'local_processing_consent':True,'profile_mode':'photo','age_months':39,'goal':'Тусламж хүсэх','interest':'toys','language':'mn','pages':10,**kw}}
    def test_withdrawal_erases_photos_and_profile(self):
        # Seed a legacy synthetic photo record, then test withdrawal under the current policy.
        with patch.object(config,'DESCRIPTION_ONLY',False):
            ca=studio.child_add(self.a,self.profile());studio.add_photo(self.a,ca['id'],artificial_reference(0),True);studio.add_photo(self.a,ca['id'],artificial_reference(1),True)
        self.assertTrue(config.DESCRIPTION_ONLY)
        self.assertEqual(self.row('SELECT COUNT(*) n FROM child_photos WHERE child_id=?',ca['id'])['n'],2)
        with self.assertRaises(PermissionError):studio.withdraw_consent(self.b,ca['id'])
        with self.assertRaises(PermissionError):studio.withdraw_consent(self.ad,ca['id'])
        r=studio.withdraw_consent(self.a,ca['id']);self.assertEqual((r['state'],r['orders_erased']),('CONSENT_WITHDRAWN_ERASED',0))
        for sql in ('SELECT COUNT(*) n FROM children WHERE id=?','SELECT COUNT(*) n FROM child_questionnaires WHERE child_id=?','SELECT COUNT(*) n FROM child_photos WHERE child_id=?'):
            self.assertEqual(self.row(sql,ca['id'])['n'],0,sql)
        with self.assertRaises(PermissionError):studio.withdraw_consent(self.a,ca['id'])                                    # already gone
    def test_withdrawal_erases_orders_keeps_financial_records_and_other_families(self):
        ca,oa=self.order();cb,ob=self.order(self.b,'exec06-withdraw-key-b')
        ra=studio.get_order(self.a,oa['id']);root=engine.root(engine.load(oa['id'],ra['engine_token']));self.assertTrue(root.exists())
        inv=self.bank(oa)
        with studio.db() as cx:payments.confirm_bank(cx,self.ad,inv['id'],'WITHDRAWTX1',5000)
        r=studio.withdraw_consent(self.a,ca['id']);self.assertEqual((r['state'],r['orders_erased']),('CONSENT_WITHDRAWN_ERASED',1))
        self.assertFalse(root.exists())
        for sql,arg in (('SELECT COUNT(*) n FROM children WHERE id=?',ca['id']),('SELECT COUNT(*) n FROM live_drafts WHERE child_id=?',ca['id']),('SELECT COUNT(*) n FROM orders WHERE id=?',oa['id'])):
            self.assertEqual(self.row(sql,arg)['n'],0,sql)
        self.assertEqual(self.row('SELECT state FROM invoices WHERE id=?',inv['id'])['state'],'PAID','financial record retained')
        with studio.db() as cx:
            audit=' '.join(r['action'] for r in cx.execute('SELECT action FROM audit').fetchall())
            inv_cols=json.dumps(dict(cx.execute('SELECT * FROM invoices WHERE id=?',(inv['id'],)).fetchone()),ensure_ascii=False)
        self.assertNotIn('Наран',audit+inv_cols);self.assertIn('CONSENT_WITHDRAWN_ORDER_ERASED',audit)
        self.assertEqual(studio.order_view(self.b,ob['id'])['id'],ob['id'],'another family is untouched')
    def test_withdrawal_refuses_while_a_job_is_active(self):
        c,o=self.order();studio.queue(self.a,o['id'],'styles',{})
        with self.assertRaises(ValueError):studio.withdraw_consent(self.a,c['id'])
        self.assertTrue(studio.work_one());studio.withdraw_consent(self.a,c['id'])

class Http(Base):
    def setUp(self):
        super().setUp();self.srv=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);self.old=studio.PORT;studio.PORT=self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever,daemon=True).start();self.cookie=''
    def tearDown(self):self.srv.shutdown();self.srv.server_close();studio.PORT=self.old;super().tearDown()
    def call(self,method,path,body=None,cookie=None):
        req=urllib.request.Request(f'http://127.0.0.1:{studio.PORT}{path}',data=None if body is None else json.dumps(body).encode(),method=method,headers={'Content-Type':'application/json','X-Story-Local':'1',**({'Cookie':cookie} if cookie else {})})
        try:
            with urllib.request.urlopen(req) as r:return r.status,json.loads(r.read() or b'{}'),r.headers.get('Set-Cookie')
        except urllib.error.HTTPError as e:return e.code,json.loads(e.read() or b'{}'),None
    def login(self,u,p):
        s,b,ck=self.call('POST','/api/login',{'username':u,'password':p});self.assertEqual(s,200);return ck.split(';')[0]
    def test_http_price_providers_lockout_and_withdraw(self):
        ca=self.login('customer_a','synthetic-password-a');ad=self.login('test_admin','synthetic-password-admin')
        s,b,_=self.call('GET','/api/payments/providers',cookie=ca);self.assertEqual((s,b['providers']['QPAY']['status']),(200,'LIVE_PAYMENT_BLOCKED'))
        self.assertEqual(self.call('POST','/api/admin/price',{'price_mnt':1},cookie=ca)[0],403)
        self.assertEqual(self.call('POST','/api/admin/price',{'price_mnt':-5},cookie=ad)[0],400)
        self.assertEqual(self.call('POST','/api/admin/price',{'price_mnt':8800},cookie=ad)[1]['price_mnt'],8800)
        self.assertEqual(self.call('GET','/api/price',cookie=ca)[1]['price_mnt'],8800)
        self.assertEqual(self.call('GET','/api/admin/invoices',cookie=ca)[0],403)
        s,child,_=self.call('POST','/api/children',{'nickname':'Наран','age':3,'fictional':True,'consent':True},cookie=ca);self.assertEqual(s,201)
        s,order,_=self.call('POST','/api/orders',{'child_id':child['id'],'topic_id':'SEED-FEELINGS-01','idea':0,'idempotency':'http-exec06-key-0001'},cookie=ca);self.assertEqual((s,order['price_mnt']),(201,8800))
        self.assertEqual(self.call('POST',f"/api/orders/{order['id']}/invoice",{'provider':'QPAY'},cookie=ca)[0],400)
        s,w,_=self.call('POST',f"/api/children/{child['id']}/withdraw-consent",{},cookie=ca);self.assertEqual((s,w['orders_erased']),(200,1))
        self.assertEqual(self.call('GET',f"/api/orders/{order['id']}",cookie=ca)[0],403)
        for _ in range(5):self.assertEqual(self.call('POST','/api/login',{'username':'customer_b','password':'wrong-password-x'})[0],403)
        self.assertEqual(self.call('POST','/api/login',{'username':'customer_b','password':'synthetic-password-b'})[0],429)

if __name__=='__main__':unittest.main()
