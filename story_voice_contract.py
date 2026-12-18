"""Revision-bound, explicitly assigned character dialogue. No API or media calls.

The text of the approved manuscript is authoritative. A speaker is assigned to
each exact contiguous portion of that text, never inferred from quotation marks,
names, keywords, or the position of a voice in a provider UI.
"""
import hashlib
import json
import re
from story_privacy import inspect
from eleven_turbo_batch import valid_voice

MODEL = "eleven_v4"
LANGUAGE = "mn"
FORMAT = "mp3_44100_128"
ROLE = re.compile(r"[a-z][a-z0-9_]{0,39}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
MAX_LINES = 240
MAX_CHARS = 14000
MAX_UTTERANCE = 130
# A bounded local, fictional-character effect, not a provider voice or clone.
YOUNG_CARTOON = "cartoon_young_v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf8")


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require_text(value, limit):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or inspect(value.replace("\n", " ").replace("\r", " ").replace("\t", " "))):
        raise ValueError("Invalid text or privacy tripwire")
    return value


def pronunciation_rules(rules):
    """Explicit, private phrase-to-pronunciation map; never rewrite source text."""
    if rules is None:
        return []
    if not isinstance(rules, list) or len(rules) > 32:
        raise ValueError("At most 32 pronunciation corrections are allowed")
    checked = []
    seen = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"source", "spoken"}:
            raise ValueError("Pronunciation needs source and spoken phrase")
        source, spoken = rule["source"], rule["spoken"]
        for phrase in (source, spoken):
            require_text(phrase, 50)
            if not 1 <= len(phrase.split(" ")) <= 4 or not all(w.isalpha() for w in phrase.split(" ")):
                raise ValueError("Correct only short words/phrases, not sentences or punctuation")
        if source == spoken or source in seen:
            raise ValueError("Duplicate or unchanged pronunciation correction")
        seen.add(source)
        checked.append({"source": source, "spoken": spoken})
    return checked


def pronounce(text, rules, used):
    matches = []
    for rule in rules:
        for match in re.finditer(r"(?<!\w)" + re.escape(rule["source"]) + r"(?!\w)", text):
            matches.append((match.start(), match.end(), rule))
    output, cursor = [], 0
    for start, end, rule in sorted(matches, key=lambda m: (m[0], m[1])):
        if start < cursor:
            raise ValueError("Overlapping pronunciation corrections; choose an exact phrase")
        output.extend((text[cursor:start], rule["spoken"]))
        used.add(rule["source"])
        cursor = end
    output.append(text[cursor:])
    return "".join(output)


