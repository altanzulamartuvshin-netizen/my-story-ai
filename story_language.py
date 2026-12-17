"""Narrow editorial tripwires, not a Mongolian fluency or semantic safety judge.
Only applied to the extended cloud pilot. A clean result still needs human review.
"""
import re
import unicodedata
from collections import Counter
import story_privacy

WORD = re.compile(r'[\u0400-\u04ff]+', re.UNICODE)
# Observed failures in the fictional 20B smoke, not a general vocabulary ban.
SMOKE_ERRORS = ('өнгөний сэтгэлгээг', 'зургаан өнгөтэй зурааг',
                'сэтгэлээ гуталтай', 'зургуудыг гэртээ хаяж',
                'зурааг гэртээ хаяж', 'дүүдээ дуудах,')
PROMPT = ('Монгол хэлээр шууд сэтгэж, 3–5 настай хүүхдэд ээж нь уншиж өгөх мэт '
          'энгийн, амьд хэлээр бич. Нэг хуудсанд 1–2 богино өгүүлбэр, '
          'ойролцоогоор 5–15 үг. Жишээ: «БААТАР харандаагаа хайв.» '
          '«Олдохгүй болохоор жаахан гуниглав.» «Ээж ээ, надад туслаач!» '
          'Эдгээр жишээг хуулалгүй өөр түүх зохио. Нэрийг шаардлагатай үед л '
          'давт. Үйл явдал өмнөх хуудсаа үргэлжлүүлнэ. Төгсгөлд жижиг асуудал '
          'шийдэгдэнэ. Англиас үгчлэн бүү орчуул. Дүр, хувцас, орчин, '
          'эд зүйлсийн залгамж холбоог хадгал. Зургийн тайлбар тухайн '
          'өгүүлбэрийн үйлдэлтэй яг нийцнэ. Ярианы бөмбөлөг, зураг дээр бичиг '
          'бүү оруул. Гурван үнэхээр өөр үйл явдалтай үлгэр бич.')


class EditorialHold(ValueError):
    def __init__(self, codes):
        self.codes = sorted(set(codes))
        super().__init__('Editorial review required: ' + ', '.join(self.codes))


def inspect(plan, *, hero='БААТАР'):
    """Return stable issue codes only; never log customer names or story contents."""
    codes = set()
    if not isinstance(plan, dict):
        return ['INVALID_PLAN']
    pages = plan.get('pages', [])
    if not isinstance(pages, list) or len(pages) != 12:
        return ['PAGE_COUNT']
    codes.update(story_privacy.inspect(plan.get('title')))
    prefixes = Counter()
    phrases = Counter()
    normalized = set()
    for p in pages:
        if not isinstance(p, dict) or not isinstance(p.get('text'), str):
            codes.add('INVALID_PAGE')
            continue
        codes.update(story_privacy.inspect(p['text']))
        t = unicodedata.normalize('NFKC', p['text'])
        if isinstance(hero, str) and hero:
            t = t.replace(hero, 'БААТАР')
        t = t.casefold()
        if re.search(r'[a-z]', t) or not WORD.search(t):
            codes.add('NON_MONGOLIAN_TEXT')
        words = WORD.findall(t)
        if not 2 <= len(words) <= 22:
            codes.add('PAGE_WORD_COUNT')
        key = tuple(words)
        if key in normalized:
            codes.add('DUPLICATE_TEXT')
        normalized.add(key)
        if any(bad in t for bad in SMOKE_ERRORS):
            codes.add('OBSERVED_SMOKE_ERROR')
        w = words[1:] if words and words[0] == 'баатар' else words
        if len(w) >= 2:
            prefixes[tuple(w[:2])] += 1
        phrases.update({tuple(w[j:j+3]) for j in range(len(w)-2)})
        props = p.get('props', [])
        if not isinstance(props, list) or any(not isinstance(x, str) for x in props):
            codes.add('INVALID_PAGE')
            continue
        for value in [p.get('scene', ''), p.get('emotion', ''), p.get('location', ''), *props]:
            codes.update(story_privacy.inspect(value))
        if any('speech bubble' in x.casefold() for x in props):
            codes.add('UNWANTED_TEXT_PROP')
    if any(n >= 4 for n in prefixes.values()) or any(n >= 4 for n in phrases.values()):
        codes.add('REPETITIVE_PHRASING')
    return sorted(codes)


def require(plan, *, hero='БААТАР'):
    codes = inspect(plan, hero=hero)
    if codes:
        raise EditorialHold(codes)
