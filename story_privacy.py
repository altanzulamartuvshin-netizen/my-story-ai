"""Conservative deterministic PII tripwires for *generated* story drafts.

Not a general Mongolian name/address recognizer or proof of anonymity. Only
stable issue codes are returned; never include the matching private text.
"""
import re
import unicodedata

_PATTERNS = {
    'CONTACT_EMAIL': re.compile(r'[^\s@]+@[^\s@]+\.[^\s@]+', re.I),
    'CONTACT_LINK': re.compile(r'https?\s*:\s*/\s*/|www\s*\.', re.I),
    'CONTACT_NUMBER': re.compile(r'(?<!\d)\d(?:[\s.()\-]*\d){7,}(?!\d)'),
    'MN_REGISTRATION': re.compile(r'(?<![\w])(?:[А-ЯЁӨҮ]{2})[\s\-]*\d(?:[\s\-]*\d){7}(?!\d)', re.I),
}


def inspect(text):
    if not isinstance(text, str):
        return ['INVALID_TEXT']
    normalized = unicodedata.normalize('NFKC', text)
    codes = set()
    if any(unicodedata.category(ch) in ('Cc', 'Cf') for ch in normalized):
        codes.add('INVISIBLE_CONTROL')
    # Remove format controls before matching so zero-width characters do not
    # defeat a number/identifier check. NFKC converts fullwidth digits.
    normalized = ''.join(ch for ch in normalized if unicodedata.category(ch) != 'Cf')
    for code, pattern in _PATTERNS.items():
        if pattern.search(normalized):
            codes.add(code)
    return sorted(codes)