def compile_contract(title, pages, assignments, cast, revision, pronunciations=None, voice_effects=None):
    """Cover title + body, exact coverage; no inferred or default voices."""
    require_text(title, 160)
    if type(revision) is not int or revision < 1:
        raise ValueError("Positive manuscript revision required")
    if not isinstance(pages, list) or not 1 <= len(pages) <= 60:
        raise ValueError("1–60 story pages required")
    source = [title, *[require_text(p, 3000) for p in pages]]
    if sum(map(len, source)) > MAX_CHARS:
        raise ValueError("Manuscript too long")
    if not isinstance(assignments, list) or len(assignments) != len(source):
        raise ValueError("Every page including cover requires speaker assignments")
    if not isinstance(cast, dict) or not 1 <= len(cast) <= 24:
        raise ValueError("Explicit character voice mapping required")
    voices = {}
    for role, choice in cast.items():
        if not isinstance(role, str) or not ROLE.fullmatch(role) or not isinstance(choice, dict) or set(choice) != {"voice_id", "label"}:
            raise ValueError("Invalid role or voice record")
        valid_voice(choice["voice_id"])
        require_text(choice["label"], 128)
        voices.setdefault(choice["voice_id"], []).append(role)
    for roles in voices.values():
        if len(roles) > 1 and set(roles) != {"narrator", "grandmother"}:
            raise ValueError("Distinct character voices required; narrator/grandmother may share")
    rules = pronunciation_rules(pronunciations)
    if voice_effects is None:
        voice_effects = {}
    if not isinstance(voice_effects, dict) or any(role not in cast or role == "narrator" or preset != YOUNG_CARTOON for role, preset in voice_effects.items()):
        raise ValueError("Unsupported voice effect or speaker; owner must select a known preset")
    pronounced = set()
    content = []
    used = set()
    line_no = 0
    for i, (text, parts) in enumerate(zip(source, assignments)):
        if not isinstance(parts, list) or not parts:
            raise ValueError("Empty speaker assignments")
        if i == 0 and (len(parts) != 1 or not isinstance(parts[0], dict) or parts[0].get("role") != "narrator"):
            raise ValueError("Cover must have narrator")
        exact = []
        lines = []
        for part in parts:
            if not isinstance(part, dict) or set(part) != {"role", "text"}:
                raise ValueError("Each line requires role and exact manuscript substring")
            role = part["role"]
            if not isinstance(role, str) or role not in cast:
                raise ValueError("Unassigned speaker; no fallback")
            fragment = require_text(part["text"], MAX_UTTERANCE + 20)
            original = fragment.strip()
            spoken = pronounce(original, rules, pronounced)
            require_text(spoken, MAX_UTTERANCE)
            if len(original) > MAX_UTTERANCE or "\n" in spoken or "\r" in spoken or "\t" in spoken:
                raise ValueError("Split long speech into approved short utterances")
            line_no += 1
            if line_no > MAX_LINES:
                raise ValueError("Too many utterances")
            used.add(role)
            exact.append(fragment)
            line = {"id": line_no, "role": role, "text": fragment,
                    "spoken": spoken, "voice_id": cast[role]["voice_id"]}
            if role in voice_effects:
                line["voice_effect"] = voice_effects[role]
            lines.append(line)
        if "".join(exact) != text:
            raise ValueError("Speaker lines do not cover exact approved manuscript")
        content.append({"page": i, "text": text, "lines": lines})
    if set(cast) != used:
        raise ValueError("Voice mapping includes unused roles")
    if pronounced != {r["source"] for r in rules}:
        raise ValueError("Pronunciation correction does not match an exact source phrase")
    result = {"schema": 1, "model_id": MODEL, "language_code": LANGUAGE,
              "output_format": FORMAT, "revision": revision,
              "source_sha256": sha(source), "cast": json.loads(canonical(cast)),
              "pages": content}
    if rules:
        result.update(schema=2, pronunciations=rules)
    if voice_effects:
        result.update(schema=3, voice_effects=dict(voice_effects))
    result["binding_sha256"] = sha(result)
    return result


def validate(contract):
    if not isinstance(contract, dict):
        raise ValueError("Invalid contract")
    try:
        pages = contract["pages"]
        if not isinstance(pages, list) or len(pages) < 2:
            raise ValueError("Invalid pages")
        rebuilt = compile_contract(pages[0]["text"], [p["text"] for p in pages[1:]],
            [[{"role": l["role"], "text": l["text"]} for l in p["lines"]] for p in pages],
            contract["cast"], contract["revision"], contract.get("pronunciations"), contract.get("voice_effects"))
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Malformed contract") from exc
    if canonical(rebuilt) != canonical(contract):
        raise ValueError("Story, voice mapping, model or digest changed")
    return rebuilt


def utterances(contract):
    return [dict(line, page=p["page"]) for p in validate(contract)["pages"] for line in p["lines"]]


def current_for_order(order, contract):
    """Check exact source + explicit approved engine plan; legacy readiness is not enough."""
    import engine
    c = validate(contract)
    plan = order["plan"]
    current = engine.story_digest(order)
    if order.get("story_approval_sha256") != current or not engine.story_ready(order):
        raise ValueError("Approve current manuscript before its voices")
    if c["source_sha256"] != sha([plan["title"], *[p["text"] for p in plan["pages"]]]):
        raise ValueError("Stale manuscript: voice contract is for another revision")
    return current


def order_view(order):
    record = order.get("story_voice")
    if not isinstance(record, dict):
        import engine
        status = "NOT_CONFIGURED" if order.get("story_approval_sha256") == engine.story_digest(order) else "MANUSCRIPT_APPROVAL_REQUIRED"
        return {"status": status, "generation_allowed": False}
    try:
        contract = validate(record["contract"])
        plan_sha = current_for_order(order, contract)
        if record["plan_sha256"] != plan_sha:
            raise ValueError("Plan changed")
    except (ValueError, KeyError, TypeError):
        return {"status": "STALE", "generation_allowed": False}
    approved = record.get("approved_binding") == contract["binding_sha256"]
    consent = record.get("provider_text_consent_binding") == contract["binding_sha256"]
    return {"status": "APPROVED_FOR_PRIVATE_AUDITION" if approved and consent else "AWAITING_APPROVAL",
            "contract": contract, "approved_binding": record.get("approved_binding"),
            "provider_text_consent_binding": record.get("provider_text_consent_binding"),
            "plan_sha256": plan_sha, "generation_allowed": False,
            "commercial_release_allowed": False}
