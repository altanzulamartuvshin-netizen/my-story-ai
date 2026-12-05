"""Offline contracts only. Synthetic approvals below are discarded, never humans."""
import copy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image
import config, providers, studio, studio_pipeline as pipe
import visual_continuity as vc
import continuity_store as store


def other_story():
    plan={'title':'Зэс дэнлүүний аялал','cover_scene':'A clockwork fox carries a copper lantern',
          'pages':[{'text':t,'scene':s,'location':'Stone courtyard','props':['Copper lantern']} for t,s in (
              ('Үнэг дэнлүүгээ авлаа.','The clockwork fox picks up the unlit lantern.'),
              ('Дэнлүү асаж зам гэрэлтэв.','The lantern lights while the fox walks.'),
              ('Үнэг дэнлүүгээ буцааж тавив.','The fox returns the lantern to the bench.'))]}
    registry=store.seed(plan)
    attrs={'CHARACTER':{'face':'angular clockwork','hair':'copper crest','outfit':'red cape','proportions':'small fox'},
           'OBJECT':{'material':'copper','shape':'hexagonal lantern','color':'copper red'},
           'ENVIRONMENT':{'room':'stone courtyard','window_structure':'arched stone opening','furniture':'stone bench'}}
    catalog={k:{'sha256':vc.digest(k),'verified':True,'provenance_hold':False} for k in ('master','angle','prop','room','cover','page01','page02','page03')}
    for e in registry['entities']:
        e['attributes']=attrs[e['kind']].copy()
        e['prompt_label']={'CHARACTER':'clockwork fox','OBJECT':'copper lantern','ENVIRONMENT':'stone courtyard'}[e['kind']]
        keys=['master','angle'] if e['primary'] else ['prop'] if e['kind']=='OBJECT' else ['room']
        e['references']=[{'asset_key':k,'sha256':catalog[k]['sha256']} for k in keys]
        if e['kind']=='OBJECT':
            e.update(states={'unlit':{},'lit':{'glow':'golden'}},initial_state='unlit',transitions=[{'from':'unlit','to':'lit'},{'from':'lit','to':'unlit'}])
            for i,p in enumerate(registry['pages']):
                p['object_states'][e['entity_id']]='lit' if i==1 else 'unlit'
                p['placements'][e['entity_id']]='carried' if i==1 else 'bench'
                if i:p['allowed_moves']=[{'entity_id':e['entity_id'],'from':'bench' if i==1 else 'carried','to':'carried' if i==1 else 'bench'}]
            registry['cover']['object_states'][e['entity_id']]='lit'
    registry['cover']['source_page_id']='page02'
    approvals={e['entity_id']:{'entity_sha256':vc.digest(e),'actor':'SYNTHETIC_TEST'} for e in registry['entities']}
    approvals['_story']={'story_sha256':vc.story_digest(registry),'actor':'SYNTHETIC_TEST'}
    return plan,registry,approvals,catalog


