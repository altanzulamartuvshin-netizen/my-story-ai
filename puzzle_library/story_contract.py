"""Synthetic story intake and manuscript gate for the existing local Ollama pilot."""
import re

TOKEN = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
CYRILLIC = re.compile(r'[\u0400-\u04ff]')
GENDERS = ('girl', 'boy', 'other', 'unspecified')
TEMPERAMENTS = ('calm', 'curious', 'active', 'shy', 'sensitive', 'thoughtful', 'unspecified')


def bounded(value, limit, *, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise ValueError('Invalid text field')
    return value.strip()


def normalize_idea(idea):
    """Allow only selected fictional story inputs; never include photo/name fields."""
    if not isinstance(idea, dict):
        raise ValueError('Invalid idea')
    age = idea.get('age')
    gender = idea.get('gender', 'unspecified')
    temperament = idea.get('temperament', 'unspecified')
    if type(age) is not int or not 3 <= age <= 10:
        raise ValueError('Age outside local pilot (3-10)')
    if gender not in GENDERS or temperament not in TEMPERAMENTS:
        raise ValueError('Invalid profile choice')
    cast = idea.get('characters')
    if not isinstance(cast, dict) or set(cast) != {'main', 'support'}:
        raise ValueError('Main and support cast required')
    roster, seen = {}, set()
    for role in ('main', 'support'):
        if not isinstance(cast[role], list):
            raise ValueError('Invalid cast')
        roster[role] = []
        for row in cast[role]:
            cid = row.get('id') if isinstance(row, dict) else None
            if not isinstance(cid, str) or not TOKEN.fullmatch(cid) or cid in seen:
                raise ValueError('Unique stable character IDs required')
            seen.add(cid)
            roster[role].append({'id': cid})
    if not roster['main'] or not 1 <= len(seen) <= 6:
        raise ValueError('One to six characters required')
    limit = 110 if age <= 4 else 190 if age <= 6 else 350
    return {'age': age, 'gender': gender, 'temperament': temperament,
            'interest': bounded(idea.get('interest', 'art'), 80),
            'setting': bounded(idea.get('setting', 'forest'), 80),
            'lesson': bounded(idea.get('lesson', ''), 500, empty=True),
            'premise': bounded(idea.get('premise', ''), 1000, empty=True),
            'extra': bounded(idea.get('extra', ''), 300, empty=True),
            'reading_rule': f'Mongolian Cyrillic, at most {limit} characters per page; age-appropriate sentences',
            'page_text_limit': limit, 'characters': roster}


def validate_story(story, idea):
    """Require cover + 12 ordered pages and exact cast IDs. No approval is inferred."""
    if not isinstance(story, dict) or set(story) != {'title', 'cover_prompt', 'cover_characters', 'pages'}:
        raise ValueError('Invalid manuscript schema')
    known = {x['id'] for rows in idea['characters'].values() for x in rows}
    main = {x['id'] for x in idea['characters']['main']}
    used = set()

    def cast(ids):
        if (not isinstance(ids, list) or not 1 <= len(ids) <= 2
                or any(not isinstance(x, str) or x not in known for x in ids)
                or len(ids) != len(set(ids))):
            raise ValueError('Unknown cast, duplicate or reference-slot overflow')
        used.update(ids)

    def mn(value, limit):
        text = bounded(value, limit)
        if not CYRILLIC.search(text) or re.search(r'[A-Za-z]', text):
            raise ValueError('Mongolian Cyrillic text required')

    mn(story['title'], 80)
    bounded(story['cover_prompt'], 1000)
    cast(story['cover_characters'])
    if not main.intersection(story['cover_characters']):
        raise ValueError('Cover must show a main character')
    used.clear()
    pages = story['pages']
    if not isinstance(pages, list) or len(pages) != 12:
        raise ValueError('Exactly twelve narrative pages required')
    for i, page in enumerate(pages, 1):
        if (not isinstance(page, dict) or set(page) != {'page_id', 'text_mn', 'image_prompt', 'characters', 'setting', 'objects'}
                or page['page_id'] != f'page{i:02}'):
            raise ValueError('Invalid page schema or order')
        mn(page['text_mn'], idea['page_text_limit'])
        bounded(page['image_prompt'], 1000)
        bounded(page['setting'], 200)
        if not isinstance(page['objects'], list) or len(page['objects']) > 12:
            raise ValueError('Invalid scene objects')
        for obj in page['objects']:
            bounded(obj, 120)
        cast(page['characters'])
    if used != known:
        raise ValueError('Cast omitted from manuscript')
    return story


def selected_idea(intake):
    """Accept the existing fictional idea export only, not a real-photo intake."""
    if (not isinstance(intake, dict) or intake.get('schema_version') != 1
            or intake.get('stage') != 'STORY_IDEA_SELECTED_NOT_STORY_APPROVED'
            or intake.get('approval') != {'guardian_selected': True, 'story_approved': False}):
        raise ValueError('Explicit fictional idea selection required')
    idea = intake.get('selected_idea')
    profile = normalize_idea(idea)
    roster = {r['id']: role for role, rows in profile['characters'].items() for r in rows}
    cast = intake.get('cast')
    if cast is None:
        if roster != {'hero': 'main'}:
            raise ValueError('Cast export required')
    elif (not isinstance(cast, dict) or cast.get('mode') != 'synthetic_only'
          or cast.get('production_enabled') is not False or not isinstance(cast.get('characters'), list)):
        raise ValueError('Real photo and production intake blocked')
    else:
        actual = {}
        for row in cast['characters']:
            if not isinstance(row, dict) or row.get('reference_mode') != 'fictional_description':
                raise ValueError('Real photo intake blocked')
            cid, role = row.get('draft_id'), row.get('narrative_role')
            if not isinstance(cid, str) or cid in actual or role not in ('main', 'support'):
                raise ValueError('Invalid cast export')
            actual[cid] = role
        if actual != roster:
            raise ValueError('Cast and idea mismatch')
    return idea
