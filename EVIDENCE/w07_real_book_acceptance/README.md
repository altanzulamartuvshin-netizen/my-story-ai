# W07 real-book operator readiness

**PENDING_OPERATOR + BLOCKED_PROVENANCE. Production NOT_READY.** The owner chose
to leave all reviews PENDING. No human decisions or approvals were invented.

Working local Studio: **http://127.0.0.1:8776/studio**.
The W07 review-only server is left running on loopback with the existing W06
database. Local login details are in `.venv/w07-operator-access.txt`; that ignored
file, its password and the database are not published.

Base: `12fec641f1f98dd0877e234ce0032cb6db6efd5c`.
Implementation: `ad0a84ef5b8fd98dc9da0324d473b21afdcffc57`.
Candidate: `codex/w07-real-book-acceptance-20261205`.
The subsequent evidence-only commit does not change implementation.

| Requirement | Observed state |
| --- | --- |
| Live localhost service | HTTP 200; authenticated acceptance status and master/angle/page10 images verified |
| Existing review data | 58 cases, 13 groups, current source binding; database not replaced/reimported |
| Actual operator annotations | **0 page review rows / 0 case labels saved; 58 PENDING** |
| Eight DRAFTs | Original rows unchanged; **0/8 linked to an operator review** |
| Continuity requirements | Eight exported DRAFTs add child, mother, environment and paper-bird sequence requirements; unknown approvals remain UNKNOWN |
| Original live order/approval/ledger | **BLOCKED**: no matching original order in checked local scopes |
| New regression | **9 tests + 11 subtests PASS** |
| Additional calls/cost | Model calls 0, AI images 0, reservations 0, paid API calls 0; historical 20/20 unchanged |

The runtime starts no worker, denies outbound sockets and permits only
login/logout plus review/DRAFT/cached-plan saves. Other POST operations, engine
generation/provider/reservation/capacity and active repair are blocked. W07 uses
an isolated session-cookie name so another Studio's cookie is not overwritten.
Existing admins are preserved; a local account was created only because this
review database initially had none. Startup creates no human annotations.

Browser automation could not initialize because its kernel asset path was
unavailable. An installed-Chrome URL-open command completed, but a visible target
window was not independently verified. The service and authenticated data/image
access were verified over HTTP. No new visual-browser PASS is claimed; W06's
existing viewport evidence is reused. The operator can open the localhost link
normally when ready.

- [acceptance-status.json](acceptance-status.json): commit/tree, owner decision, service, preservation and explicit blockers.
- [checkpoint.json](checkpoint.json): actual review counts and per-page DRAFT/review linkage.
- [runtime-verification.json](runtime-verification.json): authenticated live service response, 58/13 inventory and image access.
- [browser-opening.json](browser-opening.json): URL-open request and automation-helper limitation.
- [continuity-drafts.json](continuity-drafts.json): eight DRAFT-only exports, not operator-approved changes.
- [draft-updates.json](draft-updates.json): actual database post-review updates were not requested/executed.
- [live-order-reconciliation.json](live-order-reconciliation.json): read-only search scope and canonical SQLite audit; review engine database has zero orders and is not the original live ledger.
- [ai-advisory.json](ai-advisory.json): user-supplied ChatGPT PDF observations, **AI_ADVISORY_ONLY**, never written to human reviews or shown in the blind UI.
- [unit-summary.json](unit-summary.json), [unit-results.xml](unit-results.xml), [unit-network.json](unit-network.json): new W07 checks; no repeat of W06 import/UI/CAS or 459-call benchmark.
- [evidence.json](evidence.json): exact source and artifact hashes.
- [Runtime and post-operator instructions](../../docs/benchmarks/W07_REAL_BOOK_ACCEPTANCE.md).

Story numbering excludes the cover: physical PDF page 1 is the cover; story page
N is physical PDF page N+1. Advisory rows preserve that distinction.

The mother's approved appearance/reference, canonical paper-bird shape/base color
and approved room layout were not recovered. They remain UNKNOWN prerequisites,
not newly invented art. Child references retain the approved master/angle hashes;
per-page identity remains UNKNOWN. After genuine saved operator reviews, the
explicit opt-in helper can rebind only current reviewed pages' DRAFTs and add
continuity requirements without generating images or writing human labels.

Historical checkpoints/pixel hashes do not substitute for original live approval,
review digest or usage-ledger reconciliation. Cover provenance, independent
calibration/holdout, identity and 20/20 exhaustion remain unresolved. Existing
assets, manuscript, approvals, payments, ledger and 143 gates are preserved.
No merge, release, deployment or quota reset occurred.