class ContinuityCore(unittest.TestCase):
    def setUp(self):
        self.plan,self.registry,self.approvals,self.catalog=other_story()
        self.cap=providers.reference_capability('FREE_CF_BOOK')
    def compile(self):return vc.compile_inputs(self.registry,self.plan,self.approvals,self.catalog,self.cap)

    def test_other_story_no_naran_hardcode_cover_separate_and_current_context(self):
        result=self.compile();self.assertFalse(result['declaration_checks'])
        self.assertEqual(len(result['inputs']),4)
        self.assertTrue(all(p['ready'] for p in result['inputs'].values()))
        second=result['inputs']['page02']
        self.assertEqual(second['page']['previous_event']['text'],self.plan['pages'][0]['text'])
        self.assertNotIn(self.plan['pages'][2]['text'],second['prompt'])
        self.assertNotIn(self.plan['pages'][1]['text'],second['prompt'])
        self.assertIn(self.registry['pages'][1]['prompt_action'],second['prompt'])
        self.assertIsNone(result['inputs']['cover']['page']['previous_event'])
        self.assertEqual(result['inputs']['cover']['page']['cover_story_moment'],'page02')
        self.assertFalse(second['generation_authorized']);self.assertEqual(second['identity'],'UNKNOWN')

    def test_forbidden_state_never_positive_or_in_prompt(self):
        forbidden=copy.deepcopy(next(e for e in self.registry['entities'] if e['kind']=='OBJECT'))
        forbidden.update(entity_id='object_live_bird',label='Амьд шувуу',states={'alive':{'shape':'feathered living bird'}},initial_state='alive',transitions=[],references=[])
        self.registry['entities'].append(forbidden)
        for p in [self.registry['cover'],*self.registry['pages']]:p['forbidden_ids']=['object_live_bird']
        result=self.compile()
        for packet in result['inputs'].values():
            self.assertNotIn('alive',packet['prompt']);self.assertNotIn('feathered',packet['prompt'])
            self.assertNotIn('object_live_bird',[e['entity_id'] for e in packet['page']['entities']])
            self.assertEqual(packet['exclusions'][0]['entity_id'],'object_live_bird')
        self.registry['pages'][0]['object_states']['object_live_bird']='alive'
        with self.assertRaises(ValueError):self.compile()

    def test_object_transition_across_absent_page_and_allowed_moves(self):
        self.assertTrue(self.compile()['inputs']['page03']['ready'])
        obj=next(e for e in self.registry['entities'] if e['kind']=='OBJECT')
        obj['transitions']=[]
        checks=self.compile()['declaration_checks']
        self.assertEqual(sum(c['feature']=='state_transition' for c in checks),2)
        self.registry['pages'][1]['allowed_moves']=[]
        self.assertIn('undeclared_placement_change',[c['feature'] for c in self.compile()['declaration_checks']])
        # Removing a page's object does not reset its last known state.
        p=self.registry['pages'][1];key=obj['entity_id'];p['present_ids'].remove(key);p['object_states'].clear();p['placements'].clear()
        self.assertFalse([c for c in self.compile()['declaration_checks'] if c['feature']=='state_transition'])

    def test_reference_missing_stale_overflow_and_unknown_provider_block(self):
        self.approvals.clear();packet=self.compile()['inputs']['page01']
        self.assertFalse(packet['ready']);self.assertTrue(packet['reference_requirements'])
        self.plan,self.registry,self.approvals,self.catalog=other_story()
        self.catalog['master']['sha256']='0'*64
        self.assertIn('STALE',[r['status'] for r in self.compile()['inputs']['page01']['reference_requirements']])
        self.plan,self.registry,self.approvals,self.catalog=other_story()
        self.cap['max_references']=3
        self.assertIn('REFERENCE_CAPACITY_EXCEEDED',self.compile()['inputs']['page01']['blockers'])
        self.cap=providers.reference_capability('LOCAL_FLUX')
        self.assertIn('PROVIDER_REFERENCE_SUPPORT_UNKNOWN',self.compile()['inputs']['page01']['blockers'])

    def test_story_lock_cover_state_material_and_private_narrative_boundaries(self):
        self.approvals.pop('_story')
        self.assertIn('STORY_CONTINUITY_LOCK_PENDING',self.compile()['inputs']['page01']['blockers'])
        obj=next(e for e in self.registry['entities'] if e['kind']=='OBJECT')
        self.registry['cover']['object_states'][obj['entity_id']]='unlit'
        self.assertIn('cover_story_state_mismatch',[r['feature'] for r in self.compile()['declaration_checks']])
        obj['states']['lit']['material']='feathers'
        with self.assertRaises(ValueError):self.compile()

    def test_environment_features_and_allowed_positions_are_independent(self):
        env=next(e for e in self.registry['entities'] if e['kind']=='ENVIRONMENT');key=next(e['entity_id'] for e in self.registry['entities'] if e['kind']=='OBJECT')
        obs=[{'page_id':'page02','image_sha256':self.catalog['page02']['sha256'],'entity_id':env['entity_id'],'feature':'window_structure','value':'square plastic window','source':'AI_ADVISORY_ONLY'},
             {'page_id':'page02','image_sha256':self.catalog['page02']['sha256'],'entity_id':key,'feature':'placement','value':'carried','source':'HUMAN_OBSERVATION'}]
        out=vc.compare_observations(self.registry,'page02',self.catalog['page02']['sha256'],obs)
        self.assertEqual(next(r['status'] for r in out if r['feature']=='window_structure'),'MISMATCH')
        self.assertEqual(next(r['status'] for r in out if r['feature']=='placement'),'MATCH')
        self.assertTrue(any(r['status']=='UNKNOWN' for r in out))
        obs[0]['image_sha256']='0'*64
        out=vc.compare_observations(self.registry,'page02',self.catalog['page02']['sha256'],obs)
        self.assertEqual(next(r['status'] for r in out if r['feature']=='window_structure'),'UNKNOWN')

    def test_conflicting_observations_unknown_and_missing_pixels_not_pass(self):
        key=next(e['entity_id'] for e in self.registry['entities'] if e['kind']=='OBJECT')
        base={'page_id':'page01','image_sha256':self.catalog['page01']['sha256'],'entity_id':key,'feature':'material','source':'AI_ADVISORY_ONLY'}
        out=vc.compare_observations(self.registry,'page01',self.catalog['page01']['sha256'],[base|{'value':'copper'},base|{'value':'paper'}])
        self.assertEqual(next(r['status'] for r in out if r['feature']=='material'),'UNKNOWN')

    def test_localized_draft_preserves_primary_and_every_other_image(self):
        key=next(e['entity_id'] for e in self.registry['entities'] if e['kind']=='OBJECT')
        result=vc.repair_draft(self.registry,self.compile(),'page02',self.catalog,[key],[.2,.2,.5,.6],'a'*64)
        self.assertEqual(result['base_image_sha256'],self.catalog['page02']['sha256'])
        self.assertEqual(len(result['preserve_other_assets_sha256']),len(self.catalog)-1)
        self.assertFalse(result['generation_authorized']);self.assertTrue(result['preserve_outside_edit_region'])
        self.assertIn('BLOCKED_MASKED_EDIT',result['execution'])
        for targets,region in [(['cast_main'],[0,0,1,1]),([key],[.5,0,.2,1]),([key],[float('nan'),0,1,1])]:
            with self.subTest(targets=targets,region=region),self.assertRaises(ValueError):vc.repair_draft(self.registry,self.compile(),'page02',self.catalog,targets,region,'a'*64)

    def test_adapter_wire_reference_roles_resize_and_no_real_post(self):
        p=providers.FreeCloudProvider.__new__(providers.FreeCloudProvider);p.reserve=Mock();p.stop=Mock()
        p.post=Mock(return_value=Mock(status_code=200,headers={},json=lambda:{'success':True,'result':{'image':'eA=='}}))
        with tempfile.TemporaryDirectory() as folder,patch.multiple(config,CF_ACCOUNT='MOCK',CF_TOKEN='MOCK'):
            path=Path(folder)/'ref.png';Image.new('RGB',(1024,1024)).save(path)
            p.edit([path,path],'SYNTHETIC_OFFLINE_TRANSPORT')
            kw=p.post.call_args.kwargs
            self.assertEqual(list(kw['files']),['input_image_0','input_image_1'])
            for _,raw,_ in kw['files'].values():
                with Image.open(io.BytesIO(raw)) as im:self.assertEqual(im.size,(511,511))
        self.assertEqual(self.cap['live_probe'],'NOT_RUN_ZERO_CALL_POLICY')


