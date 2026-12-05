# W06 Studio review integration

The existing Studio now has an admin-only, page-grouped quality workspace for
Naran's actual existing AI artwork. It imports all **58** W05 review records
(6 signals and 52 character regions), compares references/crops in one page
form, saves bound human observations and prepares review-only repair packages.
**Production NOT_READY.** This integration does not improve W05 detection or
resolve the bird, calibration, holdout or cover-provenance blockers.

Canonical base: `8337155efdd11c977464f78272a1b0dd8e550693`, tree
`c2899051e602f39eec55f7db894a3b3a4d6e4bc1`.
Candidate: `codex/w06-product-quality-integration-20261205`.
[Screenshots, checkpoint and evidence](../../EVIDENCE/w06_product_quality_integration/README.md).

## Review workflow

Sign in as an admin at `/studio`, then import the 58 reviews in **Номын чанарын
хяналт**. The import is transactional and idempotent. Cover plus 12 pages are
grouped into 13 selector entries, rather than 58 screens. Master, approved angle,
selected page and selected region appear together; mobile uses a two-by-two
grid. Region buttons switch among body, hair context, face and clothing crops.
All artwork comes from the W04 SHA-bound local image directory; no image is
generated, edited, replaced or uploaded.

Before saving a page, the annotation API returns **no model comparison** and
withholds draft payloads. No cosine scores, model guesses or failed-feature
verdicts are sent to the annotation view. The operator can inspect the explicitly
unapproved Scene Contract expectations, choose a label for each page record,
optionally record a scene-level observation and add a private admin note.
UNKNOWN is an allowed explicit observation; import never supplies human labels.

Save is per page and requires the exact set of that page's case IDs. On successful
save, a comparison appears with separately identified automatic suggestions,
human-confirmed issues and UNKNOWN. Uncalibrated similarities are disclosed only
then and remain identity UNKNOWN. Page selection/reload restores saved labels
and notes. Customer sessions cannot read the dataset, images, reviews, plans,
drafts or notes. Logout clears the private DOM, including in-flight response
protection. Text is rendered with `textContent`, not HTML interpolation.

## Context integrity and stale protection

The W05 evidence index has a pinned SHA-256. Imported queues, report, qualitative
appearance context, general protocol and all 45 image receipts must match its
file hashes. Each receipt must match its input image SHA. The W04 checkpoint,
15-image manifest, approved master/angle hashes and derived experimental
contract hash/revision are linked before import. Stable signal IDs are retained;
character IDs are deterministic hashes of image/region/box. Import checks all
58 IDs and exact counts.

The review binding includes the page image, both references, contract revision,
contract/plan hashes, source context and per-model receipt hashes. A distinct
**experimental review-context digest** is used. It is not a recovered production
approval or the original live order's review digest. The original persisted
production order/plan is not available in this checkout, so this workspace is
kept separate from engine orders and approvals. No experimental contract is
silently promoted or attached to a live order.

Every read/save rechecks source integrity and actual image bytes. Modified or
missing images, references, contract/source files, imported cases, stored snapshot
or review digest make affected data STALE and hide comparisons. A changed page
image invalidates that page; changed references or source context invalidate
their dependent reviews. Save uses a monotonically increasing page version with
SQLite compare-and-swap. Stale browser versions and old binding/review digests
cannot overwrite current observations or create current drafts. Stored historical
observations remain available for explicit reconciliation; they are not approvals.
Restoring identical original bytes restores the same hash context.

Migration `007_product_quality.sql` adds only separate dataset/case/review/draft
tables. No order, approval, usage or payment schema/record is migrated or rewritten.

## Repair packages and speed policy

Import prepares eight PENDING-review DRAFT packages for pages 05–12, covering
the prior known issues/uncertainty and unscored alerts. Payloads are withheld from
the annotation response until page review is saved. Each package specifies the
page's required cast, object registry/required and forbidden IDs, action and state
expectations; reference hashes; original image hash; features to preserve; and
all 14 other image hashes. These are proposals, including uncertain cases,
not eight newly confirmed visual errors.

After saving a page, an operator can rebind its DRAFT to the current human-review
digest. A subsequent review edit makes older work drafts stale. The package
retains `generation_authorized=false`, `reservation_authorized=false`,
`persisted_to_live_order=false` and `operator_review_required=true`.
No engine provider, reserve, capacity, active repair or image-generation operation
is called by this module.

The selectable review plan uses Moondream2 as the fast first stage and optionally
Florence-2/DINOv2 for regions. **This W06 path only reuses cached receipts.** It
stores selected model/region plans; it does not execute models or introduce a new
worker. This prepares the policy/plan interface without repeating W05's 459 calls.
No automatic release gate is enabled. All three existing model directories were
inventoried; no new weights, packages, Codespace or hosted API were needed.

## Local use

The isolated prepared review database is at
`.venv/w06-review-workspace/studio.sqlite3`. It contains 58 PENDING cases, zero
human review rows, eight DRAFT proposals and zero engine orders. No test labels
or test login account were transferred into it. To use it, create an operator
account interactively and start the existing Studio with a free localhost port:

```powershell
$env:STORY_DATA_DIR = "$PWD/.venv/w06-review-workspace"
$env:STORY_QUALITY_IMAGE_DIR = "$PWD/.venv/w04-real-assets"
$env:STORY_ENABLE_AI = '0'
.venv/test-env/Scripts/python.exe studio.py --init-admin local_reviewer
.venv/test-env/Scripts/python.exe studio.py --port 8776
```

Create the admin only once; choose the password at the existing interactive prompt.
Use a different free port if another service already uses 8776. Existing user
Chrome/Node/Python processes were inventoried and left alone; tests used new
headless browser contexts and dynamically allocated local ports. Existing Studio
deployments can apply the new migration on normal initialization and import via
the admin UI, using their own explicitly configured image directory.

## Validation

Focused regression: **9 tests + 8 subtests passed**, including two existing
authentication/owner-isolation checks needed by the changed Studio boundary.
New tests verify 58-record lossless/idempotent import, before-save blinding,
save/reload, CAS, image/contract/receipt/snapshot/review-digest invalidation,
admin authorization, private notes and DRAFT/plan behavior with inference,
reservation and active-repair functions mocked to fail if called. Both JS files
pass `node --check`. Old full suites and W04/W05 model benchmarks were not rerun.

Real Chromium **158.0.8127.108**, with application CSP intact, passed at
**390 / 768 / 1440**. Every page group and real image/crop was loaded at every
width. The browser tested keyboard save, reload, post-save comparison, stale CAS,
changed isolated image bytes, DRAFT and cached-plan creation, customer GET/POST
denials, private-note isolation and logout DOM cleanup. No horizontal overflow,
page errors or external browser requests occurred. Screenshots were visually
inspected. Early harness failures (CSP-incompatible wait and select label) were
fixed before the final successful run; CSP was not weakened.

Browser/unit submissions are explicitly **SYNTHETIC_TEST_NOT_HUMAN** in discarded
isolated databases, not fabricated human annotations. The separate prepared
review store remains **58 PENDING, 0 human reviews**. No real-child photos were
used. New model calls, new AI images and paid API calls are all **0**; the 20/20
cap, approved assets/manuscript, prior evidence, usage ledger, payment protections,
cover hold and all 143 release criteria remain unchanged. No merge or deploy.
