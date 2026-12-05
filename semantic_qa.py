"""Experimental scene comparison of blind local-model observations.

No generator, order mutation, operator attestation or release approval. A model
prediction is never a verified identity. Human labels are used only afterwards
for evaluation and are never supplied to the observer.
"""
import hashlib
import json
import re
import scene_contract

VERSION = 1
UNKNOWN = 'UNKNOWN'
QUESTIONS = {
    'people_count': 'How many people are visibly present? Answer only one integer from 0 to 5, or UNKNOWN if uncertain.',
    'adult_woman': 'Is an adult woman visibly present? A young girl alone is not an adult woman. Answer only YES, NO, or UNKNOWN.',
    'adhesive_tape': 'Is a roll or strip of adhesive tape clearly visible? Do not count ordinary paper as tape. Answer only YES, NO, or UNKNOWN.',
    'joint_paper_repair': 'Are a child and an adult woman visibly repairing torn paper together? Answer only YES, NO, or UNKNOWN.',
    'blue_wings': 'Are clearly blue markings visible on the wings of the bird-shaped object? If the object or its wings are unclear answer UNKNOWN. Answer only YES, NO, or UNKNOWN.',
    'bird_material': 'Classify the visible bird-shaped object. Answer only PAPER_CRAFT for a handmade paper craft, LIVE_BIRD for a feathered living bird, or UNKNOWN if unclear or absent.',
    'adult_child_interaction': 'Are a child and an adult woman visibly interacting with each other? Answer only YES, NO, or UNKNOWN.',
    'torn_paper': 'Is paper with a visibly torn or damaged edge present? Answer only YES, NO, or UNKNOWN.',
}


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def parse_answer(feature, answer):
    if not isinstance(answer, str) or len(answer) > 2000:return UNKNOWN
    value = answer.strip().upper().strip(' .!\n\r\t').replace(' ', '_')
    if feature == 'people_count':
        return int(value) if re.fullmatch('[0-5]', value) else UNKNOWN
    if feature == 'bird_material':
        return value if value in ('PAPER_CRAFT', 'LIVE_BIRD', UNKNOWN) else UNKNOWN
    return value if feature in QUESTIONS and value in ('YES', 'NO', UNKNOWN) else UNKNOWN


def observation(calls, *, consistency=True):
    """Strict output enums; explanatory/truncated text remains UNKNOWN."""
    values = {feature: parse_answer(feature, calls.get(feature, {}).get('answer')) for feature in QUESTIONS}
    boxes = calls.get('person_detection', {}).get('boxes')
    valid_boxes = (isinstance(boxes, list) and len(boxes) <= 5 and all(
        isinstance(box, dict) and set(box) == {'x_min', 'y_min', 'x_max', 'y_max'}
        and all(type(v) in (int, float) and 0 <= v <= 1 for v in box.values())
        and box['x_min'] < box['x_max'] and box['y_min'] < box['y_max'] for box in boxes))
    if not valid_boxes or values['people_count'] != len(boxes):values['people_count'] = UNKNOWN
    if consistency and (values['adult_woman'] == 'NO'
                        or type(values['people_count']) is int and values['people_count'] < 2):
        for feature in ('joint_paper_repair', 'adult_child_interaction'):
            if values[feature] == 'YES':values[feature] = UNKNOWN
    return values


def compare_page(page, contract, values, semantic_ids):
    """Stable IDs come from a separately reviewed protocol, never model text."""
    if set(semantic_ids) != {'mother', 'tape', 'paper_bird', 'live_bird', 'actions'}:
        raise ValueError('Malformed semantic protocol')
    cast_ids = {row['cast_id'] for row in contract['cast']}
    object_ids = {row['object_id'] for row in contract['objects']}
    if (not isinstance(semantic_ids['mother'], str) or semantic_ids['mother'] not in cast_ids
            or any(not isinstance(semantic_ids[key], str) or semantic_ids[key] not in object_ids
                   for key in ('tape', 'paper_bird', 'live_bird'))):
        raise ValueError('Unknown protocol scene ID')
    if (not isinstance(semantic_ids['actions'], dict) or any(key not in {p['page_id'] for p in contract['pages']}
            or not isinstance(rules, list) or len(rules) > 2
            or any(rule not in ('joint_paper_repair', 'adult_child_interaction') for rule in rules)
            or len(set(rules)) != len(rules)
            for key, rules in semantic_ids['actions'].items())):
        raise ValueError('Invalid action protocol')
    expected = [('people_count', len(page['scene']['cast_ids']), list(page['scene']['cast_ids']))]
    if semantic_ids['mother'] in page['required_ids']:
        expected.append(('adult_woman', 'YES', [semantic_ids['mother']]))
    if semantic_ids['tape'] in page['required_ids']:
        expected.append(('adhesive_tape', 'YES', [semantic_ids['tape']]))
    bird = semantic_ids['paper_bird']
    state = page['scene']['state'].get(bird)
    if state == 'blue_wings' and bird in page['scene']['object_ids']:
        expected.append(('blue_wings', 'YES', [bird]))
    if bird in page['scene']['object_ids'] and state in ('repaired', 'blue_wings'):
        expected.append(('bird_material', 'PAPER_CRAFT', [bird, semantic_ids['live_bird']]))
    # Action rules are explicit protocol data, not inferred from manuscript wording.
    for rule in semantic_ids.get('actions', {}).get(page['page_id'], []):
        expected.append((rule, 'YES', [semantic_ids['mother'], bird]))
    if state == 'torn' and bird in page['scene']['object_ids']:
        expected.append(('torn_paper', 'YES', [bird]))
    checks = []
    for feature, wanted, targets in expected:
        actual = values.get(feature, UNKNOWN)
        status = UNKNOWN if actual == UNKNOWN else 'EXPERIMENTAL_MATCH' if actual == wanted else 'EXPERIMENTAL_ISSUE'
        checks.append({'feature': feature, 'expected': wanted, 'observed': actual, 'status': status,
                       'target_ids': targets, 'identity_proven': False})
    return {'page_id': page['page_id'], 'checks': checks, 'identity': UNKNOWN,
            'status': 'EXPERIMENTAL_ISSUE' if any(c['status'] == 'EXPERIMENTAL_ISSUE' for c in checks)
                      else UNKNOWN if any(c['status'] == UNKNOWN for c in checks) else 'EXPERIMENTAL_MATCH',
            'release_authorized': False}


