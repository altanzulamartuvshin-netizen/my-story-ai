"""Real files and embedded fonts; no weakened license or print gates."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from PIL import Image
import font_licenses
import print_pdf
import renderer
import config, studio, provider_usage
from flipbook.build_flipbook import build


class Resources(unittest.TestCase):
    def test_read_only_usage_ledger_releases_sqlite_files(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(config,'DATA',Path(directory)):
            studio.init()
            provider_usage.collect(config.DATA)
            for name in ('orders.sqlite3','studio.sqlite3'):
                path=config.DATA/name;moved=path.with_suffix('.moved');path.replace(moved);moved.replace(path)

    def test_bundled_bytes_and_notice_verified_not_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unknown = root / 'NotoSans-DejaVu.ttf'
            unknown.write_bytes(b'unlicensed or unrecognized bytes')
            self.assertIsNone(font_licenses.inspect(unknown))
            renamed = root / 'renamed.ttf'
            shutil.copyfile(font_licenses.ROOT / 'DejaVuSans.ttf', renamed)
            self.assertEqual(font_licenses.inspect(renamed)['postscript_name'], 'DejaVuSans')
            renamed.write_bytes(renamed.read_bytes() + b'changed')
            self.assertIsNone(font_licenses.inspect(renamed))
            shutil.copyfile(font_licenses.ROOT / 'DejaVuSans.ttf', renamed)
            with patch.object(font_licenses, 'ROOT', root):
                (root / 'LICENSE').write_text('different notice', encoding='utf-8')
                self.assertIsNone(font_licenses.inspect(renamed))

    def test_both_font_faces_and_pdf_font_names_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); picture = root / 'image.png'; pdf = root / 'book.pdf'
            Image.new('RGB', (1024, 1024), 'blue').save(picture)
            plan = {'title': 'Өвөрмөц үлгэр', 'pages': [{'text': 'Өө Үү Ёё үсэг тод байна.'}] * 12}
            layout = print_pdf.render_print(plan, picture, [picture] * 12, pdf, 'DEMO_FIXTURE')
            report = print_pdf.preflight(pdf, layout)
            self.assertTrue(report['preflight_pass'], report)
            self.assertEqual(len(report['font_license_evidence']), 2)
            self.assertIn('Өвөрмөц үлгэр', PdfReader(pdf).pages[0].extract_text())
            bad = dict(layout, font_sources=[layout['font_sources'][0], str(root / 'fake-DejaVu.ttf')])
            self.assertEqual(print_pdf.preflight(pdf, bad)['font_license'], 'UNVERIFIED')
            self.assertFalse(print_pdf.preflight(pdf, {'font_path': 'DejaVu', 'pages': layout['pages'], 'page_count': 13})['preflight_pass'])
            writer = PdfWriter(clone_from=str(pdf))
            for page in writer.pages:
                for font in page['/Resources']['/Font'].values():
                    descriptor = font.get_object().get('/FontDescriptor')
                    if descriptor:descriptor.get_object()[NameObject('/FontName')] = NameObject('/AAAAAA+UnverifiedFont')
            changed = root / 'changed.pdf';writer.write(changed)
            self.assertEqual(print_pdf.preflight(changed, layout)['font_license'], 'UNVERIFIED')

    def test_flipbook_releases_all_pdf_handles_on_success_and_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for incompatible in (False, True):
                pdf = root / 'book.pdf'; out = root / 'reader.html'
                c = canvas.Canvas(str(pdf), pagesize=(100, 100));c.drawString(20, 20, 'Fixture');c.showPage()
                if incompatible:
                    c.setPageSize((100, 200));c.drawString(20, 20, 'Fixture');c.showPage()
                c.save()
                if incompatible:
                    with self.assertRaises(ValueError):build(pdf, out, dpi=100)
                else:self.assertEqual(build(pdf, out, dpi=100), 1)
                moved = root / 'renamed.pdf';pdf.replace(moved);moved.unlink()
