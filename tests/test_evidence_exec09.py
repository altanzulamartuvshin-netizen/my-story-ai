"""Focused tests; no real child data, paid calls or source promotion."""
import copy,json,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import evidence_exec09 as evidence
import knowledge, studio, config

class EvidenceTest(unittest.TestCase):
    def test_all_months_route_exactly_to_eligible_cards(self):
        for m in range(132):
            q=evidence.query(m)
            self.assertTrue(q['cards'],m)
            self.assertTrue(all(t['min_months']<=m<=t['max_months'] for t in q['cards']))
            self.assertTrue(all(not t['promotion_allowed'] for t in q['cards']))
            self.assertEqual(q['professional_review'],'NOT_REVIEWED')
            self.assertEqual(q['commercial_readiness'],'NO_GO')
        c=evidence.coverage()
        self.assertEqual(c['covered_routing_bands'],15)
        self.assertEqual(c['commercially_approved_count'],0)

    def test_age_eight_and_scope_abstention(self):
        q=evidence.query(96)
        self.assertEqual(len(q['cards']),5)
        self.assertTrue(all(t['card_id'].startswith('E09-SCHOOL-') for t in q['cards']))
        self.assertEqual(evidence.query(96,card_id='E09-PRE-HELP')['status'],'INSUFFICIENT_EVIDENCE')
        self.assertEqual(evidence.query(36,card_id='does-not-exist')['cards'],[])
        self.assertEqual(evidence.query(23)['cards'][0]['reading_mode'],'CAREGIVER_PRINT_OR_REAL_WORLD')

    def test_visual_stage_not_inferred_from_age(self):
        self.assertNotIn('E09-VIS-CLUTTER',[x['rule_id'] for x in evidence.query(84)['design_rules']])
        self.assertIn('E09-VIS-CLUTTER',[x['rule_id'] for x in evidence.query(84,'GRADE_1_OR_2')['design_rules']])
        self.assertEqual(evidence.query(10)['design_rules'],[])

    def test_invalid_age_and_stage(self):
        for a in [-1,132,True,1.5,'96',None]:
            with self.assertRaises(ValueError):evidence.query(a)
        with self.assertRaises(ValueError):evidence.query(96,'not-a-stage')

    def test_dangling_claim_age_mismatch_and_promotion_rejected(self):
        def rejected(mut):
            p=copy.deepcopy(evidence.load());mut(p)
            with tempfile.TemporaryDirectory() as td:
                f=Path(td)/'evidence.json';f.write_text(json.dumps(p),encoding='utf8')
                with self.assertRaises(ValueError):evidence.load(f)
        rejected(lambda p:p['cards'][0]['claim_ids'].append('MISSING'))
        rejected(lambda p:p['cards'][0].update(max_months=131))
        rejected(lambda p:p['cards'][0].update(promotion_allowed=True))
        rejected(lambda p:p['sources'][0].update(professional_review='REVIEWED'))
        rejected(lambda p:p.update(commercial_readiness='GO'))
        rejected(lambda p:p['age_bands'][1].update(min_months=2))

    def test_seed_and_production_route_unchanged(self):
        before=(Path(__file__).resolve().parents[1]/'research/seed_kb.json').read_bytes()
        evidence.query(96)
        self.assertEqual(knowledge.topics(8),[])
        with self.assertRaises(ValueError):knowledge.topic_for(8,'E09-SCHOOL-TALK')
        self.assertEqual(before,(Path(__file__).resolve().parents[1]/'research/seed_kb.json').read_bytes())
        self.assertFalse(set(knowledge.TOPICS)&{x['card_id'] for x in evidence.load()['cards']})

class HTTPReviewTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.ctx=patch.object(config,'DATA',Path(self.temp.name));self.ctx.start();studio.init()
        studio.LOGIN_LIMIT.reset();studio.SIGNUP_LIMIT.reset()
        studio.create_user('review_admin','synthetic-test-password-admin','admin');studio.create_user('review_user','synthetic-test-password-user')
        self.s=ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);self.port=studio.PORT;studio.PORT=self.s.server_address[1];threading.Thread(target=self.s.serve_forever,daemon=True).start();self.base=f'http://127.0.0.1:{studio.PORT}'
        self.ad='story_session='+studio.login('review_admin','synthetic-test-password-admin');self.cu='story_session='+studio.login('review_user','synthetic-test-password-user')
    def tearDown(self):
        self.s.shutdown();self.s.server_close();studio.PORT=self.port;self.ctx.stop();self.temp.cleanup()
    def get(self,path,cookie=None):
        req=urllib.request.Request(self.base+path,headers={'Cookie':cookie} if cookie else {})
        try:
            with urllib.request.urlopen(req) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    def test_admin_read_only_and_customers_denied(self):
        route='/api/admin/evidence-review'
        self.assertEqual(self.get(route)[0],403);self.assertEqual(self.get(route,self.cu)[0],403)
        code,p=self.get(route,self.ad);self.assertEqual(code,200);self.assertEqual(p['staged_card_count'],20)
        code,p=self.get(route+'?age_months=96',self.ad);self.assertEqual(code,200);self.assertEqual(len(p['cards']),5)
        self.assertFalse(p['promotion_allowed'])
        for q in ['?age_months=132','?age_months=-1','?age_months=','?age_months=96&age_months=36','?nickname=private','?reading_stage=GRADE_1_OR_2']:
            self.assertEqual(self.get(route+q,self.ad)[0],400,q)
        self.assertEqual(self.get('/api/topics?age=8',self.cu)[1]['topics'],[])

if __name__=='__main__':unittest.main()
