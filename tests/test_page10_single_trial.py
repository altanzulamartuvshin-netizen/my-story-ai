"""Offline W12 software safety only. All provider responses/approvals are discarded fixtures."""
import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from PIL import Image
import requests
import character_qa
import config
import engine
import page10_trial as trial
import providers
import reference_sheets
import studio_pipeline


class Response:
    status_code=200
    headers={'cf-ray':'offline-fixture'}
    def __init__(self,payload):self.payload=payload
    def json(self):return self.payload


class AuthorizationBytes(unittest.TestCase):
    def test_exact_canonical_authorization_bytes_are_pinned(self):
        raw=trial.AUTH_FILE.read_bytes()
        self.assertNotIn(b'\r\n',raw)
        self.assertEqual(trial.sha(raw),trial.AUTH_SHA)
        self.assertEqual(trial.authorization()['original_order_ceiling_authorized'],21)

    def test_modified_authorization_is_not_an_execution_grant(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'authorization.json';file.write_bytes(trial.AUTH_FILE.read_bytes()+b' ')
            with mock.patch.object(trial,'AUTH_FILE',file):
                with self.assertRaisesRegex(ValueError,'authorization changed'):trial.authorization()


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.data=self.root/'data';self.data.mkdir()
        for name,value in {'DATA':self.data,'LIVE':True,'FREE_CONFIRMED':True,'PRIVATE_FLUX_PILOT':True,
            'EXTENDED_CLOUD_PILOT':True,'CF_ACCOUNT':'b'*32,'CF_TOKEN':'offline-fixture-token',
            'IMAGE_LIMIT':30,'MAX_ORDER_IMAGES':20}.items():
            p=mock.patch.object(config,name,value);p.start();self.addCleanup(p.stop)
        for name,value in {'ROOT':self.root,'AUTHORITATIVE_DATA':self.data,'ACCOUNT_REF':trial.sha(config.CF_ACCOUNT.encode())}.items():
            p=mock.patch.object(trial,name,value);p.start();self.addCleanup(p.stop)
        engine.init();self.id='a'*32;self.private=self.data/'private'/self.id;self.private.mkdir(parents=True)
        photo=engine.normalized(providers.fixture_art('master',0));(self.private/'photo-1.png').write_bytes(photo)
        self.order={'id':self.id,'state':'BOOK_REVIEW','mode':'FREE_CF_BOOK','models':list(config.model_identity('FREE_CF_BOOK')),
            'revision':2,'synthetic_only':True,'external_consent':True,'cloud_illustration_consent':True,'story_origin':'USER_WRITTEN',
            'reference_kind':'description','personalization':{'mode':'description','fictional':True,'source_asset_ids':[]},
            'photo_count':1,'source_hashes':[trial.sha(photo)],'cost_attempts':{'image':20,'text':0},
            'plan':{'title':'Offline fictional fixture','cover_scene':'Fictional craft story','pages':[{'text':'Хуудас '+str(i),'scene':'Fictional action'} for i in range(1,13)]},
            'assets':{},'image_receipts':[],'quality':{'visual_status':'NOT_REVIEWED'},'release_class':'PILOT_ONLY'}
        keys=['styleA','styleB','styleC','master','angle','cover',*(f'page{i:02d}' for i in range(1,13))]
        for i,key in enumerate(keys):
            b=io.BytesIO();Image.new('RGB',(1024,1024),(40+i*7,90,140)).save(b,'PNG');raw=b.getvalue()
            path=self.private/(key+'.png');path.write_bytes(raw)
            meta={'file':path.name,'sha256':trial.sha(raw),'models':self.order['models'],'reference_sha256':[], 'receipt_id':'fixture-'+key,'generation_revision':2}
            self.order['assets'][key]=meta
            self.order['image_receipts'].append({'asset':key,'status':'ASSET_VALIDATED','receipt_id':meta['receipt_id'],
                'asset_sha256':meta['sha256'],'reference_sha256':[],'revision':2,'requested_model':config.CF_MODEL})
        for key in ('preview','book'):
            raw=('discarded-'+key).encode();(self.private/(key+'.pdf')).write_bytes(raw)
            self.order['assets'][key]={'file':key+'.pdf','sha256':trial.sha(raw)}
        self.order['image_receipts'] += [{'status':'ASSET_VALIDATED','asset':'superseded','receipt_id':'fixture-history-'+str(i)} for i in range(2)]
        self.order['style_lock']=studio_pipeline.style_lock_record('A',self.order['assets']['styleA']['sha256'])
        plan_sha=engine.story_digest(self.order)
        self.order['approval']={'revision':2,'master_sha256':self.order['assets']['master']['sha256'],
            'angle_sha256':self.order['assets']['angle']['sha256'],'plan_sha256':plan_sha}
        self.order['story_approval_sha256']=plan_sha
        self.order['preview_approval_sha256']=self.order['preview_visual_review_sha256']=self.order['assets']['preview']['sha256']
        self.order['review_digest']=character_qa.review_digest(self.order)
        self.scope={'original_order_ref_sha256':trial.sha(self.id.encode()),'revision':2,'original_plan_sha256':plan_sha,
            'original_review_digest':self.order['review_digest'],'base_image_sha256':self.order['assets']['page10']['sha256'],
            'provider':config.CF_MODEL,'page_id':'page10','previous_attempts':20,'original_order_ceiling_authorized':21,
            'max_new_image_attempts':1,'retries':0,'paid_budget_usd':0,'full_scene_candidate_allowed':True}
        p=mock.patch.object(trial,'authorization',return_value=self.scope);p.start();self.addCleanup(p.stop)
        with engine.db() as c:
            c.execute('INSERT INTO orders VALUES (?,?,?,?)',(self.id,'offline-token-hash','BOOK_REVIEW',json.dumps(self.order)))
            c.executemany("INSERT INTO usage(order_id,kind,created) VALUES (?,'image',1)",[(self.id,)]*20)
        self.history=self.usage()
        folder=self.root/'EVIDENCE';folder.mkdir()
        panels=[{'entity_ids':['cast_child'],'asset_key':k,'source_sha256':self.order['assets'][k]['sha256'],
            'source_size':[1024,1024],'crop':[300,16,750,1016],'focus_box':[340,48,700,400],
            'approval_scope':'HISTORICAL_OWNER_APPROVED_MASTER_ANGLE'} for k in ('master','angle')]
        spec=reference_sheets.plan(panels,[])['sheets'][0]
        sheet=reference_sheets.render(spec,lambda k:engine.asset(self.order,k).read_bytes(),folder)
        self.refs=[{'entity_id':'cast_child','file':'EVIDENCE/'+sheet['file'],'file_sha256':sheet['sheet_sha256'],
            'wire_sha256':sheet['provider_wire_sha256'],'wire_size':[511,511],
            'sources':[{'asset_key':k,'sha256':self.order['assets'][k]['sha256']} for k in ('master','angle')],'panels':panels}]
        for n,entity in enumerate(('place_workroom','object_paper_bird')):
            crop=[0,0,300,600] if n==0 else [600,280,900,560]
            with Image.open(engine.asset(self.order,'cover')) as source:
                path=folder/(entity+'.png');source.crop(crop).save(path,'PNG')
            wire=providers.reference_png(path)
            with Image.open(io.BytesIO(wire)) as im:size=list(im.size)
            self.refs.append({'entity_id':entity,'file':'EVIDENCE/'+path.name,'file_sha256':trial.sha(path.read_bytes()),
                'wire_sha256':trial.sha(wire),'wire_size':size,'sources':[{'asset_key':'cover','sha256':self.order['assets']['cover']['sha256']}],'crop':crop})
        approval={'status':'APPROVED_FOR_W12_TRIAL','owner_message_ref':'DISCARDED_SYNTHETIC_UNIT_TEST_ONLY',
            'original_plan_sha256':plan_sha,'exact_reference_wire_sha256':[r['wire_sha256'] for r in self.refs],
            'child_exact_511_readback':True,'packed_sheet_transport_trial_approved':True,'cover_master_only_hold_acknowledged':True,'partial_room_and_repair_detail_unknown_acknowledged':True}
        self.packet=trial.compile_packet(self.order,self.refs,approval)
        p=mock.patch('page10_trial.requests.get',return_value=Response({'success':True,'result':{'status':'active'}}));self.get=p.start();self.addCleanup(p.stop)
        p=mock.patch('page10_trial.provider_usage.check_flux_quota',return_value={'account_neurons_today':0,'pilot_remaining_after_local_margin':5000});self.quota=p.start();self.addCleanup(p.stop)
        p=mock.patch('page10_trial.requests.Session.send',side_effect=self.success);self.send=p.start();self.addCleanup(p.stop)

    def usage(self):
        with engine.db() as c:return [tuple(r) for r in c.execute('SELECT * FROM usage ORDER BY id')]

    def current(self):
        with engine.db() as c:return json.loads(c.execute('SELECT data FROM orders WHERE id=?',(self.id,)).fetchone()[0])

    def run_trial(self,order=None,packet=None,role='admin'):
        o=order or self.order
        return trial.execute({'role':role},{'id':o['id'],'payment_state':'PILOT_AUTHORIZED'},o,packet or self.packet)

    def success(self,prepared,**kwargs):
        self.assertFalse(kwargs['allow_redirects'])
        self.assertEqual(len(self.usage()),21)
        with engine.db() as c:
            row=c.execute('SELECT status,receipt FROM page10_single_trials').fetchone()
            self.assertEqual(row['status'],'RESERVED_UNKNOWN')
            self.assertEqual(json.loads(row['receipt'])['multipart_body_sha256'],trial.sha(prepared.body))
        b=io.BytesIO();Image.new('RGB',(1024,1024),'gold').save(b,'PNG')
        return Response({'success':True,'result':{'image':base64.b64encode(b.getvalue()).decode(),'usage':{'neurons':120.31}}})

    def test_success_append_only_and_repeat_blocked(self):
        before={k:engine.asset(self.order,k).read_bytes() for k in self.order['assets']}
        receipt=self.run_trial();current=self.current()
        self.assertEqual(receipt['status'],'ASSET_VALIDATED_CANDIDATE')
        self.assertEqual(current['cost_attempts']['image'],21)
        self.assertEqual(current['image_receipts'][:20],self.order['image_receipts'])
        self.assertEqual(current['assets'],self.order['assets'])
        self.assertEqual(current['approval'],self.order['approval'])
        self.assertEqual(current['review_digest'],self.order['review_digest'])
        self.assertEqual(current['quality']['visual_status'],'NOT_REVIEWED')
        self.assertEqual(self.usage()[:20],self.history)
        self.assertTrue(all(engine.asset(current,k).read_bytes()==v for k,v in before.items()))
        with self.assertRaises(ValueError):self.run_trial(current)
        self.assertEqual(self.send.call_count,1)
        self.assertEqual(config.MAX_ORDER_IMAGES,20)

    def test_timeout_consumes_attempt_and_no_retry_after_restart(self):
        self.send.side_effect=requests.Timeout('discarded offline timeout')
        with self.assertRaises(providers.ProviderStop):self.run_trial()
        self.assertEqual(len(self.usage()),21)
        self.assertEqual(self.usage()[:20],self.history)
        with engine.db() as c:self.assertEqual(c.execute('SELECT status FROM page10_single_trials').fetchone()[0],'FAILED_OR_UNKNOWN')
        with self.assertRaises(ValueError):self.run_trial(self.current())
        self.assertEqual(self.send.call_count,1)

    def test_concurrent_calls_only_one_transmits(self):
        def attempt():
            try:return self.run_trial()['status']
            except ValueError:return 'HELD'
        with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(lambda _:attempt(),range(2)))
        self.assertEqual(sorted(outcomes),['ASSET_VALIDATED_CANDIDATE','HELD'])
        self.assertEqual(self.send.call_count,1)
        self.assertEqual(len(self.usage()),21)

    def test_global_cap_not_extended(self):
        with mock.patch.object(config,'IMAGE_LIMIT',20):
            with self.assertRaisesRegex(ValueError,'global headroom'):self.run_trial()
        self.assertEqual(self.usage(),self.history);self.send.assert_not_called()

    def test_pending_reference_approval_makes_no_call_or_reservation(self):
        p=copy.deepcopy(self.packet);p['request']['operator_reference_approval']['status']='PENDING';p['request_sha256']=trial.digest(p['request'])
        with self.assertRaisesRegex(ValueError,'approval pending'):self.run_trial(packet=p)
        self.assertEqual(self.usage(),self.history);self.send.assert_not_called();self.get.assert_not_called()

    def test_wrong_order_customer_and_snapshot_runtime_rejected(self):
        other=copy.deepcopy(self.order);other['id']='c'*32
        with self.assertRaisesRegex(ValueError,'different order'):self.run_trial(other)
        with self.assertRaises(PermissionError):self.run_trial(role='customer')
        with mock.patch.object(trial,'AUTHORITATIVE_DATA',self.root/'another-runtime'):
            with self.assertRaisesRegex(ValueError,'authoritative'):self.run_trial()
        self.assertEqual(self.usage(),self.history);self.send.assert_not_called()

    def test_tampered_request_or_source_rejected(self):
        p=copy.deepcopy(self.packet);p['request']['prompt']+=' tampered'
        with self.assertRaisesRegex(ValueError,'request/constraints'):self.run_trial(packet=p)
        path=engine.asset(self.order,'page10');path.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.run_trial()
        self.assertEqual(self.usage(),self.history);self.send.assert_not_called()

    def test_model_account_token_or_quota_failure_never_sends(self):
        with mock.patch.object(config,'CF_MODEL','unapproved-model'):
            with self.assertRaises(ValueError):self.run_trial()
        with mock.patch.object(config,'CF_ACCOUNT','d'*32):
            with self.assertRaises(ValueError):self.run_trial()
        self.get.return_value=Response({'success':True,'result':{'status':'disabled'}})
        with self.assertRaises(ValueError):self.run_trial()
        self.get.return_value=Response({'success':True,'result':{'status':'active'}})
        self.quota.side_effect=ValueError('quota unavailable')
        with self.assertRaises(ValueError):self.run_trial()
        self.assertEqual(self.usage(),self.history);self.send.assert_not_called()

    def test_scoped_grant_does_not_change_ordinary_reserve(self):
        with self.assertRaisesRegex(ValueError,'Configured API call limit'):engine.reserve(self.order,'image')
        self.assertEqual(len(self.usage()),20)
        self.run_trial()
        with self.assertRaisesRegex(ValueError,'Configured API call limit'):engine.reserve(self.current(),'image')
        self.assertEqual(len(self.usage()),21)
        self.assertEqual(config.MAX_ORDER_IMAGES,20)

    def test_input_locks_and_child_source_mapping_cannot_be_replaced(self):
        changed=copy.deepcopy(self.packet)
        changed['request']['locks']['anatomy']['legs']=3
        changed['request_sha256']=trial.digest(changed['request'])
        with self.assertRaisesRegex(ValueError,'request/constraints'):self.run_trial(packet=changed)
        refs=copy.deepcopy(self.refs);refs[0]['panels'][0]['asset_key']='cover'
        p=trial.compile_packet(self.order,refs,self.packet['request']['operator_reference_approval'])
        with self.assertRaisesRegex(ValueError,'source/entity mapping'):self.run_trial(packet=p)
        self.assertEqual(self.usage(),self.history);self.send.assert_not_called()

    def test_fresh_app_token_and_existing_quota_guard_are_used(self):
        self.run_trial()
        self.get.assert_called_once()
        args,kwargs=self.get.call_args
        self.assertEqual(args[0],'https://api.cloudflare.com/client/v4/user/tokens/verify')
        self.assertEqual(kwargs['headers']['Authorization'],'Bearer '+config.CF_TOKEN)
        self.assertFalse(kwargs['allow_redirects'])
        self.quota.assert_called_once()
        self.assertEqual(self.quota.call_args.args[2],125.68)

    def test_review_only_studio_still_rejects_generation_posts(self):
        import acceptance_runtime
        self.assertFalse(acceptance_runtime.allowed_post('/api/orders/'+self.id+'/action'))
        self.assertFalse(acceptance_runtime.allowed_post('/api/admin/page10-trial'))

    def test_admin_action_requires_current_hash_and_bounded_body(self):
        path=self.root/'manifest.json';path.write_text(json.dumps(self.packet),encoding='utf-8')
        with mock.patch.object(trial,'MANIFEST_FILE',path),mock.patch.object(trial,'execute',return_value={'candidate_only':True}) as execute:
            body={'action':'execute_page10_single_trial','request_sha256':self.packet['request_sha256']}
            with self.assertRaises(PermissionError):trial.admin_action({'role':'customer'},{},self.order,body)
            with self.assertRaises(ValueError):trial.admin_action({'role':'admin'},{},self.order,body|{'request_sha256':'0'*64})
            with self.assertRaises(ValueError):trial.admin_action({'role':'admin'},{},self.order,body|{'private_note':'must not reach provider'})
            execute.assert_not_called()
            self.assertTrue(trial.admin_action({'role':'admin'},{},self.order,body)['candidate_only'])
            execute.assert_called_once()

    def test_read_only_comparison_is_admin_only_and_never_fakes_output(self):
        with self.assertRaises(PermissionError):trial.comparison_html({'role':'customer'},self.order)
        before=trial.comparison_html({'role':'admin'},self.order).decode()
        self.assertIn('NOT_GENERATED',before)
        self.assertEqual(before.count('data:image/png;base64,'),1)
        self.assertEqual(self.usage(),self.history)
        self.run_trial()
        after=trial.comparison_html({'role':'admin'},self.current()).decode()
        self.assertEqual(after.count('data:image/png;base64,'),2)
        self.assertIn('UNKNOWN',after)
        self.assertIn('PENDING',after)


if __name__=='__main__':unittest.main()
