"""Fail-closed description-only boundary; generated fixtures, no real AI calls."""
import base64
import copy
import os
import pathlib
import subprocess
import sys
import unittest
from unittest.mock import patch

import config, engine, providers, server, studio, studio_pipeline
from test_exec06 import Base
from test_personalization05 import artificial_reference


class DescriptionBoundary(Base):
    def fields(self, **extra):
        return {'mode':'DEMO_FIXTURE','nickname':'Synthetic','age':4,'theme':'Forest',
                'outfit':'Green coat','consent':True,'synthetic_only':True,**extra}

    def test_environment_cannot_open_photo_mode(self):
        self.assertTrue(config.DESCRIPTION_ONLY)
        for value in ('0','1','false',''):
            env={**os.environ,'STORY_DESCRIPTION_ONLY':value}
            result=subprocess.check_output([sys.executable,'-c','import config; print(config.DESCRIPTION_ONLY, config.real_local_ready())'],env=env,text=True)
            self.assertEqual(result.strip(),'True False')

    def test_engine_new_and_upload_fail_before_mutation(self):
        with patch.object(config,'ready',return_value=True),patch.object(config,'real_local_ready',return_value=True):
            for fields in (self.fields(synthetic_only=False),self.fields(mode='LOCAL_QWEN',reference_kind='photo',synthetic_only=False)):
                with self.assertRaises(ValueError):engine.new(fields)
            o=engine.new(self.fields(mode='FREE_CLOUD_TEMPLATE',external_consent=True,adult_operator=True))
        i,t=o['id'],o['token'];before=engine.load(i,t)
        encoded=base64.b64encode(artificial_reference()).decode()
        for body in ({'data':encoded,'synthetic_confirmed':True},{'fixture':True,'data':encoded}):
            with self.assertRaises(ValueError):engine.upload(i,t,body)
        self.assertEqual(engine.load(i,t),before)
        self.assertEqual(list(engine.root(before).iterdir()),[])
        engine.upload(i,t,{'fixture':True})
        engine.generation_guard(engine.load(i,t))

    def test_legacy_external_reference_stays_preserved_but_blocked(self):
        o=engine.new(self.fields());i,t=o['id'],o['token'];engine.upload(i,t,{'fixture':True})
        old=engine.load(i,t);raw=engine.normalized(artificial_reference());path=engine.root(old)/'photo-1.png'
        path.write_bytes(raw);old['source_hashes']=[engine.digest(raw)];engine.save(old)
        with patch.object(providers.FixtureProvider,'edit',side_effect=AssertionError('No generation')) as edit:
            for fn in (engine.provider,studio_pipeline.provider):
                with self.assertRaisesRegex(ValueError,'Unknown or external'):fn(old)
            with self.assertRaises(ValueError):engine.prepare(i,t,{})
            edit.assert_not_called()
        self.assertEqual(engine.load(i,t),old);self.assertEqual(path.read_bytes(),raw)

    def test_queued_job_rechecks_reference_after_enqueue(self):
        _,o=self.order();i=o['id'];r=studio.get_order(self.a,i);t=r['engine_token']
        studio.queue(self.a,i,'styles',{})
        raw=engine.load(i,t);path=engine.root(raw)/'photo-1.png';bad=engine.normalized(artificial_reference())
        path.write_bytes(bad);raw['source_hashes']=[engine.digest(bad)];engine.save(raw)
        with patch.object(studio_pipeline,'prepare_styles',side_effect=AssertionError('No generation')) as run:
            self.assertTrue(studio.work_one());run.assert_not_called()
        self.assertEqual(studio.order_view(self.a,i)['job']['state'],'FAILED')
        self.assertEqual(engine.load(i,t),raw)
        with self.assertRaises(ValueError):studio.queue(self.a,i,'styles',{})
        with engine.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM usage').fetchone()[0],0)

    def test_legacy_token_surface_denies_studio_owned_orders(self):
        _,o=self.order();r=studio.get_order(self.a,o['id'])
        with self.assertRaises(PermissionError):server.standalone_order_guard(r['id'])
        legacy=engine.new(self.fields());server.standalone_order_guard(legacy['id'])
        engine.upload(legacy['id'],legacy['token'],{'fixture':True})
        self.assertEqual(engine.prepare(legacy['id'],legacy['token'],{})['state'],'PREVIEW_READY')

    def test_old_photo_metadata_blocks_without_modifying_assets(self):
        _,o=self.order();r=studio.get_order(self.a,o['id']);raw=engine.load(r['id'],r['engine_token'])
        for changes in ({'synthetic_only':False},{'reference_kind':'photo'},{'strict_character':True},
                        {'personalization':{'mode':'description','fictional':True,'source_asset_ids':['external']}}):
            candidate={**raw,**changes}
            with self.assertRaises(ValueError):engine.generation_guard(candidate)
        self.assertEqual(engine.load(r['id'],r['engine_token']),raw)
        self.assertTrue((engine.root(raw)/'photo-1.png').is_file())


if __name__=='__main__':unittest.main()
