# W07 real-book operator readiness

**PENDING_OPERATOR; original-live-order reconciliation BLOCKED; Production
NOT_READY.** The owner explicitly chose to leave reviews PENDING. No human
annotations were entered, and the existing eight DRAFTs were not falsely rebound
to operator review. This is not final book acceptance or production readiness.

Base commit `12fec641f1f98dd0877e234ce0032cb6db6efd5c`, tree
`6b0d6dbcab074008a42700ead67ab72e5e307f1e`.
Candidate `codex/w07-real-book-acceptance-20261205`.
[W07 evidence](../../EVIDENCE/w07_real_book_acceptance/README.md).

## Working local Studio

The existing W06 database remains at `.venv/w06-review-workspace/studio.sqlite3`;
it was not replaced, reinitialized or reimported. Actual artwork remains at
`.venv/w04-real-assets`. The running loopback endpoint is:

**http://127.0.0.1:8776/studio**

`acceptance_runtime.py` hosts the existing W06 Studio without starting its worker
or calling initialization/recovery routines. It validates the existing 58 cases
and 13 groups, disables AI, denies outbound sockets and blocks all POST routes
except login/logout and quality review/DRAFT/cached-plan saves. Engine provider,
reservation, capacity and active repair functions are also denied in this process.
A dedicated W07 session-cookie name avoids overwriting another Studio's session.
There is no signup, new-order, approval, payment, generation or reservation route
available through this runtime. It binds only to `127.0.0.1`.

The prior review workspace had no users. One local operator admin was created
without creating any review labels. Login details are in
`.venv/w07-operator-access.txt`, which is Git-ignored and not published. Existing
admins/passwords are preserved on restart. No password was printed in logs or
copied into evidence. A normal installed-Chrome URL-open command was issued.
Browser automation could not initialize because its kernel asset path was
unavailable; a visible target window was not independently verified. The live
HTTP endpoint, authenticated session, all 13 page groups and selected real-image
responses were verified directly. Do not describe the failed browser helper as
a new successful visual browser test; W06's browser evidence is reused.

The server is left running for the operator. The local process ID is recorded in
the ignored `.venv/w07-server.pid`; startup/error logs are also local. Existing
user Chrome/Node/Python processes were left alone. Only our own identified W07
Python processes were restarted during development. No Codespace, model download,
inference or external service was started.

If the runtime has stopped, use the existing environment and database:

```powershell
.venv/test-env/Scripts/python.exe acceptance_runtime.py --port 8776
```

The launcher refuses a missing database and uses the existing instance lock;
it does not create a replacement workspace. Open the localhost URL and use the
local operator access file. W06 continues to provide master, angle, page and
selected region in 13 page-group forms. AI predictions remain hidden until that
page's operator review is saved. No W07 advisory is loaded by the blind UI.

## Current review and repair state

Verified state: **58 PENDING cases, 13 groups, 0 operator page-review rows and
0 saved human case labels**. All eight existing DRAFTs are currently unlinked to
a saved operator review. The owner's instruction to leave them PENDING is a
workflow decision, not a HUMAN_APPROVED annotation.

`real_book_acceptance.py` reads the existing database in SQLite `mode=ro` by
default, closes the handle explicitly and exports counts, current digest links,
continuity requirements and a local reconciliation report. Its default snapshot
does not update the original DRAFT rows or create labels.

Eight exported continuity DRAFTs for pages 05–12 retain original image/reference
hashes and all 14 other image hashes. They add:

- Child: preserve master/angle face, hair, clothing, age, proportions and style;
  per-page identity remains UNKNOWN.
- Mother: one consistent fictional mother is required on 07, 08 and 12, but no
  approved mother appearance/reference was recovered. Face/hair/outfit are
  UNKNOWN, not invented. This remains an explicit prerequisite.
- Room: the draft contract's room/window location is retained; an approved room
  layout is UNKNOWN and must be established by the operator.
- Paper bird: one folded-paper design, with the contract's folding/torn/repaired/
  blue-wing state sequence. Exact canonical shape, base color and approved object
  reference remain UNKNOWN. A flat sheet/live bird is not a substitution rule.
- Generation, reservation and release remain disabled. These are requirements,
  not approved visual facts or instructions to generate now.

The user's supplied ChatGPT PDF observations are preserved separately as
**AI_ADVISORY_ONLY**, `human_approved=false`, outside the annotation database/UI.
Numbering is explicit: PDF cover = physical page 1, story page N = physical PDF
page N+1. The cover is not story page 1. The advisory does not turn any PENDING
case into a human decision.

After the operator actually saves reviews, export a fresh snapshot. Only when
explicitly requested, update DRAFTs bound to current saved operator reviews:

```powershell
.venv/test-env/Scripts/python.exe real_book_acceptance.py --output .venv/w07-next-snapshot
.venv/test-env/Scripts/python.exe real_book_acceptance.py --output .venv/w07-after-operator --update-reviewed-drafts
```

The opt-in update creates no human labels. It updates only pages with current
bound reviews and a real existing admin actor; remaining pages stay pending.
Its digest guards reuse W06's protections. It cannot approve identity, reserve
quota, repair an image or change a release gate. It was not run against the
actual review database while all pages were unreviewed.

## Original live order: read-only result

The canonical source and the other known local MyStory directory were checked
for approved data roots. The canonical engine storage is SQLite `orders.data`
plus `usage`, not just JSON files. The isolated review workspace's engine database
has zero engine orders and is not the original live database. No matching original
live order, approval/review digest or per-order usage ledger was found in the
checked local scopes. No remote runtime was started to obtain them.

Result: **BLOCKED**, with explicit scope in `live-order-reconciliation.json`.
The original checkpoint/archive image metadata agrees with the retained master,
angle and artwork hashes. This is pixel lineage evidence; it does not recover
the original live approval or review digest. Historical 20/20 usage is not treated
as a freshly audited live ledger, and the empty isolated engine database is not
treated as a quota reset. The master-only cover-reference hold remains unchanged.

When an authorized original data directory/backup becomes available, the snapshot
tool accepts additional read-only search roots:

```powershell
.venv/test-env/Scripts/python.exe real_book_acceptance.py --output .venv/w07-with-original --live-root C:/approved/original-data
```

Matching metadata is reported for manual reconciliation; it never automatically
becomes a verified production approval. Tokens, passwords and private order
payloads are not exported.

## Validation and remaining work

New focused regression: **9 tests + 11 subtests PASS** with external Python
networking forbidden. Checks cover the review-only POST allowlist, isolated
cookie, existing-admin preservation, explicitly closed read-only SQLite access,
pending pages not gaining labels/bound drafts, opt-in post-review DRAFT binding,
continuity UNKNOWN prerequisites and canonical SQLite reconciliation without
token disclosure or database changes. Unit stubs are software checks, not actual
human annotations. W06's 58-import/CAS/STALE/privacy/browser suites and the
459-call model benchmark were not rerun.

The runtime returned HTTP 200 for Studio, authenticated acceptance status and
master/angle/page10 PNGs. Its status reports 58 cases, 58 pending, zero human
review rows, worker off, zero new model/image/reservation/paid calls. Passwords,
database files and raw original artwork are excluded from GitHub evidence.

Remaining: operator review, per-page identity, approved mother/object/environment
continuity references, original-order/approval/ledger reconciliation, cover
provenance, independent calibration/holdout and exhausted generation ledger.
The 20/20 cap, original artwork/manuscript/approvals/payments and all 143 gates
are preserved. No merge, release or deployment was performed.
