"""Offline routing experiment; does not call, enroll or bypass Studio providers."""
import re

TOKEN = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
SHA256 = re.compile(r"[a-f0-9]{64}")


def _token(obj):
    return isinstance(obj, str) and TOKEN.fullmatch(obj) is not None


def plan(roster, pages):
    """Build deterministic QA records from already reviewed synthetic candidates."""
    by_id, result = {}, []
    for row in roster:
        cid = row.get("character_id")
        if not _token(cid) or cid in by_id or row.get("fictional") is not True:
            raise ValueError("unique fictional character ID required")
        if row.get("master_approved") is not True or not _token(row.get("revision")):
            raise ValueError("approved master revision required")
        for h in [row.get("master_sha256")] + ([row["angle_sha256"]] if row.get("angle_sha256") is not None else []):
            if not isinstance(h, str) or not SHA256.fullmatch(h):
                raise ValueError("invalid reference digest")
        by_id[cid] = dict(row)
    if not 1 <= len(by_id) <= 6:
        raise ValueError("bad roster size")

    def bind(cid, kind):
        row = by_id[cid]
        return {"character_id": cid, "reference_revision": row["revision"], "kind": kind,
                "sha256": row[kind + "_sha256"]}

    seen = set()
    for page in pages:
        key, ids = page.get("page_id"), page.get("character_ids")
        if not _token(key) or key in seen:
            raise ValueError("unique page ID required")
        seen.add(key)
        if not isinstance(ids, list) or not 1 <= len(ids) <= 2 or any(not _token(i) or i not in by_id for i in ids):
            raise ValueError("unknown cast or graph slot overflow; no truncation")
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate page character")
        refs = [bind(cid, "master") for cid in ids]
        if page.get("use_approved_angle") is True:
            if len(ids) != 1:
                raise ValueError("one slot per character on a dual-cast page")
            r = by_id[ids[0]]
            if r.get("angle_approved") is not True or r.get("angle_sha256") is None:
                raise ValueError("approved angle required")
            refs.append(bind(ids[0], "angle"))
        if len({r["sha256"] for r in refs}) != len(refs):
            raise ValueError("ambiguous duplicate image bytes in reference slots")
        result.append({"page_id": key, "slots": refs, "graph_size": len(refs), "scope": "qa_no_inference"})
    if not result:
        raise ValueError("need at least one page")
    return result
