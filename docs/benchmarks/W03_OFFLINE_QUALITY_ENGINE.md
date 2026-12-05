# W03 offline quality engine

Parent: `691d3e57b3248dd05e04805a56135ca082912536` (W02).
Release: **NOT_READY**. Additional inference and paid API calls: **0**.

W02's schema, transactional draft storage, validation and revision checks are
reused. The existing Studio book overview now has an admin-only contract editor:
create a deterministic scaffold from structured plan fields, edit/paste JSON and
save it against the current plan digest, character revision and contract revision.
Scaffolds are **DRAFT**; they do not infer supporting cast, repair continuity or
approve a scene. The 12 manuscript sentences and cover remain unchanged. Plans
that exceed schema limits can be authored through the JSON form with explicit
server validation. Existing orders are not migrated or automatically attached.

## Windows PDF resources and licensed fonts

Every PDFium reader in the regression and HTTP harnesses now closes explicitly;
the flipbook's first page also closes on exceptions. The book deletion test keeps
its original assertions. No garbage-collection workaround, forced file unlock,
approval mutation or relaxed delete guard was introduced. The browser harness
terminates only its own Windows subprocess tree so a venv redirector cannot
leave the fixture server holding `.instance.lock` during restart/cleanup.
The read-only usage collector also explicitly closes its SQLite connections;
a SQLite transaction context alone does not close the underlying file handle.

The unmodified DejaVu Sans regular/bold 2.37 release is bundled with its complete
LICENSE and AUTHORS notices. Provenance and archive/file hashes are in
`assets/fonts/dejavu-2.37/manifest.json`. Sources:
[upstream release](https://github.com/dejavu-fonts/dejavu-fonts/releases/tag/version_2_37),
[upstream license](https://dejavu-fonts.github.io/License.html).

The default renderer uses the bundled fonts on Windows and Linux. Explicit font
overrides still require both faces. Print licensing checks verify exact source
font hashes, the accompanying license hash, and the embedded PDF font names;
renaming an unknown font to “DejaVu” or “Noto” no longer passes. This is a pinned
source/provenance check, not a general license classifier for arbitrary PDFs.
Unknown overrides fail commercial print preflight. Both font faces are checked.
Native pixel DPI, page geometry, embedding, bleed and payment gates are retained.
Previously approved PDF bytes are not rewritten; only newly requested exports
use the new fonts. A technical print preflight is not printer certification.

## Offline comparison and operator observations

`offline_visual_qa.py` reads the existing approved reference files and page image,
verifies their actual SHA-256 values, and binds each report to the full reference
approval, asset-review digest, plan digest, character revision, contract revision
and page ID. It calculates dimensions, uniform/blank pixels, exact reference
reuse, whole-image dHash distances and a blue-pixel fraction. Distances and blue
fractions are uncalibrated diagnostics: they cannot recognize faces, mothers,
tape, paper craft, live birds or wing markings.

The Studio panel displays reference images, expectations, pixel diagnostics and
the operator checklist together. **Every automatic semantic check is UNKNOWN**,
including when all technical measurements succeed. Missing assets remain UNKNOWN;
tampered bytes fail closed. Hash-verified approval establishes which reference
was approved, not whether the new image resembles that character.

An administrator may separately record MATCH / MISMATCH / UNKNOWN observations.
A MISMATCH produces `OPERATOR_OBSERVED_ISSUE`; complete matching operator answers
produce `OPERATOR_REVIEWED`, never an automatic PASS. Uncertainty stays UNKNOWN.
The character observation cannot be asserted without hash-verified references.
No observation is accepted against an old image/reference/contract binding.

Actions reuse authenticated `POST /api/orders/{id}/action`:

- `create_scene_contract`: current `revision`, `story_sha256`, `contract_revision: 0`.
- `save_scene_contract`: unchanged W02 contract/revision validation.
- `run_offline_visual_qa`: `page_id`, current `revision`, `story_sha256`,
  `review_digest`, `contract_revision`, `qa_revision` (0 for first run).
- `save_offline_visual_review`: same binding plus `binding_sha256`, exact checklist
  `checks`, and optional `note` (400 characters; required for a mismatch).

The additive `006_offline_visual_qa.sql` table lives in Studio storage and cascades
on order/contract deletion. Report edits use per-page compare-and-swap revisions.
GET responses show whether a **cached** report still matches current metadata;
an explicit run reopens and hashes pixel files again. Reports and operator notes
are admin-only. Customer order detail, list and action responses omit the entire
scene/visual QA internals. Cross-account access still fails.

The engine, providers, manuscript digests, approved assets, receipts, payments,
20/20 limit and the mandatory 143-field release gate are not changed by this
feature. QA actions neither reserve usage nor regenerate images. Reports do not
authorize release.

## Six Naran regressions

The prior checkpoint remains the source of known findings. Tests exercise the
following expectations against **synthetic images with explicitly bound operator
test observations**; they are not automated recognition of the real Naran pages.

| Page | Case | Honest outcome with supplied test observation |
| --- | --- | --- |
| 07 | Mother and tape absent | Operator-observed issue |
| 08 | Mother absent from joint repair | Operator-observed issue |
| 09 | Blue wing markings unclear | UNKNOWN; uncertainty is not promoted to a match |
| 10 | Live bird instead of handmade paper bird | Operator-observed issue |
| 11 | Live bird instead of handmade paper bird | Operator-observed issue |
| 12 | Mother absent in gratitude | Operator-observed issue |

Original Naran pixel files are not present in this checkout. Their hashes and
historical findings are checked against the preserved checkpoint, but fresh
real-image semantics remain **UNKNOWN / NOT_RUN**. The actual 20/20 hold remains.

## Verification

Use the existing project environment. Run the W02 network-denial runner with the
W03 tests or full regression directory; it permits only loopback networking.
The browser flow aborts external requests, uses isolated synthetic accounts and
spies on provider/reservation/active-repair entry points. Original engine JSON,
asset hashes and 20/20 usage rows must remain exactly unchanged.

```powershell
python tests/run_w02_offline.py OUTPUT/network.json -q tests
python tests/browser_scene_contract.py OUTPUT/studio --w03 --chrome "C:/Program Files/Google/Chrome/Application/chrome.exe"
python tests/browser_manuscript_13.py OUTPUT/manuscript --chrome "C:/Program Files/Google/Chrome/Application/chrome.exe"
node --test tests/test_customer_live_contract.mjs
```

Evidence includes actual results, screenshots at 390/768/1440, PDF render review,
font hashes and zero-inference guards. No model, network generation, production
deployment, real settlement or production approval is part of W03.
