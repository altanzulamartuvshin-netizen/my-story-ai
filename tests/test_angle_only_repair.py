"""Angle-only revision invariants; all images are offline fixtures."""
from unittest.mock import patch
import engine, studio, studio_pipeline as pipe
from test_character_revision import CharacterRevision

class AngleRepair(CharacterRevision):
    def test_only_angle_is_generated_and_master_and_archive_are_unchanged(self):
        o=self.candidate(); old=self.raw(o); oid=o['id']
        master=engine.asset(old,'master').read_bytes(); angle=engine.asset(old,'angle').read_bytes()
        data={'revision':o['revision'],'master_sha256':old['assets']['master']['sha256'],'angle_sha256':old['assets']['angle']['sha256']}
        with self.assertRaises(PermissionError): studio.queue(self.b,oid,'repair_angle',data)
        with self.assertRaises(ValueError): studio.queue(self.a,oid,'repair_angle',{**data,'master_sha256':'invalid'})
        with patch.object(pipe.StudioFixtureProvider,'edit',autospec=True, wraps=pipe.StudioFixtureProvider.edit) as edit:
            # Use the real deterministic implementation while observing every call.
            edit.side_effect=lambda self, refs, prompt: __import__('fixture_visual').art(prompt,pipe.STYLES)
            studio.queue(self.a,oid,'repair_angle',data);self.assertTrue(studio.work_one())
            self.assertEqual(edit.call_count,1)
            args=edit.call_args.args;self.assertEqual(len(args[1]),1);self.assertIn('45 to 60 degrees',args[2]);self.assertNotIn('identical face structure, hair, apparent age, clothing, toy, pose',args[2])
        new=self.raw(o);self.assertEqual(engine.asset(new,'master').read_bytes(),master)
        archived={**new,'assets':{'angle':new['angle_repair']['original']}}
        self.assertEqual(engine.asset(archived,'angle').read_bytes(),angle)
        self.assertNotEqual(new['assets']['angle']['file'],old['assets']['angle']['file'])
        self.assertEqual(new['angle_repair']['status'],'READY_FOR_REVIEW')
        with self.assertRaises(ValueError):studio.queue(self.a,oid,'repair_angle',data)
        self.assertFalse(pipe.angle_repair_available({**old,'state':'APPROVED'}))

    def test_existing_revision_file_never_overwritten(self):
        o=self.candidate(); old=self.raw(o); oid=o['id']
        orphan=engine.root(old)/'r2-angle.png'; orphan.write_bytes(b'preserve existing file')
        data={'revision':o['revision'],'master_sha256':old['assets']['master']['sha256'],'angle_sha256':old['assets']['angle']['sha256']}
        studio.queue(self.a,oid,'repair_angle',data);self.assertTrue(studio.work_one())
        self.assertEqual(studio.order_view(self.a,oid)['job']['state'],'FAILED')
        self.assertEqual(orphan.read_bytes(),b'preserve existing file')
        self.assertEqual(self.raw(o)['state'],'PREVIEW_READY')
