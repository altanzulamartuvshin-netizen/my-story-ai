import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import hybrid_page as h

def pic(color):
    out=io.BytesIO()
    Image.new('RGB',(80,80),color).save(out,'PNG')
    return out.getvalue()

class Provider:
    def __init__(self,color):
        self.color=color
        self.calls=[]
    def edit(self,refs,prompt):
        self.calls.append((list(refs),prompt))
        return pic(self.color)

class HybridTests(unittest.TestCase):
    def test_review_and_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/'a';b=root/'b'
            a.write_bytes(pic('red'));b.write_bytes(pic('blue'))
            q=Provider('green');f=Provider('yellow');dest=root/'run'
            with self.assertRaises(ValueError):
                h.create_page(dest,[a,b],'A scene',q)
            first=h.create_page(dest,[a,b],'A scene',q,synthetic_confirmed=True)
            before=(dest/'qwen_draft.image').read_bytes()
            with self.assertRaises(ValueError):
                h.refine_page(dest,f,expected_qwen_sha256=first['qwen_sha256'])
            with self.assertRaises(ValueError):
                h.refine_page(dest,f,expected_qwen_sha256='wrong',confirmed=True)
            self.assertEqual(len(f.calls),0)
            second=h.refine_page(dest,f,expected_qwen_sha256=first['qwen_sha256'],confirmed=True)
            self.assertEqual((dest/'qwen_draft.image').read_bytes(),before)
            self.assertEqual(len(f.calls[0][0]),3)
            with self.assertRaises(ValueError):
                h.record_selection(dest,'flux',second['flux_sha256'])
            selected=h.record_selection(dest,'qwen',first['qwen_sha256'],operator_reviewed=True)
            self.assertEqual(selected['selected'],'qwen')
            with self.assertRaises(FileExistsError):
                h.record_selection(dest,'flux',second['flux_sha256'],operator_reviewed=True)
    def test_reference_tampering_stops_refinement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/'a';b=root/'b'
            a.write_bytes(pic('red'));b.write_bytes(pic('blue'))
            q=Provider('green');f=Provider('yellow');dest=root/'run'
            result=h.create_page(dest,[a,b],'A scene',q,synthetic_confirmed=True)
            (dest/'character_1.image').write_bytes(pic('black'))
            with self.assertRaises(ValueError):
                h.refine_page(dest,f,expected_qwen_sha256=result['qwen_sha256'],confirmed=True)
            self.assertEqual(len(f.calls),0)

if __name__=='__main__':
    unittest.main()
