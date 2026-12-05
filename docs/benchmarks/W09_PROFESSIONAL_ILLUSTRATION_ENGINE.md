# W09 professional illustration engine — offline candidate

Base commit `2416df65292621c7e21c91994d8b6adb38dfea1d`, tree
`25c7cfa17ffa4bde1feaf146274b288882356abe`.
Branch `codex/w09-professional-illustration-engine-20261205`.
Production **NOT_READY**. No inference, paid provider request, reservation, model
download, new real order, merge or deployment occurs in this task. Budget **$0**.
Historical ledger **20/20** remains exhausted; original reconciliation stays BLOCKED.

## Storyboard and four quality controls

`illustration_quality.py` adds structured anatomy, emotion, interaction and
composition declarations to W08 inputs. Stable W08 entity IDs are reused. It
accepts arbitrary story length/body plans; the distinct clockwork-fox/lantern test
uses a quadruped, multiple characters, partial occlusion and different camera
angles. It does not infer anatomy, emotion or actions from pixels.

Anatomy covers extra/missing limbs, duplicate/fused parts, joints, fingers and
natural poses. Expected counts are character/body-plan data, not a universal
two-leg rule. Occlusion or partial visibility never creates a missing-limb error.
A current operator-confirmed ISSUE yields quality **FAIL**. Unconfirmed user
claims and AI advisories cannot create operator labels or an automatic PASS.

Emotion binds feeling to facial expression, gaze and gesture. Interaction binds
actors, objects, contact and reciprocal action; presence is not an action test.
Composition declares wide/medium/close shot, camera, character positions, required
environmental context, focal action and visual focus. A room scene must retain
room/window/furniture context; a close-up can retain partial context instead of a
full room. The pipeline prompt explicitly rejects isolated blank-background poses.

`samples/w09_naran_storyboard.json` contains 13 **editorial DRAFT** pages grounded
in the unchanged original Mongolian manuscript. It is neither a recovered original
approval nor proof of a corrected image. The original W08 registry and approvals
are not changed. Missing canonical mother/craft/room references remain pending.

## Offline reference sheets

`reference_sheets.py` packs at most two approved source panels into each 1024px
sheet, with a separate exact 511px provider-wire image. At most four slots may be
used. Every required source stays represented or causes BLOCKED; none is silently
dropped. Source SHA, full dimensions, explicit crop, critical-detail focus box,
entity mapping, panel/wire boxes, crop PNG SHA, sheet SHA and provider-wire SHA
are recorded. Derived sheets do not overwrite originals or count as AI artwork.

The actual partial sheet uses only the historically owner-approved fictional
master and angle, whose SHA values match the existing checkpoint. That limited
historical source approval does not resolve live-order provenance or approve
new W08 declarations. Missing mother/object/room panels are reported explicitly.
Only verified approved sources may be rasterized; cover provenance HOLD cannot
be used as an approved reference. Future approved supporting/object/environment
references use the same generic packer.

Conservative numerical guards block source crops below 128px, panels below 128px
after the 511 transform, and declared critical focus details below 64px. These
thresholds are **not independent perceptual calibration**. Passing them cannot
establish recognizable identity or readable small details. The operator must
review the exact 511px sheet, with a hash-bound decision. UNKNOWN blocks readiness;
UNREADABLE is BLOCKED. No real generation has validated packed-sheet quality.

The existing licensed, SHA-pinned DejaVu font is reused. `providers.reference_png`
centralizes the unchanged existing RGB/511px/PNG transform; mocked transport tests
confirm identical wire bytes. The W08 provider receipt is reused, without another
live probe. Strict character reference protocol is not rewritten for packed sheets
and remains BLOCKED until independently validated.

## Storage, Studio and source separation

Additive migration 010 creates only `illustration_storyboards`,
`illustration_reviews` and `illustration_sheet_reviews`. Storyboard intent approval,
actual image quality review and exact sheet readability are independent decisions.
CAS and SHA/revision bindings reject concurrent or stale edits and reviews.
Original character/story/continuity tables and their payloads are untouched.