def repair_drafts(comparisons, contract, input_manifest_sha256, protocol_sha256):
    drafts = []
    for row in comparisons:
        issues = [check for check in row['checks'] if check['status'] == 'EXPERIMENTAL_ISSUE']
        if not issues:continue
        page = next(p for p in contract['pages'] if p['page_id'] == row['page_id'])
        targets = sorted({target for check in issues for target in check['target_ids']})
        drafts.append({'page_id': row['page_id'], 'status': 'DRAFT', 'source': 'UNCALIBRATED_LOCAL_MODEL',
                       'observation': UNKNOWN, 'operator_review_required': True, 'target_ids': targets,
                       'reason': 'Локал загварын туршилтын зөрүү. Зурагтай тулгаж оператор баталгаажуулна.',
                       'suggested_expectations': page, 'failed_features': [check['feature'] for check in issues],
                       'input_manifest_sha256': input_manifest_sha256, 'protocol_sha256': protocol_sha256,
                       'plan_sha256': contract['plan_sha256'], 'revision': contract['revision'],
                       'generation_authorized': False, 'persisted_to_live_order': False})
    return drafts


def evaluate(comparisons, controls, human_cases):
    """Compare only predeclared human labels; UNKNOWN is not a correct negative."""
    if (not isinstance(human_cases, list) or not 1 <= len(human_cases) <= 100
            or any(not isinstance(case, dict) or not isinstance(case.get('page_id'), str)
                   or case.get('feature') not in QUESTIONS for case in human_cases)
            or len({(case['page_id'],case['feature']) for case in human_cases}) != len(human_cases)):
        raise ValueError('Invalid/duplicate human evaluation cases')
    predictions = {(row['page_id'], check['feature']): check['status'] for row in comparisons for check in row['checks']}
    predictions.update(controls)
    counts = dict(true_positive_issues=0, false_positive_issues=0, missed_issues=0,
                  correct_nonissues=0, model_unknown=0, human_unknown=0)
    rows = []
    for case in human_cases:
        label = case['violation']
        if type(label) is not bool and label != UNKNOWN:raise ValueError('Invalid human label')
        predicted = predictions.get((case['page_id'], case['feature']), UNKNOWN)
        if label == UNKNOWN:
            outcome = 'HUMAN_UNKNOWN';counts['human_unknown'] += 1
        elif predicted == UNKNOWN:
            outcome = 'MODEL_UNKNOWN';counts['model_unknown'] += 1
        elif predicted == 'EXPERIMENTAL_ISSUE':
            outcome = 'TRUE_POSITIVE_ISSUE' if label else 'FALSE_POSITIVE_ISSUE'
            counts['true_positive_issues' if label else 'false_positive_issues'] += 1
        elif predicted == 'EXPERIMENTAL_MATCH':
            outcome = 'MISSED_ISSUE' if label else 'CORRECT_NONISSUE'
            counts['missed_issues' if label else 'correct_nonissues'] += 1
        else:raise ValueError('Unknown experimental verdict')
        rows.append(case | {'prediction': predicted, 'outcome': outcome})
    scorable = sum(type(case['violation']) is bool for case in human_cases)
    covered = scorable - counts['model_unknown']
    unknown_issues = sum(row['outcome'] == 'MODEL_UNKNOWN' and row['violation'] is True for row in rows)
    return {'counts': counts, 'unknown_on_known_issues': unknown_issues,
            'unresolved_known_issues_including_unknown': counts['missed_issues'] + unknown_issues,
            'scorable': scorable, 'model_coverage': covered / scorable if scorable else None,
            'rows': rows, 'scope': 'ONE_BOOK_PRIOR_OPERATOR_COMPARISON; NOT_INDEPENDENT_CALIBRATION',
            'production': 'NOT_READY'}
