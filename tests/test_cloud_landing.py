import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from cloud.build_landing import build
from pricing_catalog import public_catalog


class LandingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target = Path(self.temp.name) / 'landing'

    def test_default_is_private_staging(self):
        build(self.target)
        html = (self.target / 'index.html').read_text()
        self.assertIn('<meta name="robots" content="noindex, nofollow">', html)
        self.assertIn('X-Robots-Tag: noindex, nofollow', (self.target / '_headers').read_text())
        self.assertIn('Allow: /\n', (self.target / 'robots.txt').read_text())
        self.assertNotIn('Disallow: /', (self.target / 'robots.txt').read_text())
        self.assertFalse((self.target / 'sitemap.xml').exists())
        self.assertNotIn('rel="canonical"', html)

    def test_prices_come_from_owner_catalog(self):
        build(self.target)
        html = (self.target / 'index.html').read_text()
        for item in public_catalog()['packages']:
            self.assertIn(item['title'], html)
            self.assertIn(f"{item['price_mnt']:,}₮", html)
        self.assertIn('Захиалга, төлбөр одоогоор нээгдээгүй.', html)

    def test_content_is_present_without_javascript(self):
        build(self.target)
        html = (self.target / 'index.html').read_text()
        self.assertIn('<html lang="mn">', html)
        self.assertEqual(html.count('<h1>'), 1)
        self.assertIn('<meta name="description"', html)
        self.assertNotIn('<script', html)
        self.assertNotIn('<form', html)
        self.assertNotIn('/api/', html)
        self.assertNotIn('data:image', html)

    def test_indexable_build_requires_explicit_origin(self):
        with self.assertRaises(ValueError):
            build(self.target, indexable=True)
        self.assertFalse(self.target.exists())

    def test_indexable_export_uses_same_canonical_and_sitemap(self):
        build(self.target, canonical_origin='https://storybook.example.test', indexable=True)
        html = (self.target / 'index.html').read_text()
        self.assertIn('rel="canonical" href="https://storybook.example.test/"', html)
        self.assertNotIn('noindex', html)
        self.assertNotIn('noindex', (self.target / '_headers').read_text())
        self.assertIn('Sitemap: https://storybook.example.test/sitemap.xml', (self.target / 'robots.txt').read_text())
        xml = ET.parse(self.target / 'sitemap.xml')
        self.assertEqual(xml.find('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc').text, 'https://storybook.example.test/')

    def test_invalid_origins_do_not_create_output(self):
        for origin in ['http://example.test', 'https://localhost', 'https://a.test/x', 'https://a.test/?q=1', 'https://user@a.test', 'https://a.test:444', 'https://a.test-', 'https://a.test/#private', 'https://a.test\"']:
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                build(self.target, canonical_origin=origin, indexable=True)
            self.assertFalse(self.target.exists())

    def test_existing_output_is_preserved(self):
        self.target.mkdir()
        (self.target / 'index.html').write_text('original')
        with self.assertRaises(FileExistsError):
            build(self.target)
        self.assertEqual((self.target / 'index.html').read_text(), 'original')

    def test_never_advertises_enabled_checkout(self):
        with patch('cloud.build_landing.public_catalog', return_value={**public_catalog(), 'checkout_enabled':True}):
            with self.assertRaises(ValueError):
                build(self.target)
        self.assertFalse(self.target.exists())


if __name__ == '__main__':
    unittest.main()
