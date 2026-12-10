"""Owner-approved MY STORY AI prices. Quote-only until commerce gates pass."""
from dataclasses import dataclass

CATALOG_VERSION = '2026-12-10-v1'
CURRENCY = 'MNT'


@dataclass(frozen=True)
class Package:
    id: str
    title: str
    price_mnt: int
    includes: tuple[str, ...]


PACKAGES = (
    Package('book', 'Онлайн үлгэрийн ном', 19900, ('online_reader',)),
    Package('audio', 'Ярьдаг үлгэрийн ном', 25900, ('online_reader', 'narration')),
    Package('animation', 'Хүүхэлдэйн кино', 39900,
            ('online_reader', 'narration', 'animation')),
)


def package(package_id: str) -> Package:
    for item in PACKAGES:
        if item.id == package_id:
            return item
    raise ValueError('Багцын сонголт буруу.')


def upgrade_quote(current: str, target: str) -> dict:
    source, destination = package(current), package(target)
    if destination.price_mnt <= source.price_mnt:
        raise ValueError('Зөвхөн дээд багц руу ахиулна.')
    return {'from_package': source.id, 'to_package': destination.id,
            'amount_mnt': destination.price_mnt - source.price_mnt,
            'currency': CURRENCY, 'catalog_version': CATALOG_VERSION,
            'quote_only': True}


def public_catalog() -> dict:
    return {'catalog_version': CATALOG_VERSION, 'currency': CURRENCY,
            'checkout_enabled': False,
            'packages': [dict(id=p.id, title=p.title, price_mnt=p.price_mnt,
                              includes=list(p.includes)) for p in PACKAGES],
            'upgrades': [upgrade_quote(a.id, b.id) for i, a in enumerate(PACKAGES)
                         for b in PACKAGES[i + 1:]]}


def guard_legacy_order(body: dict) -> None:
    """Do not silently route a package purchase through legacy single-price invoices."""
    if any(key in body for key in ('package_id', 'target_package', 'catalog_version', 'upgrade_from')):
        raise ValueError('Шинэ багцын төлбөр хараахан идэвхжээгүй. Үнийн мэдээлэл зөвхөн танилцуулга.')
