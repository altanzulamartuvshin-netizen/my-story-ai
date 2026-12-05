# W06 Studio product-quality review

**Scoped integration acceptance PASS. Production NOT_READY.** Studio now imports
58 W05 records without loss and groups them into cover plus 12 page forms, with
approved master, angle, page and selectable region displayed together. Model
scores and predictions are withheld from the annotation API/UI until that page's
human observations are saved.

Base commit: `8337155efdd11c977464f78272a1b0dd8e550693`.
Implementation: `3379f699a17042da33154a9c39f320a657a40b17`.
Candidate: `codex/w06-product-quality-integration-20261205`.
The subsequent commit adds evidence only.

| Acceptance | Observed result |
| --- | --- |
| Lossless import | 58 unique records: 6 signals + 52 character regions |
| Page/reference/crop UI | All 13 groups rendered at 390, 768 and 1440 |
| Save/restore | Keyboard save, server persistence and reload PASS |
| Stale protection | CAS/version, changed pixels, contract/source/receipt, review digest and snapshot checks PASS |
| Privacy | Customer GET/POST/image requests denied; notes absent from customer API; logout clears private DOM |
| Focused regression | 9 tests + 8 subtests PASS; both JS syntax checks PASS |
| Pending human work | **58 PENDING; 0 real human review rows saved** |
| Repair preparation | 8 review-required DRAFT packages; generation/reservation disabled |
| New inference/cost | **0 model calls, 0 AI images, 0 paid API calls** |

The screenshots below show actual pre-existing SHA-bound AI artwork **before**
any synthetic browser-test label is submitted. No real child photos are used.
Screenshots were visually inspected; document width equals viewport width in
all three sizes. Browser/unit test labels were explicitly synthetic and discarded
with their isolated databases. They were not copied into the prepared review store.

- [390px screenshot](w06-review-390.png)
- [768px screenshot](w06-review-768.png)
- [1440px screenshot](w06-review-1440.png)
- [checkpoint.json](checkpoint.json): acceptance, commit/tree, source hashes and remaining blockers.
- [evidence.json](evidence.json): artifact hashes and source/working-byte hashes.
- [browser-results.json](browser-results.json): real Chromium 158.0.8127.108 flow assertions.
- [unit-summary.json](unit-summary.json), [unit-results.xml](unit-results.xml), [unit-network.json](unit-network.json): focused checks with external network denied.
- [pending-review-state.json](pending-review-state.json): actual prepared store state; 58 pending, comparisons withheld.
- [repair-drafts.json](repair-drafts.json): pages 05–12 proposals, including uncertain/unscored cases; not eight newly confirmed errors.
- [workspace-check.json](workspace-check.json): initial clean canonical source, existing process/cache inventory, preserved image hashes and isolated store.
- [Implementation, limitations and local startup](../../docs/benchmarks/W06_PRODUCT_QUALITY_INTEGRATION.md).

The local database `.venv/w06-review-workspace/studio.sqlite3` contains the pending
reviews and DRAFT proposals, with no engine orders or test login account. It is
not committed. The operator can initialize their own admin and start Studio using
the documented isolated directory and a free port. Existing user processes and
their data directories were left alone.

Bindings use actual page/reference SHA-256 values, experimental contract revision,
source/receipt hashes, a distinct experimental context digest and saved review
digests. W05's experimental contract is **not** a production approval or a recovered
live-order digest. Reviews/drafts do not update engine approvals, payments, usage
or release criteria. The original live order still requires explicit reconciliation
before any production use of this sidecar workspace.

Moondream-first and optional Florence/DINO region selections create cached-receipt
plans only. No new inference worker or automatic release gate is enabled. W05's
459 calls and W04 baseline were reused rather than rerun. Detection remains 4/8;
10–11 bird errors, independent calibration/holdout, cover provenance hold and
20/20 generation cap remain unresolved. UNKNOWN never becomes identity PASS.
All prior assets, manuscript, approvals, ledger, payment protections and 143 gates
are preserved. No merge or deploy.
