# W04 measured offline semantic QA

**COMPLETE_EXPERIMENT — Production NOT_READY.** All 15 original AI images were
SHA-256 verified and processed by pinned Moondream2 on the local RTX 3060.
No real child photos, new images, paid inference APIs, or new Codespaces were used.

Tested implementation: `965e43aeeb87a6071385cf08765053ed4f15ad18`.
Parent: `8dbe6ef03b14cddc6a72b6479c7686ba6930d507`.
This evidence commit adds receipts only. Existing tracked assets, manuscript,
Studio, approvals, payments, usage ledger, 20/20 cap and 143 release criteria
are unchanged. The cover-reference metadata hold remains.

| Prior finding | Final model result |
| --- | --- |
| 07: mother and tape absent | Adult absent detected; tape UNKNOWN |
| 08: mother absent from joint repair | Adult absent detected; contradictory action response becomes UNKNOWN |
| 09: blue wings unclear | Human UNKNOWN and model UNKNOWN |
| 10: live bird rather than paper craft | Missed: model says PAPER_CRAFT |
| 11: live bird rather than paper craft | Missed: model says PAPER_CRAFT |
| 12: mother absent from gratitude scene | Adult absent and no adult/child interaction detected; exact gratitude unproven |

Eight definite issue checks: **4 detected, 2 missed, 2 UNKNOWN**. Two nonissue
controls were correct, giving **0 false positives on those two controls only**.
One human-UNKNOWN check is excluded from correctness counts. Six additional
contract alerts have no corresponding human labels and are unscored, including
pages 05–06. No general false-positive rate or identity accuracy is established.
Character identity is UNKNOWN throughout. Five repair suggestions are DRAFT
only and require operator review; none authorize generation or change an order.

Final run: **135 local calls**, **21.468 seconds** image processing total,
**1.327 seconds/image** median; 32.278 seconds full runner time. GPU peak
allocated 4,434,208,768 bytes. Inference attempted no Python socket operations.
Independent calibration has not been performed. The model needs improvement
before it can act as a release gate.

Focused regression: **13 tests + 14 subtests passed** with external networking
denied. Synthetic tests verify software contracts, never actual recognition.
Prior W02/W03 suites were preserved and were not rerun. No W04 browser run is
claimed because this change has no UI integration.

- [evidence.json](evidence.json): commit/tree, acceptance, preservation and artifact hashes.
- [checkpoint.json](checkpoint.json): final comparisons, raw and conservative metrics, timing and source hashes.
- [verified-inputs.json](verified-inputs.json), [asset-discovery.json](asset-discovery.json): 15 image hashes and archive lineage; legacy backup angle not substituted.
- [observations](observations): 15 raw blind model receipts, including person boxes and timings.
- [blind-protocol.json](blind-protocol.json): fixed questions, count detector and settings; historical labels were read after observation.
- [repair-drafts.json](repair-drafts.json), [unscored-alerts.json](unscored-alerts.json): operator-review-only drafts and unscored flags.
- [license-review.json](license-review.json), [model-source-manifest.json](model-source-manifest.json): separate code/weights/tokenizer declarations and exact source hashes; no model files redistributed.
- [environment.json](environment.json), [runtime-freeze.txt](runtime-freeze.txt): hardware, memory and isolated dependencies.
- [unit-summary.json](unit-summary.json), [unit-results.xml](unit-results.xml), [unit-network.json](unit-network.json): focused test evidence.
- [history](history): first loader failure retained as BLOCKED; first successful raw run retained. Final run corrects manuscript binding and applies conservative contradiction handling without changing the model/questions; raw answers agree across both completed runs.
- [Implementation and reproduction notes](../../docs/benchmarks/W04_REAL_IMAGE_QUALITY_ENGINE.md).

The source contract is an unapproved experimental reference with words copied
from the hash-pinned original PDF. Original persisted production plan and
approval digests were not recovered or migrated. Raw images, PDFs, archives,
credentials and model weights are excluded from this evidence folder.
