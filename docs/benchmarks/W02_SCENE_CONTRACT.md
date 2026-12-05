# W02 review contract v1

Release: **NOT_READY**. This is optional, deterministic expectation data for the
existing Studio review. There is no connection from this data to generation,
provider prompts, reservations, pixel recognition or release approval.

The normative schema is `scene_contract.validate`. Unknown fields fail closed.
`samples/scene_contract_paper_bird_v1.json` contains a synthetic plan, the exact
12 sentences from `tests/test_own_story.py`, and a matching draft contract. Its
cover remains separate. Nothing is attached to existing orders automatically.

| Field | Meaning and bounds |
| --- | --- |
| `version`, `status` | Version 1; `DRAFT` or `APPROVED` are distinct schema states. W02 persistence accepts **DRAFT only**. No approval action exists. |
| `plan_sha256`, `revision` | Exact existing `engine.story_digest` and character revision. No plan mutation or digest migration. |
| `cast` | 1–5 unique `cast_id` records, label ≤80 characters, `fictional: true`. |
| `places` | 1–8 unique `place_id` records with labels. |
| `objects` | 1–12 unique `object_id` records, label, kind, 1–8 state IDs, initial state, ≤12 unique allowed state transitions. |
| `pages` | Exactly 12 entries, ordered `page01`–`page12`; `current_page` must match 1–12. No cover entry. |
| Page `required_ids`, `forbidden_ids` | Unique known references, ≤25 each, disjoint. Proposed scene must include every required ID and no forbidden ID. |
| Page `scene` | Known `cast_ids`, `place_id`, `object_ids`, action ≤240 characters, state for every tracked object. Cast must exactly match required cast; extra characters fail. |
| Page `allowed_changes` | Exact object transitions from the previous page (or initial state), each also allowed by the object's registry. Silent resets and undeclared changes fail. |

IDs use the `cast_`, `place_`, `object_` prefixes followed by bounded lowercase
ASCII identifiers. State IDs are bounded lowercase ASCII identifiers. Contract
JSON is limited to 49,152 UTF-8 bytes. Text rejects control characters. Text and
operator reasons are data, rendered through `textContent`; they are never model
instructions. Off-scene object states are tracked for continuity; the UI shows
states only for objects expected on that page.

The paper-bird scenario requires mother and adhesive tape on page07, joint paper
repair on page08, blue wing markings on page09, a handmade folded paper bird and
no live bird on page10/11, and mother in page12's gratitude scene. Torn → repaired
→ blue wings is explicit. These are **validated declarations**, not observations
of the fixture image or any production artwork.

Both actions use the existing authenticated `POST /api/orders/{id}/action`,
require an administrator, an idle order in `BOOK_REVIEW`, exact `revision` and
`story_sha256`, and transactional compare-and-swap revisions:

- `save_scene_contract`: `contract`, `contract_revision` (0 for initial save).
  The contract's binding must also match. Edits increment `contract_revision`.
- `draft_scene_repair`: `page_id`, `contract_revision`, `repair_revision` (0 for
  the page's first draft), `review_digest`, `target_ids`, `reason` (≤400
  characters), and `observation` (`UNKNOWN` or `OPERATOR_OBSERVED_ISSUE`). The
  review digest must equal both the stored and freshly computed asset-review
  digest. Page-specific edits increment `repair_revision`.

For a synthetic fixture order, copy the sample's **contract** into the first
action and set its binding to that order's current digest/revision. This is an
explicit admin API operation; there is no new contract editor or automatic
sample attachment. A real order with a different plan needs its own contract.

Storage is additive in `005_scene_contract_drafts.sql`, in Studio's database,
with order deletion cascading to drafts. Engine JSON and original files are not
saved or rewritten by either action. Contract edits, changed asset metadata or
new plan/character revisions make existing review drafts stale. The UI labels
these separately and returns to **NOT_REVIEWED** for current-image observations.
**UNKNOWN** means the operator cannot determine content. An
**OPERATOR_OBSERVED_ISSUE** is an operator statement, never an automated verdict.
Preview instructions are returned as structured `REVIEW_DATA_ONLY` with
`inference_authorized: false` and `pixel_validation: UNKNOWN`.

At 20/20, these drafts remain available. Actual regeneration keeps its existing
capacity/approval gates. The companion fixture path, live multi-cast block and
mandatory 13 × 11 character decisions are unchanged. W03 generation, provenance
repairs, calibrated visual QA, print changes, payment and deployment are deferred.

Offline checks (use a Python environment with the project's requirements,
pytest and Playwright; browser harness uses an already installed Chrome):

```powershell
python tests/run_w02_offline.py OUTPUT/unit-network.json -q tests/test_scene_contract.py tests/test_own_story.py tests/test_character_review.py tests/test_cast_policy.py tests/test_character_revision.py tests/test_live_book_factory.py tests/test_print_native_dpi.py tests/test_reader_access.py
python tests/browser_scene_contract.py OUTPUT/browser --chrome "C:/Program Files/Google/Chrome/Application/chrome.exe"
node --test tests/test_customer_live_contract.mjs
```

The Python runner denies external socket/DNS activity, with loopback allowed for
local HTTP tests. The browser harness aborts external requests, spies on provider,
reservation, capacity and active repair entry points, and compares complete
engine JSON, all original file hashes and usage rows before/after. Screenshots
show a reused synthetic image and carry no pixel-quality or identity claim.
