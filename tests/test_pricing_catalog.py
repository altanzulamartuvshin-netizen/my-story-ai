import unittest
import pricing_catalog as pricing


class PricingCatalogTests(unittest.TestCase):
    def test_exact_owner_prices(self):
        self.assertEqual({p.id: p.price_mnt for p in pricing.PACKAGES},
                         {'book': 9900, 'audio': 19900, 'animation': 39900})

    def test_catalog_revision_changes_with_prices(self):
        self.assertNotEqual(pricing.CATALOG_VERSION, '2026-12-10-v1')
        self.assertEqual(pricing.public_catalog()['catalog_version'], pricing.CATALOG_VERSION)

    def test_integer_mnt(self):
        self.assertTrue(all(type(p.price_mnt) is int for p in pricing.PACKAGES))
        self.assertEqual(pricing.public_catalog()['currency'], 'MNT')

    def test_all_upgrade_pairs(self):
        pairs = {('book', 'audio'): 10000, ('audio', 'animation'): 20000,
                 ('book', 'animation'): 30000}
        for (a, b), amount in pairs.items():
            with self.subTest(a=a, b=b):
                quote = pricing.upgrade_quote(a, b)
                self.assertEqual(quote['amount_mnt'], amount)
                self.assertTrue(quote['quote_only'])

    def test_upgrade_path_independent(self):
        q = pricing.upgrade_quote
        self.assertEqual(q('book', 'audio')['amount_mnt'] + q('audio', 'animation')['amount_mnt'],
                         q('book', 'animation')['amount_mnt'])

    def test_invalid_downgrade_and_same(self):
        for a, b in [('audio', 'book'), ('animation', 'audio'), ('book', 'book'),
                     ('unknown', 'book'), ('book', None), ('book', '39900')]:
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                pricing.upgrade_quote(a, b)

    def test_cumulative_features(self):
        a, b, c = [set(p.includes) for p in pricing.PACKAGES]
        self.assertTrue(a < b < c)
        self.assertEqual(c, {'online_reader', 'narration', 'animation'})

    def test_catalog_response_cannot_change_source(self):
        catalog = pricing.public_catalog()
        catalog['packages'][0]['price_mnt'] = 1
        catalog['packages'][0]['includes'].append('animation')
        self.assertEqual(pricing.package('book').price_mnt, 9900)
        self.assertEqual(pricing.package('book').includes, ('online_reader',))

    def test_checkout_remains_disabled(self):
        catalog = pricing.public_catalog()
        self.assertFalse(catalog['checkout_enabled'])
        self.assertEqual(len(catalog['upgrades']), 3)
        self.assertTrue(all(q['quote_only'] for q in catalog['upgrades']))

    def test_legacy_order_unmodified(self):
        self.assertIsNone(pricing.guard_legacy_order({'child_id': 'fixture', 'idea': 0}))

    def test_package_requests_cannot_fall_through(self):
        for payload in [{'package_id': 'book'}, {'package_id': 'animation', 'price_mnt': 1},
                        {'target_package': 'audio'}, {'catalog_version': pricing.CATALOG_VERSION},
                        {'upgrade_from': 'book'}, {'package_id': None}]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                pricing.guard_legacy_order(payload)


if __name__ == '__main__':
    unittest.main()

class HistoricalPriceTests(unittest.TestCase):
    def test_order_price_uses_recorded_catalog_version(self):
        self.assertEqual(pricing.order_price('book',pricing.LEGACY_CATALOG_VERSION),19900)
        self.assertEqual(pricing.order_price('audio',pricing.LEGACY_CATALOG_VERSION),25900)
        self.assertEqual(pricing.order_price('book',pricing.CATALOG_VERSION),9900)
        self.assertEqual(pricing.order_price('audio',pricing.CATALOG_VERSION),19900)
        with self.assertRaises(ValueError):pricing.order_price('audio','unknown')
