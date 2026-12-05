"""Pinned distributable font bytes and the accompanying upstream license.

Filenames alone never establish a license. Overrides remain usable for screen
PDFs, but print preflight fails closed unless both source faces are verified.
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'assets/fonts/dejavu-2.37'
LICENSE_SHA256 = '7a083b136e64d064794c3419751e5c7dd10d2f64c108fe5ba161eae5e5958a93'
FACES = {
    '7da195a74c55bef988d0d48f9508bd5d849425c1770dba5d7bfc6ce9ed848954': 'DejaVuSans',
    'e6476c1b80502924294eed40894c5b18e06c181444ca953e5334262df9c27724': 'DejaVuSans-Bold',
}
LICENSE = 'Bitstream Vera / DejaVu license (permissive)'


def inspect(path):
    try:
        sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        notice = hashlib.sha256((ROOT / 'LICENSE').read_bytes()).hexdigest()
    except (OSError, TypeError):
        return None
    if sha not in FACES or notice != LICENSE_SHA256:
        return None
    return {'sha256': sha, 'postscript_name': FACES[sha], 'license': LICENSE,
            'license_sha256': notice, 'source': 'DejaVu 2.37 upstream release'}


def verify_pair(paths, embedded_names):
    if not isinstance(paths, list) or len(paths) != 2:
        return []
    evidence = [inspect(path) for path in paths]
    if not all(evidence):
        return []
    names = {name.split('+', 1)[-1] for name in embedded_names}
    if not names or not names <= {item['postscript_name'] for item in evidence}:
        return []
    return evidence
