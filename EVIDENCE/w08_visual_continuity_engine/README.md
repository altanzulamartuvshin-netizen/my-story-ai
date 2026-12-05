# W08 visual continuity engine

**Offline implementation PASS. Production NOT_READY.**

Candidate: `codex/w08-visual-continuity-engine-20261205`.
Tested code commit: `228dfb98e20574f29e4923881b355be745a17f58`.
Code tree: `caeab938b6ca3404eac967741371daccd15af556`.
Base W07: `296940bea64687dabe979189ab6d6d8173fccb54`.

Running review-only Studio: http://127.0.0.1:8776/studio#quality-page12
Reload the existing tab and expand the W08 lock panel below the review forms.
No previous operator input is automatically submitted or replaced.

- Four separately approved declaration locks: character, object, environment and story continuity.
- Stable object IDs, material/shape/color, explicit state graphs and allowed placement moves.
- Offline input for every page, exact reference SHA/order, previous event and current action.
- Forbidden states/traits excluded from positive prompts; `object_live_bird: alive` never leaks into generation instructions.
- New non-fixture Studio orders require W08 locks before scene generation; existing orders/approvals are preserved.
- Localized, review-required repair DRAFT preserves the primary child, other pages and outside-region pixels. Execution is blocked because the adapter has no mask path.
- References and unknown features stay PENDING/UNKNOWN. Local provider capability and identity remain UNKNOWN.

**78 tests + 60 subtests PASS.** Real Chromium checks at **390/768/1440 PASS**.
An isolated browser fixture saves/reloads a draft and rejects stale CAS/customer
access. On the actual Studio the browser only reads/navigates/captures screenshots.
All **4 character review rows (16 saved values)**, **3 story reviews**, other
protected tables and original artwork hashes match the pre-change snapshot.
The live database has **0 new continuity rows/approvals** from implementation.

Fifteen original image SHA values were rechecked against the existing verified
manifest. Thirteen offline inputs are exported; **0 are generation-ready** because
reference, feature, provider-description and story approvals are pending.
The six requested real pages are hash-bound regression cases. Four mismatches
are deterministic comparisons of previous **AI_ADVISORY_ONLY** observations;
two remain UNKNOWN. **This is not new pixel recognition, measured W05 detection
improvement or independent model accuracy.** Page10/11 model disagreement stays
UNKNOWN. A different clockwork-fox/copper-lantern story exercises the general code.

New AI images, model calls, paid API calls, downloads and reservations: **0**.
Historical ledger **20/20 unchanged**. No merge/deploy or automatic release gate.
Cover provenance, original live-order/ledger reconciliation, independent
calibration and final acceptance remain unresolved.

- [checkpoint.json](checkpoint.json): code/tree, scope, acceptance and unresolved work.
- [evidence.json](evidence.json): hashes for 21 source files and all measured artifacts.
- [offline-inputs.json](offline-inputs.json), [registry draft](continuity-registry-draft.json).
- [provider reference receipt](provider-reference-receipt.json), [existing model receipt binding](upstream-receipt-binding.json).
- [real-page regression report](naran-regression-report.json), [audit summary](audit-summary.json).
- [preserved data](preservation.json), [unchanged safety sources](source-protection.json).
- [unit summary](unit-summary.json), [JUnit](unit-results.xml), [network denial receipt](unit-network.json).
- [browser results](browser-results.json), [390px](w08-continuity-390.png), [768px](w08-continuity-768.png), [1440px](w08-continuity-1440.png).
- [runtime receipt](runtime.json), [implementation and runtime instructions](../../docs/benchmarks/W08_VISUAL_CONTINUITY_ENGINE.md).

Private database backups, raw operator rows/notes, credentials, source archives
and model weights are excluded. This evidence-only commit follows the tested code.
