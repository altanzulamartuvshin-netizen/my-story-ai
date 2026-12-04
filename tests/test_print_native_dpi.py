"""Offline regression: native resolution, actual PDF placement, and page coverage."""
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.generic import FloatObject
import print_pdf

class NativeDPI(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()
    def render(self, count, pixels):
        image=self.root/f'{pixels}.png'
        im=Image.new('RGB',(pixels,pixels),'#b4d7d0')
        ImageDraw.Draw(im).ellipse((pixels//4,pixels//4,pixels*3//4,pixels*3//4),fill='#fff2cc')
        im.save(image)
        plan={'title':'Наран ба үлгэр','pages':[{'text':'Наран өнөөдөр зураг зурав.'} for _ in range(count-1)]}
        pdf=self.root/f'{count}-{pixels}.pdf'
        layout=print_pdf.render_print(plan,image,[image]*(count-1),pdf,'DEMO_FIXTURE')
        return pdf,layout
    def test_native_1024_all_13_pages(self):
        pdf,layout=self.render(13,1024)
        report=print_pdf.preflight(pdf,layout)
        self.assertTrue(report['preflight_pass'],report)
        self.assertEqual(report['min_image_pixels'],1024)
        self.assertGreaterEqual(report['min_effective_dpi'],300)
        self.assertLessEqual(report['placed_image_inches'],1024/300)
        self.assertEqual(len(report['page_dpi']),13)
        self.assertTrue(all(p['effective_dpi'][0]>=300 for p in report['page_dpi']))
        self.assertFalse(report['printer_validated'])
        self.assertFalse(report['artwork_extends_into_bleed'])
        for page in PdfReader(pdf).pages:
            self.assertAlmostEqual(float(page.mediabox.width)*25.4/72,216,places=2)
            self.assertAlmostEqual(float(page.trimbox.width)*25.4/72,210,places=2)
            self.assertEqual([i.image.size for i in page.images],[(1024,1024)])
            self.assertIn('AI зураг биш',page.extract_text())
    def test_native_1800_keeps_max_size(self):
        pdf,layout=self.render(10,1800)
        report=print_pdf.preflight(pdf,layout)
        self.assertTrue(report['preflight_pass'],report)
        self.assertEqual(report['placed_image_inches'],5.5)
        self.assertGreater(report['min_effective_dpi'],300)
    def test_oversize_or_missing_draw_fails(self):
        pdf,layout=self.render(10,1024)
        w=PdfWriter(clone_from=str(pdf))
        page=w.pages[2]; content=page.get_contents()
        content.operations=[(a,o) for a,o in content.operations if o!=b'Do'];page.replace_contents(content)
        page=w.pages[4];content=page.get_contents()
        for i,(_,op) in enumerate(content.operations):
            if op==b'Do':
                args,transform=content.operations[i-1];self.assertEqual(transform,b'cm');args[0]=FloatObject(396);break
        content.operations=list(content.operations);page.replace_contents(content)
        bad=self.root/'bad.pdf';w.write(str(bad));r=print_pdf.preflight(bad,layout)
        self.assertFalse(r['preflight_pass']);self.assertFalse(r['dpi_ok'])
        self.assertEqual(r['page_dpi'][2]['effective_dpi'],[])
        self.assertAlmostEqual(r['min_effective_dpi'],186.18,places=2)

if __name__=='__main__': unittest.main()
