"""Regression for the real-photo workflow with *artificial drawings* and mocked local inference."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import backup
import config
import engine
import private_photo_cast as pc
import studio


def picture(n):
    # No photographs or actual identities are used.
    im=Image.new('RGB',(512,512),(230,220,195))
    d=ImageDraw.Draw(im)
    d.ellipse((80,50,430,380),fill=(180,130,95),outline='black',width=8)
    for x in (165,330):d.ellipse((x,160,x+30,190),fill='black')
    d.arc((185,215,325,300),0,180,fill='black',width=8)
    d.rectangle((120,380,400,510),fill=(20+n*5,70,145))
    b=io.BytesIO();exif=im.getexif();exif[270]='private test marker';im.save(b,'PNG',exif=exif)
    return b.getvalue()


class CastTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.cfg=patch.multiple(config,DATA=Path(self.tmp.name)/'data',PRIVATE_PHOTO_STORAGE_CONFIRMED=True,
                                LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED=True,IMAGE_LIMIT=40,DESCRIPTION_ONLY=True)
        self.cfg.start();self.addCleanup(self.cfg.stop)
        self.env=patch.dict(os.environ,{'STORY_PRIVATE_CAST_LOCAL_CONFIRMED':'1','STORY_PREVIEW':'0','STORY_CODESPACE_PILOT':'0','CODESPACES':'false','STORY_BIND':'127.0.0.1'})
        self.env.start();self.addCleanup(self.env.stop)
        studio.init()
        self.u={'id':studio.create_user('test_owner','test-password-owner'),'role':'customer'}
        self.other={'id':studio.create_user('test_other','test-password-other'),'role':'customer'}
        self.admin={'id':studio.create_user('test_admin','test-password-admin','admin'),'role':'admin'}
        self.calls=[]
        self.mock=patch.object(pc,'local_render',side_effect=self.fake_render)
        self.render=self.mock.start();self.addCleanup(self.mock.stop)
        self.pid=self.call(pc.create,self.u,{'label':'QA project','local_consent':True})['id']
        self.a=self.add('girl');self.b=self.add('mother')

    def call(self,fn,*args,**kw):
        with studio.db() as c:return fn(c,*args,**kw)

    def fake_render(self,pid,images,prompt):
        self.calls.append((pid,list(images),prompt))
        return engine.normalized(picture(20+len(self.calls)))

    def add(self,role):
        return self.call(pc.add_person,self.u,self.pid,{'label':'QA '+role,'role':role,'authorized':True,'single_subject':True})['id']

    def ref(self,cid,n=0):
        return self.call(pc.upload,self.u,self.pid,cid,picture(n),True)['id']

    def master(self,cid):
        r=self.call(pc.generate_master,self.u,self.pid,cid,{'confirm_local_render':True})
        self.call(pc.approve_master,self.u,self.pid,cid,{'sha256':r['sha256'],'matches_photo':True,'only_this_subject':True,'safe':True})
        return r['sha256']

    def scene(self,ids):
        return self.call(pc.generate_scene,self.u,self.pid,{'character_ids':ids,'action':'Play with blocks','confirm_cast_complete':True,'confirm_local_render':True})

    def test_missing_companion_blocks_even_if_omitted(self):
        self.ref(self.a);self.master(self.a)
        for ids in ([self.a,self.b],[self.a]):
            with self.assertRaises(ValueError):self.scene(ids)
        self.assertEqual(len(self.calls),1)
        with self.assertRaises(ValueError):self.master(self.b)
        self.ref(self.b,1)
        r=self.call(pc.generate_master,self.u,self.pid,self.b,{'confirm_local_render':True})
        with self.assertRaises(ValueError):self.scene([self.a,self.b])
        with self.assertRaises(ValueError):self.call(pc.approve_master,self.u,self.pid,self.b,{'sha256':r['sha256'],'matches_photo':False,'only_this_subject':True,'safe':True})
        self.call(pc.approve_master,self.u,self.pid,self.b,{'sha256':r['sha256'],'matches_photo':True,'only_this_subject':True,'safe':True})
        scene=self.scene([self.a,self.b])
        self.assertEqual(scene['state'],'REVIEW_REQUIRED')
        self.assertIn('Exactly 2 distinct selected subjects',self.calls[-1][2])

    def test_separate_reference_mapping_and_review(self):
        self.ref(self.a,0);self.ref(self.a,2);self.ref(self.b,1)
        self.master(self.a);self.master(self.b)
        self.assertEqual(len(self.calls[0][1]),2)
        self.assertEqual(len(self.calls[1][1]),1)
        self.assertNotEqual(self.calls[0][1][0],self.calls[1][1][0])
        s=self.scene([self.b,self.a])
        rows=[self.call(pc.image,self.u,self.pid,'master',cid) for cid in [self.b,self.a]]
        self.assertEqual(self.calls[-1][1],rows)
        self.assertIn('Image 1: character 1, mother; Image 2: character 2, girl',self.calls[-1][2])
        self.assertIn('no invented person',self.calls[-1][2])
        with self.assertRaises(PermissionError):self.call(pc.image,self.u,self.pid,'scene',s['id'],download=True)
        with self.assertRaises(ValueError):self.call(pc.approve_scene,self.u,self.pid,s['id'],{'sha256':s['sha256'],'all_selected_match':True,'no_extra_people_or_pets':False,'safe':True})
        self.call(pc.approve_scene,self.u,self.pid,s['id'],{'sha256':s['sha256'],'all_selected_match':True,'no_extra_people_or_pets':True,'safe':True})
        self.assertTrue(self.call(pc.image,self.u,self.pid,'scene',s['id'],download=True))

    def test_dedup_and_private_metadata(self):
        r=self.ref(self.a)
        with self.assertRaises(ValueError):self.ref(self.b)
        with self.assertRaises(ValueError):self.call(pc.upload,self.u,self.pid,self.b,picture(1),False)
        raw=self.call(pc.image,self.u,self.pid,'ref',self.a,r)
        with Image.open(io.BytesIO(raw)) as im:self.assertFalse(im.getexif());self.assertFalse(im.info)
        for user in (self.other,self.admin):
            with self.assertRaises(PermissionError):self.call(pc.view,user,self.pid)
            with self.assertRaises(PermissionError):self.call(pc.image,user,self.pid,'ref',self.a,r)
            with self.assertRaises(PermissionError):self.call(pc.delete_project,user,self.pid)
        with self.assertRaises(ValueError):backup.backup(config.DATA,Path(self.tmp.name)/'backup.zip')

    def test_explicit_unregistered_relative_requires_own_photo(self):
        self.ref(self.a);self.ref(self.b,1);self.master(self.a);self.master(self.b)
        for ids,action in [([self.a],'Ээжтэйгээ зураг зурна.'),([self.a,self.b],'Аавтайгаа алхана.'),([self.b],'QA girl is drawing')]:
            with self.assertRaises(ValueError):
                self.call(pc.generate_scene,self.u,self.pid,{'character_ids':ids,'action':action,'confirm_cast_complete':True,'confirm_local_render':True})
        self.assertEqual(len(self.calls),2)
        ok=self.call(pc.generate_scene,self.u,self.pid,{'character_ids':[self.a,self.b],'action':'Ээжтэйгээ зураг зурна.','confirm_cast_complete':True,'confirm_local_render':True})
        self.assertEqual(ok['state'],'REVIEW_REQUIRED')

    def test_source_changes_invalidate_all_scenes_and_approval(self):
        r=self.ref(self.a);self.ref(self.b,1);self.master(self.a);self.master(self.b);s=self.scene([self.a,self.b])
        self.call(pc.remove_ref,self.u,self.pid,self.a,r)
        with self.assertRaises(ValueError):self.scene([self.a,self.b])
        with self.assertRaises(PermissionError):self.call(pc.image,self.u,self.pid,'scene',s['id'])
        v=self.call(pc.view,self.u,self.pid)
        self.assertEqual(next(x for x in v['people'] if x['id']==self.a)['state'],'PHOTO_REQUIRED')
        self.assertEqual(v['scenes'],[])
        self.call(pc.delete_project,self.u,self.pid)
        with studio.db() as c:
            for table in ('photo_cast_people','photo_cast_refs','photo_cast_scenes','photo_cast_projects'):
                self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0)

    def test_bad_rosters_no_inference(self):
        self.ref(self.a);self.ref(self.b,1);self.master(self.a);self.master(self.b)
        for ids in ([],[self.a,self.a],[self.a,'f'*32],[self.a,self.b,self.a,self.b,self.a],None):
            with self.assertRaises((ValueError,PermissionError)):self.scene(ids)
        self.assertEqual(len(self.calls),2)
        with self.assertRaises(ValueError):self.call(pc.generate_scene,self.u,self.pid,{'character_ids':[self.a],'action':'Add other people','confirm_cast_complete':False,'confirm_local_render':True})
        self.assertEqual(len(self.calls),2)
        with studio.db() as c:c.execute('UPDATE photo_cast_people SET master=? WHERE id=?',(b'bad',self.b))
        with self.assertRaises(ValueError):self.scene([self.a,self.b])

    def test_no_storage_in_preview_or_without_explicit_opt_in(self):
        with patch.dict(os.environ,{'STORY_PREVIEW':'1'}):
            self.assertFalse(pc.storage_ready())
            with self.assertRaises(PermissionError):self.call(pc.view,self.u,self.pid)
        with patch.dict(os.environ,{'STORY_PRIVATE_CAST_LOCAL_CONFIRMED':'0'}):
            self.assertFalse(pc.storage_ready())
            with self.assertRaises(ValueError):self.call(pc.upload,self.u,self.pid,self.a,picture(0),True)
            # Deletion remains available on the direct local system.
            self.call(pc.delete_project,self.u,self.pid)

    def test_actual_adapter_path_reserved_and_no_fallback(self):
        self.ref(self.a)
        self.mock.stop()
        try:
            with patch.object(config,'local_ready',return_value=False):
                with self.assertRaises(ValueError):self.call(pc.generate_master,self.u,self.pid,self.a,{'confirm_local_render':True})
            def fake_edit(paths,prompt):
                self.assertEqual(len(paths),1)
                self.assertTrue(Path(paths[0]).is_relative_to(config.DATA))
                self.assertIn('Exactly one subject',prompt)
                self.assertTrue(Path(paths[0]).is_file())
                return picture(14)
            with patch.object(config,'local_ready',return_value=True),patch('providers.LocalProvider') as factory:
                def factory_side(mode,reserve):
                    self.assertEqual(mode,'LOCAL_QWEN')
                    class Dummy:
                        def edit(self,paths,prompt):
                            reserve('image')
                            return fake_edit(paths,prompt)
                    return Dummy()
                factory.side_effect=factory_side
                self.call(pc.generate_master,self.u,self.pid,self.a,{'confirm_local_render':True})
                factory.assert_called_once()
            self.assertEqual(list(config.DATA.glob('cast-render-*')),[])
            with engine.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM usage WHERE order_id=?',(self.pid,)).fetchone()[0],1)
        finally:self.mock.start()


if __name__=='__main__':unittest.main()