class ContinuityStorage(unittest.TestCase):
    def setUp(self):
        self.plan,self.registry,self.approvals,self.catalog=other_story()
        self.c=sqlite3.connect(':memory:');self.c.row_factory=sqlite3.Row
        self.c.executescript(Path('migrations/009_visual_continuity.sql').read_text())
        self.admin={'id':'SYNTHETIC_ADMIN','role':'admin'};self.user={'id':'other','role':'customer'}
        self.ctx={'plan':self.plan,'catalog':self.catalog,'contract':None,'mode':'FREE_CF_BOOK','binding':'a'*64,'source_scope':'SYNTHETIC'}
        self.patch=patch.object(store,'context',return_value=self.ctx);self.patch.start()
    def tearDown(self):self.patch.stop();self.c.close()
    def write(self,body):
        with self.c:return store.update(self.c,self.admin,'synthetic',body,1)
    def test_save_approve_reload_cas_and_attribute_edit_revokes_only_changed_lock(self):
        body={'action':'save','version':0,'binding_sha256':'a'*64,'registry':self.registry}
        result=self.write(body);self.assertEqual(result['version'],1)
        for entity in self.registry['entities']:
            result=self.write({'action':'approve','version':result['version'],'binding_sha256':'a'*64,'entity_id':entity['entity_id'],'confirm_reference_and_traits':True})
        self.assertTrue(all(s=='APPROVED_DECLARATION' for s in result['lock_status'].values()))
        self.assertEqual(result['story_lock_status'],'PENDING')
        result=self.write({'action':'approve_story','version':result['version'],'binding_sha256':'a'*64,'confirm_story_continuity':True})
        self.assertEqual(result['story_lock_status'],'APPROVED_DECLARATION')
        self.assertTrue(result['compiled']['inputs']['page02']['ready'])
        self.assertEqual(store.view(self.c,self.admin,'synthetic'),result)
        with self.assertRaises(ValueError):self.write(body)
        self.registry['entities'][0]['attributes']['outfit']='blue cape'
        updated=self.write(body|{'version':result['version']})
        self.assertEqual(updated['lock_status']['cast_main'],'PENDING')
        self.assertEqual(list(updated['lock_status'].values()).count('APPROVED_DECLARATION'),2)
        self.assertEqual(updated['story_lock_status'],'APPROVED_DECLARATION')
        self.registry['pages'][1]['prompt_action']='A reviewed different action.'
        revised=self.write(body|{'version':updated['version']})
        self.assertEqual(revised['story_lock_status'],'PENDING')
    def test_admin_only_unknown_traits_provenance_and_stale_plan_fail_closed(self):
        with self.assertRaises(PermissionError):store.update(self.c,self.user,'synthetic',{},1)
        self.registry['entities'][0]['attributes']['face']='UNKNOWN'
        result=self.write({'action':'save','version':0,'binding_sha256':'a'*64,'registry':self.registry})
        with self.assertRaises(ValueError):self.write({'action':'approve','version':1,'binding_sha256':'a'*64,'entity_id':'cast_main','confirm_reference_and_traits':True})
        self.ctx['binding']='b'*64
        with self.assertRaises(ValueError):store.view(self.c,self.admin,'synthetic')