Open http://127.0.0.1:8776/studio and expand **W09 · Мэргэжлийн storyboard ба
зургийн чанар**. A selector groups all 13 pages. Each selected page displays its
own original sentence/artwork, storyboard, partial sheet and four review groups.
Normal admin order cards have the same editor before book generation. Images
that do not yet exist or fail verification cannot receive a new review.

`samples/w09_naran_observations.json` distinguishes owner-supplied observations
from prior ChatGPT PDF **AI_ADVISORY_ONLY** statements. Each localized observation
is linked to the original image SHA. Persisted W07 operator ratings remain a third
source and are not copied into new categories. Raw private notes stay out of
provider prompts and exported evidence. The unlocalized blank-background report
is bound to the book's image hashes in the evidence source index, not asserted as
a confirmed defect on every page.

Guesses and comparison sources are hidden until a new W09 human review is saved.
Then the UI compares the separate sources and previous persisted operator ratings,
without notes. Page10's apparent extra leg is recorded as **USER_REPORTED_SUSPECTED**;
automatic anatomy remains UNKNOWN and actual operator confirmation remains PENDING.
The regression's confirmed FAIL uses discarded synthetic test labels only.

## Pipeline, release and repair boundaries

New non-fixture Studio orders also receive server-owned `W09_ILLUSTRATION_V1`.
Existing orders are unchanged unless explicitly enrolled through a saved storyboard.
W08 locks still apply. W09 can address only the four-slot overflow using approved,
traceable packed sheets; other W08 blockers are retained. Storyboard, reference,
readback and current quality failures are checked before provider/capacity/receipt
mutation. Prompts carry the four controls and explicit sheet-index/panel mapping.
Receipts and asset metadata bind the professional input digest. Old artwork cannot
silently be reused under a different professional input.

No new trial is authorized by a storyboard or sheet approval. The pipeline needs
a separate, non-client-writable owner trial authorization tied to exact per-page
input digests, followed by every existing consent, payment and quota check. This
task provides no authorization issuance or generation action. A new order cannot
be used to bypass the exhausted Naran ledger.

An additional manual release check rejects confirmed FAIL and unreviewed UNKNOWN,
then leaves all original **143 release criteria** in force. Acknowledged occlusion
does not become a missing-limb FAIL or an automatic PASS. No automatic production
release is enabled.

Repair output is a review-required **DRAFT**, bound to current W09 review digest,
base image, professional input, target edit region and all other asset hashes.
It preserves approved face, hair, outfit and all outside-region pixels. Primary
body/anatomy repair still needs operator-verified face/hair/body protection masks.
Execution stays BLOCKED: no mask adapter or new generation permission exists.
Whole-image repair routes cannot bypass enrollment guards.

## Verification and next real trial

Focused regression and actual 390/768/1440 Chromium checks are in evidence. Fixture
submissions are synthetic and discarded. The actual browser only logs in, reads,
navigates and captures screenshots; it writes no review, storyboard or sheet
approval. The original 16 character values and 3 story reviews, protected tables,
artwork/manuscript/approval/ledger/payment protections remain unchanged.

Read-only export:

```powershell
.venv/test-env/Scripts/python.exe -X utf8 run_illustration_audit.py .venv/w09-audit-001
```

Before any future real trial: approve missing mother/craft/room references and
states, reconcile original live order/approval/cover/ledger, review exact 511px
sheets, approve W08/W09 intent, acknowledge unvalidated provider sheet behavior,
and provide a specific zero-paid-cost owner authorization and legitimate available
quota. Current quota remaining is zero; reset/new-order bypass is not permitted.
Mask-based repair needs an implemented and verified adapter. Independent calibration
and holdout remain NOT_RUN. Evidence's `next-real-trial-conditions.json` records
these conditions. **Real illustration quality improvement is NOT VALIDATED.**
