"""Offline, no-network test of one-image cover repair and preservation."""
import copy, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import engine, studio_pipeline as pipe

class PreviewCoverRepair(unittest.TestCase):
    def test_one_repair_preserves_originals_and_requires_review(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            names={'master':'master.png','cover':'cover.png','page01':'page01.png','page02':'page02.png','preview':'preview.pdf'}
            for name in names.values():(root/name).write_bytes(name.encode())
            assets={k:{'file':v,'sha256':engine.digest((root/v).read_bytes())} for k,v in names.items()}
            o={'id':'a'*32,'state':'BOOK_PREVIEW_READY','mode':'FREE_CF_BOOK','synthetic_only':True,'revision':2,'plan':{'pages':[{}]*12,'cover_scene':'A fictional young child holding a handmade paper bird with blue wings beside a sunny window, warm picture book art.'},'assets':assets,'image_receipts':[]}
            saved=[];calls=[]
            def fake_produce(order,key,provider,refs,prompt):
                calls.append((key,refs,prompt));path=root/'r2-cover_candidate.png';path.write_bytes(b'new candidate')
                order['assets'][key]={'file':path.name,'sha256':engine.digest(path.read_bytes()),'receipt_id':'receipt'}
                order['image_receipts'].append({'receipt_id':'receipt','asset':key})
                return path
            def fake_render(plan,cover,pages,out,mode):out.write_bytes(b'new preview')
            def validate(order,key):
                path=root/order['assets'][key]['file'];self.assertEqual(engine.digest(path.read_bytes()),order['assets'][key]['sha256']);return path
            with patch.object(engine,'load',return_value=o),patch.object(engine,'generation_guard'),patch.object(engine,'asset',side_effect=validate),patch.object(engine,'root',return_value=root),patch.object(engine,'capacity') as capacity,patch.object(engine,'save',side_effect=lambda value:saved.append(copy.deepcopy(value))),patch.object(pipe,'validated_asset',side_effect=validate),patch.object(pipe,'provider',return_value=object()),patch.object(pipe,'locked_style',return_value=('style','identity')),patch.object(pipe,'produce',side_effect=fake_produce),patch.object(pipe.renderer,'render',side_effect=fake_render):
                pipe.repair_book_preview_cover(o['id'],'token')
                self.assertEqual(len(calls),1);self.assertEqual(calls[0][0],'cover_candidate');self.assertEqual(len(calls[0][1]),1)
                capacity.assert_called_once_with(o,11)
                self.assertEqual(o['state'],'BOOK_PREVIEW_READY');self.assertFalse(o.get('preview_approval_sha256'))
                self.assertEqual(o['preview_cover_repair']['status'],'READY_FOR_REVIEW')
                self.assertEqual((root/'cover.png').read_bytes(),b'cover.png');self.assertEqual((root/'preview.pdf').read_bytes(),b'preview.pdf')
                self.assertEqual(o['preview_cover_repair']['original_cover']['sha256'],assets['cover']['sha256'])
                self.assertEqual(o['assets']['page01']['sha256'],assets['page01']['sha256'])
                self.assertEqual(o['image_receipts'][0]['asset'],'cover')
                with self.assertRaises(ValueError):pipe.repair_book_preview_cover(o['id'],'token')
