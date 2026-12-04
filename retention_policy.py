"""Non-destructive retention preview. No expiry enforcement, deletion or export.
Dates are proposals anchored to the first recorded successful book release, not upload
or last access. Shared child photos, backups and provider records require separate policy.
"""
from collections import Counter

BOOK_DAYS = 30
SOURCE_DAYS = 7
DAY = 86400
ENTITLED = ('PAID', 'SANDBOX_PAID', 'PILOT_AUTHORIZED', 'REFUND_REQUESTED')


def book_available(state, payment):
    return state == 'READY' and payment in ENTITLED


def view(c, order_id, state, payment, *, now):
    result = {'policy': 'PROPOSED_ONLY', 'auto_delete': False,
              'book_days': BOOK_DAYS, 'source_days': SOURCE_DAYS,
              'ready_at': None, 'book_review_at': None, 'source_review_at': None,
              'book_review_due': False, 'source_review_due': False,
              'status': 'HOLD_NOT_READY', 'shared_photos_excluded': True,
              'backups_excluded': True, 'provider_records_excluded': True}
    if state != 'READY':
        return result
    if not book_available(state, payment):
        return {**result, 'status': 'HOLD_PAYMENT_REVIEW'}
    if c.execute("SELECT 1 FROM jobs WHERE order_id=? AND state IN ('QUEUED','RUNNING')", (order_id,)).fetchone():
        return {**result, 'status': 'HOLD_ACTIVE_JOB'}
    created = c.execute("SELECT MIN(created) FROM audit WHERE order_id=? AND action='CREATE'", (order_id,)).fetchone()[0]
    ready = c.execute("SELECT MIN(created) FROM audit WHERE order_id=? AND action IN ('finish_fixture','finish_live')", (order_id,)).fetchone()[0]
    if type(created) is not int or type(ready) is not int or not 0 < created <= ready <= now:
        return {**result, 'status': 'HOLD_MISSING_RELEASE_EVIDENCE'}
    book_at, source_at = ready + BOOK_DAYS * DAY, ready + SOURCE_DAYS * DAY
    return {**result, 'ready_at': ready, 'book_review_at': book_at,
            'source_review_at': source_at, 'book_review_due': now >= book_at,
            'source_review_due': now >= source_at,
            'status': 'REVIEW_DUE' if now >= source_at else 'PROPOSED_WINDOW'}


def summary(c, *, now):
    """Aggregate only; no child names, order ids, photo bytes, or filesystem paths."""
    counts = Counter()
    book_due = source_due = 0
    for row in c.execute('SELECT id,state,payment_state FROM orders').fetchall():
        status = view(c, row[0], row[1], row[2], now=now)
        counts[status['status']] += 1
        book_due += int(status['book_review_due'])
        source_due += int(status['source_review_due'])
    return {'policy': 'PROPOSED_ONLY', 'auto_delete': False,
            'book_days': BOOK_DAYS, 'source_days': SOURCE_DAYS,
            'book_review_due': book_due, 'source_review_due': source_due,
            'statuses': dict(counts)}