class PipelineBoundary(unittest.TestCase):
    def test_approved_input_reaches_scene_transport_and_receipt_without_real_inference(self):
        plan,registry,approvals,catalog=other_story()
        order={'id':'a'*32,'revision':1,'mode':'FREE_CF_BOOK','models':list(config.model_identity('FREE_CF_BOOK')),
               'continuity_policy':vc.POLICY,'assets':{},'plan':plan,
               'style_lock':pipe.style_lock_record('A','a'*64)}
        ctx={'plan':plan,'catalog':catalog,'contract':None,'mode':'FREE_CF_BOOK','binding':'a'*64,'source_scope':'SYNTHETIC'}
        with tempfile.TemporaryDirectory() as folder,patch.object(config,'DATA',Path(folder)):
            studio.init()
            with studio.db() as c:c.execute('INSERT INTO continuity_registries VALUES (?,?,?,?,?,?,?)',('order_'+order['id'],1,'a'*64,json.dumps(registry),json.dumps(approvals),'SYNTHETIC',1))
            ref=Path(folder)/'ref.png';Image.new('RGB',(64,64),'green').save(ref)
            output=Path(folder)/'synthetic-output.png';output.write_bytes(ref.read_bytes())
            p=type('MockModel',(),{'last_request_meta':None,'edit':Mock(return_value=ref.read_bytes())})()
            def fake_put(o,key,raw,refs,persist=False):
                o['assets'][key]={'sha256':pipe.engine.digest(raw)};return output
            with patch.object(store,'order_context',return_value=ctx),patch.object(pipe,'validated_asset',return_value=ref),patch.object(pipe.engine,'put',side_effect=fake_put),patch.object(pipe.engine,'save'):
                inputs=store.pipeline_inputs(order,['page02'])
                pipe.produce(order,'page02',p,[],'UNLOCKED PROMPT MUST BE REPLACED')
                refs,prompt=p.edit.call_args.args
                self.assertEqual(len(refs),4);self.assertNotIn('UNLOCKED PROMPT',prompt)
                self.assertIn('CURRENT_SCENE_DATA',prompt);self.assertNotIn(plan['pages'][1]['text'],prompt)
                self.assertEqual(order['image_receipts'][0]['continuity']['registry_sha256'],vc.digest(registry))
                self.assertEqual(order['assets']['page02']['continuity_registry_sha256'],vc.digest(registry))
                # A new lock version may not reuse artwork generated under the old input.
                registry['pages'][1]['prompt_action']='Different curated action.'
                approvals['_story']['story_sha256']=vc.story_digest(registry)
                with studio.db() as c:c.execute('UPDATE continuity_registries SET registry=?,approvals=?',(json.dumps(registry),json.dumps(approvals)))
                with self.assertRaises(ValueError):store.pipeline_inputs(order,['page02'])

    def test_new_studio_order_has_server_owned_mandatory_policy(self):
        import test_live_book_factory as factory
        fixture=factory.BookFactory();fixture.setUp()
        try:
            result,_=fixture.order();row=studio.get_order(fixture.user,result['id'])
            current=pipe.engine.load(result['id'],row['engine_token'])
            self.assertEqual(current['continuity_policy'],vc.POLICY)
            with self.assertRaises(ValueError):store.pipeline_inputs(current,['cover','page01'])
            self.assertEqual(len(fixture.calls),1)  # Mock text draft only; zero image calls.
        finally:fixture.tearDown()

    def test_new_policy_blocks_before_capacity_provider_receipt_or_state_write(self):
        plan,_,_,_=other_story()
        order={'id':'a'*32,'mode':'FREE_CF_BOOK','continuity_policy':vc.POLICY,'assets':{},'plan':plan,'state':'APPROVED',
               'approval':{'revision':1,'master_sha256':'x','angle_sha256':'x','plan_sha256':'x','cover_sha256':'x','sample_sha256':'x'},
               'revision':1,'style_lock':{'id':'A','sample_sha256':'x'}}
        with tempfile.TemporaryDirectory() as folder,patch.object(config,'DATA',Path(folder)):
            studio.init()
            image=Path(folder)/'image';image.write_bytes(b'image');sha=pipe.engine.digest(b'image')
            for field in ('master_sha256','angle_sha256','cover_sha256','sample_sha256'):order['approval'][field]=sha
            order['style_lock']['sample_sha256']=sha
            with patch.object(pipe.engine,'load',return_value=order),patch.object(pipe.engine,'generation_guard'),patch.object(pipe,'locked_style',return_value=('style','identity')),patch.object(pipe,'validated_asset',return_value=image),patch.object(pipe.engine,'story_ready',return_value=True),patch.object(pipe.engine,'book_preview_ready',return_value=True),patch.object(pipe.engine,'asset',return_value=image),patch.object(pipe.engine,'story_digest',return_value='x'),patch.object(pipe.engine,'capacity') as capacity,patch.object(pipe,'provider') as provider,patch.object(pipe.engine,'save') as save:
                with self.assertRaises(ValueError):pipe.build_book(order['id'],'SYNTHETIC')
                capacity.assert_not_called();provider.assert_not_called();save.assert_not_called()
            p=Mock()
            with patch.object(pipe.engine,'save') as save, self.assertRaises(ValueError):pipe.produce(order,'page01',p,[],'bypass attempt')
            p.edit.assert_not_called();p.generate.assert_not_called();save.assert_not_called()
            self.assertNotIn('image_receipts',order)


if __name__=='__main__':unittest.main()
