# W08 visual continuity engine — offline candidate

Base: W07 `296940bea64687dabe979189ab6d6d8173fccb54`, tree
`7ac6ca3af99b34b34a295aa9e8a3a47a880f6e34`.
Candidate: `codex/w08-visual-continuity-engine-20261205`.
Production **NOT_READY**. New inference, images, downloads, reservations and paid
API calls: **0**. Historical generation ledger remains **20/20**.

## Four explicit declaration locks

`visual_continuity.py` validates reusable book registries, compiles inputs and
compares hash-bound observations without loading a vision model. Stable entity
IDs link characters, objects and environments across pages. Character attributes
include face, hair, clothing and proportions. Objects declare immutable material,
shape, color, named states and an explicit state-transition graph. State-specific
shape/color changes require a named state. A new material needs a distinct object
ID. Environments keep room, window structure and furniture attributes. Unknown
canonical features and missing reference images remain **UNKNOWN/PENDING**.

Story Continuity Lock has its own explicit approval, bound to the original plan,
all page actions, state/placement declarations and cover story moment. It is not
inferred from character approval. Offscreen objects retain their last known
state. Allowed object moves are checked independently of structural appearance;
camera, pose and perspective are not immutable features. Cover is outside story
page numbering and must name a story moment with compatible object states.

The registry is a draft until the operator verifies its completeness against the
manuscript. Scaffolding from plan props/location cannot discover unnamed recurring
entities or recognize pixels. The editor permits adding any fictional characters,
objects, environments and page requirements. Missing evidence never becomes PASS.

## Studio, storage and privacy

Open the existing `http://127.0.0.1:8776/studio` and expand **W08 · Дүр, эд зүйл,
орчин ба үйл явдлын түгжээ** below the existing review forms. The same editor is
available on normal admin order cards before book generation.

Operators can edit attributes, select existing illustrated references, edit all
scene/state/transition/placement declarations, save/reload the draft and explicitly
approve each reference lock and the story lock. CAS rejects stale concurrent edits.
Changes revoke only affected approvals. Changed story/revision bindings fail
closed and require explicit reconciliation. Original character/story review rows
are never migrated or rewritten. Migration 009 only creates a separate
`continuity_registries` table. No original order or asset is replaced.

Only admin routes expose this metadata. API access is denied to customers. Private
operator notes are neither exported nor injected into generation prompts. The
local input retains the original sentence and previous story event. Provider
prompts contain separately reviewed `prompt_label` and `prompt_action` art
directions, not the original manuscript, title or display names. Non-ASCII or
UNKNOWN provider descriptions block readiness until reviewed. JSON is treated as
descriptive data. Existing consent, quota, payment and release checks remain.

## Connection to the main scene pipeline

New non-fixture Studio orders receive the server-owned `W08_LOCKS_V1` policy.
`studio_pipeline.build_book` checks all scene inputs before capacity, provider,
receipt or state mutation. `produce` checks again for cover/interior scenes and
uses the compiled prompt and exact verified reference order. Character master,
angle and strict sheet references may not be dropped. Strict character policy
prompts remain applied. Receipts and asset metadata record the registry digest;
artwork from an older input cannot silently be reused under a new lock.

Existing pre-W08 orders retain their prior behavior and approvals until explicitly
enrolled by saving a continuity registry. Technical fixtures remain fixtures.
Original generation regression tests explicitly represent this legacy cohort;
separate W08 tests assert mandatory policy on newly created orders, pre-call
blocking and positive compiled-input transport with a discarded fake model.
This task does not generate any real images.

Only entities present on the current page supply positive traits and object
states. Forbidden IDs have their own exclusion list; their states, material and
appearance are not copied into the prompt. In particular the old contract's
`object_live_bird: alive` registry entry never becomes an instruction to render
an animal. No forbidden entity needs a positive reference slot.

Provider capability was checked against the official [Cloudflare FLUX.2 klein
4B launch documentation](https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/)
and the existing multipart adapter. It supports four reference slots, with input
edges below 512px; the existing adapter uses 511px. A mocked wire test verifies
the actual slot names, order and resized bytes. Capacity overflow blocks input
readiness, never silently discards a required reference. **No live probe** was run.
Local generation adapters' runtime reference support remains UNKNOWN; no model
is downloaded or executed to resolve it. Existing W04/W05 receipts are reused.

## Localized repair conditions

A current saved review digest, exact base-image SHA, registry digest, explicit
target IDs and normalized edit region bind repair proposals. The approved primary
child, outside-region pixels and every other image/reference are preserved in the
proposal. Targets cannot replace the primary character. Proposals are always
review-required **DRAFT**. The current adapter has no implemented mask path, so
execution remains **BLOCKED**, generation/reservation false. Enrolled books cannot
use the old whole-image repair actions as a bypass.

## Real book and regression evidence

W08 started with **4 character review rows (16 saved character values)** and
**3 story review rows**. All were privately backed up and fingerprinted before
changes, including the original page12 version-2 row. They remain unchanged.
The actual live browser creates no labels, approvals or registry records.
The mother, paper-bird canonical fold, room reference and story lock remain PENDING.
Cover provenance HOLD and previous live-order/ledger reconciliation blockers
remain unresolved; a saved cover NONISSUE does not erase those blockers.

The real regression cases use original SHA-bound files for 01, 02, 09, 10, 11 and
cover. Page01 environment stays UNKNOWN. Page02's existing object discrepancy is
retained; its closed-window note is not promoted to an invented architecture
specification. The flat-paper and live-looking-bird observations are explicit
AI_ADVISORY_ONLY, not newly created human feature labels. Comparison of these
existing statements yields four advisory mismatches and two UNKNOWN. This is
**not new pixel recognition, measured detector improvement or independent model
accuracy**. W05's page10/11 model disagreement and identity remain UNKNOWN.

The distinct three-page clockwork-fox/copper-lantern story tests material, shape,
color, reversible states, an outdoor environment, allowed carrying/return moves,
cover timing, conflicting/stale observations and reference limits. This exercises
the same general compiler without Naran IDs in the engine.

Run the focused network-denied test suite and browser test recorded in evidence.
Read-only audit export:

```powershell
.venv/test-env/Scripts/python.exe -X utf8 run_continuity_audit.py .venv/w08-audit-001
```

The local `.venv/w08-before.json` and backup database are private preservation
inputs and must not be committed. Evidence publishes table/asset hashes and counts,
not raw rows, notes, credentials, original databases or model weights. Screenshots
are of the actual running Studio. No main merge or deployment is performed.
