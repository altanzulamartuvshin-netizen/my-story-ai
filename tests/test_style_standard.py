"""Style standard: one identity, three finishes, lock canon, no fake customer preview."""
import hashlib, pathlib, unittest
import fixture_visual, studio_pipeline as pipe

ROOT=pathlib.Path(__file__).resolve().parents[1]

class StyleStandard(unittest.TestCase):
    def test_three_finishes_differ_and_name_the_same_identity(self):
        scene='Scene: child begins favorite activity тоглоом'
        raws=[]
        for key,desc in pipe.STYLES.items():
            self.assertIn('STYLE LOCK IDENTITY', pipe.IDENTITY)
            clause=pipe.style_clause(desc, pipe.IDENTITY)
            self.assertIn(pipe.IDENTITY, clause)
            raws.append(fixture_visual.art(clause+' '+scene, pipe.STYLES))
            self.assertTrue(raws[-1].startswith(b'\x89PNG'))
        self.assertEqual(len({hashlib.sha256(r).hexdigest() for r in raws}),3)
        plates=[(ROOT/'samples/integrated_fixture'/f'STYLE_{k}_NON_AI.png').read_bytes() for k in 'ABC']
        self.assertEqual(len({hashlib.sha256(r).hexdigest() for r in plates}),3)
        for p in plates:self.assertTrue(p.startswith(b'\x89PNG'))
    def test_style_lock_rejects_a_changed_canon(self):
        rec=pipe.style_lock_record('C','sample-hash')
        self.assertEqual(pipe.locked_style({'style_lock':rec})[0], pipe.STYLES['C'])
        drifted=dict(rec);drifted['canon']='a different style'
        with self.assertRaises(ValueError):pipe.locked_style({'style_lock':drifted})
    def test_customer_page_does_not_call_fixture_styles_a_preview(self):
        js=(ROOT/'static'/'site.js').read_text(encoding='utf8')
        self.assertIn('таны хүүхдийн preview биш', js)
        self.assertIn('/media/style-', js)
        self.assertIn('styleCompareGrid', js)
        self.assertIn('Style Lock', js)
        self.assertNotIn("'/api/orders/'+o.id+'/asset/style'", js)

if __name__=='__main__':unittest.main()
