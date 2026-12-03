"""Adapter candidate for the existing private MY STORY AI engine.
No network calls on import, no provider fallback, no direct quota reservation.
Live use requires verified free quota, synthetic-only order and calibrated judge.
"""
from pathlib import Path


class LegacyCloudflareAdapter:
    def __init__(self, provider, budget_check, attempt_count, *, max_refs=1):
        if max_refs not in (1,2):raise ValueError('Only one or two references are allowed')
        self.provider=provider;self.budget_check=budget_check;self.attempt_count=attempt_count;self.max_refs=max_refs
        self.last_request_meta={}

    def generate(self, refs, prompt):
        # The canonical room is primary. The previous page is optional context only.
        # For localized repair the failed candidate is primary. On collage failure,
        # discard the failed collage as input and use the canonical room alone.
        primary=refs['room_anchor'] or refs['identity_master']
        if refs.get('repair_source') and not refs.get('single_reference'):
            primary=refs['repair_source']
        paths=[Path(primary)];role='PRIMARY: '+('repair candidate' if refs.get('repair_source')==primary else 'canonical room or approved identity')
        if self.max_refs==2 and not refs.get('single_reference'):
            secondary=refs['room_anchor'] if refs.get('repair_source')==primary else refs['identity_master']
            if secondary and Path(secondary) not in paths:
                paths.append(Path(secondary));role+='; SECONDARY: canonical anchor/identity only; never compose panels'
        self.budget_check();before=self.attempt_count()
        raw=self.provider.edit(paths,role+'\n'+prompt)
        if self.attempt_count()!=before+1:raise ValueError('Legacy SQLite attempt count mismatch; HOLD; never retry')
        if not isinstance(raw,bytes):raise ValueError('Legacy edit must return bytes')
        self.last_request_meta=dict(getattr(self.provider,'last_request_meta',{}))
        return raw


def bind_legacy(order, *, confirmed_zero_cost=False, confirmed_free_quota=False, max_refs=1):
    """Use engine.provider/order only; provider is the sole SQLite writer.
    V2.1 JSON reservations remain a conservative separate safety cap, not billing.
    Caller must use the existing isolated data directory and outer instance lock.
    """
    if (confirmed_zero_cost is not True or confirmed_free_quota is not True or order.get('synthetic_only') is not True
        or order.get('external_consent') is not True or order.get('mode')!='FREE_CF_BOOK'):
        raise ValueError('Synthetic/free pilot gates required')
    import engine
    def check():
        engine.check_cloud_stop();engine.capacity(order,1)
    def count():
        with engine.db() as c:return c.execute('SELECT count(*) FROM usage WHERE order_id=? AND kind=?',(order['id'],'image')).fetchone()[0]
    return LegacyCloudflareAdapter(engine.provider(order),check,count,max_refs=max_refs)
