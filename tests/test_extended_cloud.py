"""13-page private cloud contract. Fake text and image responses only."""
import copy
import json
import unittest
from unittest.mock import patch
from pypdfium2 import PdfDocument
import config, engine, studio, knowledge, live_drafts, character_qa
import test_live_book_factory as factory
from test_own_story import TEXTS


# Reuse the isolated setup and helpers without inheriting its test cases.
class ExtendedCloud(unittest.TestCase):
    setUp=factory.BookFactory.setUp
    tearDown=factory.BookFactory.tearDown
    draft=factory.BookFactory.draft
    order=factory.BookFactory.order
    job=factory.BookFactory.job
    legacy_checkpoint=factory.BookFactory.legacy_checkpoint

    def extended_child(self):
        self.child=studio.child_add(self.user,{'nickname':'ЗохиомолНууц','age':4,'consent':True,'fictional':True,
            'questionnaire':{'age_months':48,'profile_mode':'description','guardian':True,
            'local_processing_consent':True,'pages':13,'hair_color':'brown','hair_style':'curly','appearance':'LOCAL NOTE ONLY'}})

    def remote(self,url,**kw):
        if not url.endswith('/chat/completions'):return factory.BookFactory.remote(self,url,**kw)
        self.calls.append((url,kw))
        p=kw['json']['response_format']['json_schema']['properties']['ideas']['items']['properties']['pages']
        count=p['minItems'];self.assertEqual(count,p['maxItems'])
        plans=[]
        for i in range(3):
            idea=knowledge.plan(live_drafts.HERO,3,'RECON-HELP',i,interior_pages=count)
            if count==12:
                for page in idea['pages']:page['props']=[('colored pencils','watering can','toy blocks')[i]]
            plans.append(idea|{'summary':f'БААТАР тусламж хүсэх {i+1} дахь адал явдалд гарлаа.'})
        return factory.Resp({'model':config.CF_TEXT_MODEL,'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'ideas':plans},ensure_ascii=False)}}],'usage':{'prompt_tokens':300,'completion_tokens':2500,'total_tokens':2800}})

    def test_extended_flag_and_budget_gate_before_text(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',False):
            with self.assertRaises(ValueError):self.draft()
        with patch.multiple(config,EXTENDED_CLOUD_PILOT=True,IMAGE_LIMIT=17):
            with self.assertRaises(ValueError):self.draft()
        self.assertEqual(self.calls,[])
        with studio.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM live_drafts').fetchone()[0],0)
        with engine.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM usage').fetchone()[0],0)

    def test_schema_and_cached_page_count(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            d=self.draft();self.assertEqual(d['draft_id'],self.draft()['draft_id']);self.assertEqual(len(self.calls),1)
            p=self.calls[0][1]['json'];schema=p['response_format']['json_schema']['properties']['ideas']['items']['properties']['pages']
            self.assertEqual(schema['minItems'],12);self.assertEqual(set(schema['items']['required']),{'text','scene','emotion','location','props'})
            self.assertEqual(live_drafts.schema_for(9)['properties']['ideas']['items']['properties']['pages']['minItems'],9)
            self.assertNotIn(self.child['nickname'],json.dumps(p,ensure_ascii=False));self.assertNotIn('LOCAL NOTE ONLY',json.dumps(p,ensure_ascii=False))
            with studio.db() as c:
                row=c.execute('SELECT plans FROM live_drafts WHERE id=?',(d['draft_id'],)).fetchone();plans=json.loads(row[0]);bad=copy.deepcopy(plans);bad[0]['pages'].pop()
                c.execute('UPDATE live_drafts SET plans=? WHERE id=?',(json.dumps(bad),d['draft_id']))
            with self.assertRaises(ValueError):self.draft()
            with self.assertRaises(ValueError):self.order()
            self.assertEqual(len(self.calls),1)

    def test_complete_13p_contract_and_approved_preview_reuse(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            o,_=self.order();self.legacy_checkpoint(o);i=o['id'];self.assertEqual(len(o['plan']['pages']),12)
            self.assertEqual(o['draft_receipt']['interior_pages'],12);self.assertEqual(o['budget']['nominal_image_tasks'],18)
            o=self.job(o,'styles');self.assertEqual(len(self.calls),4)
            o=self.job(o,'style:B');self.assertEqual(len(self.calls),6)
            o=studio.action(self.user,i,{'action':'approve','approve':True,'revision':o['revision'],'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}})
            with self.assertRaises(ValueError):studio.queue(self.user,i,'preview_book',{'confirm_api_calls':True})
            o=studio.action(self.user,i,{'action':'approve_story','story_sha256':o['story_sha256']});o=self.job(o,'preview_book');self.assertEqual(o['state'],'BOOK_PREVIEW_READY');self.assertEqual(len(self.calls),9)
            r=studio.get_order(self.user,i);raw=engine.load(i,r['engine_token']);preview={k:raw['assets'][k]['sha256'] for k in ('cover','page01','page02')}
            with self.assertRaises(ValueError):studio.action(self.user,i,{'action':'approve_book_preview','preview_sha256':'wrong'})
            with self.assertRaises(ValueError):studio.action(self.user,i,{'action':'approve_book_preview','preview_sha256':o['preview_sha256']})
            o=studio.action(self.user,i,{'action':'approve_book_preview','preview_sha256':o['preview_sha256'],'visual_review':True})
            with self.assertRaises(ValueError):studio.queue(self.user,i,'build',{'confirm_api_calls':True})
            studio.action(self.admin,i,{'action':'authorize_pilot','confirm_test_only':True});o=self.job(o,'build')
            self.assertEqual(o['state'],'BOOK_REVIEW');self.assertEqual(len(self.calls),19);self.assertEqual(len(o['image_receipts']),18)
            self.assertTrue(o['quality']['technical_pass']);self.assertEqual(o['quality']['visual_status'],'NOT_REVIEWED')
            raw=engine.load(i,r['engine_token']);self.assertEqual({k:raw['assets'][k]['sha256'] for k in preview},preview)
            with PdfDocument(engine.root(raw)/'book.pdf') as pdf:self.assertEqual(len(pdf),13)
            with PdfDocument(engine.root(raw)/'print.pdf') as pdf:self.assertEqual(len(pdf),13)
            self.assertEqual(o['budget']['image_attempt_cap_remaining'],2)
            for _,kw in self.calls[1:]:
                prompt=kw['data']['prompt'] if 'data' in kw else kw['files']['prompt'][1]
                self.assertNotIn(self.child['nickname'],prompt);self.assertNotIn('LOCAL NOTE ONLY',prompt)
            self.assertNotIn('input_image_0',self.calls[1][1]['files'])
            self.assertEqual(o['image_receipts'][0]['transport']['estimated_neurons'],104.2)
            for _,kw in self.calls[7:]:
                self.assertIn('Current scene data:',kw['data']['prompt']);self.assertIn('ONE identical child',kw['data']['prompt'])
            with self.assertRaises(ValueError):studio.action(self.admin,i,{'action':'finish_live','confirm_pilot_only':True,'review_digest':o['review_digest'],'review':{}})
            self.assertEqual(studio.order_view(self.user,i)['state'],'BOOK_REVIEW')

    def test_cloud_manuscript_sends_only_opted_in_art_directions(self):
        self.extended_child()
        scenes=[f'Fictional child handling a paper bird in scene {i}.' for i in range(1,13)]
        body=self.req | {'child_id':self.child['id'],'idea':0,'mode':'FREE_CF_BOOK',
                         'idempotency':'manuscript-cloud-test','own_story':{
                             'title':'Наран ба цаасан шувуу','texts':TEXTS,
                             'cover_scene':'The fictional child smiles by a paper bird.',
                             'scenes':scenes,'rights_confirmed':True}}
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            with self.assertRaises(ValueError):studio.order_add(self.user,body)
            body['cloud_illustration_consent']=True
            with self.assertRaises(ValueError):
                studio.order_add(self.user,body | {'own_story':body['own_story'] | {'scenes':TEXTS}})
            order=studio.order_add(self.user,body)
            self.legacy_checkpoint(order)  # Preserve the pre-W08 manuscript transport regression.
            self.assertIsNone(order['draft_receipt'])
            self.assertEqual(self.calls,[])
            order=self.job(self.job(order,'styles'),'style:B')
            order=studio.action(self.user,order['id'],{'action':'approve','approve':True,'revision':order['revision'],
                'preview_review':{'source_match':True,'same_character':True,'safe':True,'story_sample':True}})
            order=studio.action(self.user,order['id'],{'action':'approve_story','story_sha256':order['story_sha256']})
            order=self.job(order,'preview_book')
            self.assertEqual([page['text'] for page in order['plan']['pages']],TEXTS)
            self.assertEqual(len(self.calls),8)
            for url,kwargs in self.calls:
                self.assertTrue(url.endswith(config.CF_MODEL))
                prompt=kwargs['data']['prompt'] if 'data' in kwargs else kwargs['files']['prompt'][1]
                for private in [body['own_story']['title'],self.child['nickname'],*TEXTS]:
                    self.assertNotIn(private,prompt)
            self.assertIn(scenes[0],self.calls[-2][1]['data']['prompt'])
            self.assertIn(scenes[1],self.calls[-1][1]['data']['prompt'])
            self.assertNotIn(scenes[2],self.calls[-1][1]['data']['prompt'])

    def test_revoked_flag_rechecks_queued_job(self):
        self.extended_child()
        with patch.object(config,'EXTENDED_CLOUD_PILOT',True):
            o,_=self.order();studio.queue(self.user,o['id'],'styles',{'confirm_api_calls':True})
        with patch.object(config,'EXTENDED_CLOUD_PILOT',False):self.assertTrue(studio.work_one())
        self.assertEqual(studio.order_view(self.user,o['id'])['job']['state'],'FAILED');self.assertEqual(len(self.calls),1)

if __name__=='__main__':unittest.main()
