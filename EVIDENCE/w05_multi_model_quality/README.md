# W05 real-image A/B benchmark

**Experiment completed; detection-improvement acceptance NOT MET. Production
NOT_READY.** New code, three local model stages and focused regression ran.
Known errors detected remain **4/8**, unchanged from W04.

Base: `bccd842d5409ed18aab1d9bc9cb2405a6029c3b0`.
Implementation: `24f71b059655dfd0b6d51d08a5ee8b9e2a36642c`.
Branch: `codex/w05-multi-model-quality-20261205`.
This subsequent commit contains evidence only. Per-stage hashes and
[provenance](provenance.json) describe the reporting/generic-protocol refactor
after observation; the actual inference adapter is unchanged across all stages
and the final implementation commit.

| Variant | Detected / 8 known issues | Missed | UNKNOWN on known issues | Correct / 2 nonissue controls | UNKNOWN controls |
| --- | ---: | ---: | ---: | ---: | ---: |
| W04 baseline, raw observations reused | 4 | 2 | 2 | 2 | 0 |
| Crop Moondream, final conservative parser | 4 | 0 | 4 | 1 | 1 |
| Crop + Florence ensemble | 4 | 0 | 4 | 1 | 1 |

There are zero false-positive issue verdicts on the two declared controls, but
final W05 abstains on one. Six additional flags remain unscored. Page 09 has a
human UNKNOWN and is not a definite negative. Overall model UNKNOWN is 5 for
final W05: four issue checks plus one control. No independent accuracy estimate
can be made from this known-error, single-book development benchmark.

**Pages 10 and 11 remain unresolved.** Moondream says paper while simultaneously
answering YES to both feathers and folded-paper edges. The contradiction is
UNKNOWN. Florence captions the objects as doves without explicit material
evidence; that is also UNKNOWN. Neither result is credited as a detected error.
The cover control is also withheld for contradictory cues. Crop processing costs
more time and does not improve the detected-error count, so it is not enabled
in Studio or a release gate.

| New stage | Calls | Image processing | Median/image | Stage wall | Peak allocated VRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Crop Moondream2 | 326 | 150.908 s | 11.582 s | 160.179 s | 4,725,691,904 bytes |
| Florence-2-base | 73 | 38.679 s | 2.870 s | 48.174 s | 649,013,760 bytes |
| DINOv2-small | 60 | 1.436 s | 0.075 s | 7.566 s | 57,619,456 bytes |

459 new local calls; models ran sequentially in separate processes on RTX 3060
12 GB. Stage wall sum 215.919 s, image-processing sum 191.023 s. Preparation,
Python startup before timers and operator gaps are excluded. The 135 W04 calls
were reused, not repeated. No paid API, image generation or new Codespace was used.

DINO compares face, hair context, clothing and body crops with both approved
references and records approximate box proportions. Identity is **UNKNOWN**.
Seven old broad appearance statements are retained as qualitative context,
not invented region annotations. There are 52 pending human region reviews and
six pending W04 alert reviews. No identity threshold was fitted. Independent
calibration is insufficient and holdout is empty/NOT_RUN. Same-book pages cannot
be split into both calibration and independent holdout.

- [evidence.json](evidence.json): commit/tree, acceptance, preservation and artifact hashes.
- [checkpoint.json](checkpoint.json): full A/B counts, comparisons, source hashes and unresolved acceptance.
- [receipts](receipts): 45 real-image receipts and three completed stage summaries.
- [observer-jobs.json](observer-jobs.json): neutral questions/settings; expected answers were excluded from model inputs.
- [latency.json](latency.json), [environment.json](environment.json), [runtime-freeze.txt](runtime-freeze.txt): measured timing, resources and dependency versions.
- [character-comparison.json](character-comparison.json): uncalibrated similarities to master/angle; identity never PASS.
- [human-review-queue.json](human-review-queue.json): six unscored alerts awaiting human labels, without model verdicts in annotation records.
- [character-review-queue.json](character-review-queue.json): 52 region-label requests; model scores hidden in annotation records.
- [general-protocol.json](general-protocol.json): typed Scene Contract expectations and general neutral observer queries; unsupported action/state entailment remains UNKNOWN.
- [repair-drafts.json](repair-drafts.json): review-required DRAFT only, no repair or generation authorized.
- [license-review.json](license-review.json), [model-manifests](model-manifests): separately recorded code/weights/tokenizer declarations and SHA-verified file manifests.
- [unit-summary.json](unit-summary.json), [unit-results.xml](unit-results.xml), [unit-network.json](unit-network.json): **10 tests + 10 subtests passed**; synthetic software checks do not establish visual recognition.
- [history](history): initial BLOCKED orchestrator attempt and intermediate reports before conservative parser fixes; raw model outputs were not rewritten.
- [Design, limits and reproduction](../../docs/benchmarks/W05_MULTI_MODEL_QUALITY_ENGINE.md).

The general protocol accepts other validated contracts and neutral translations;
it is not a full arbitrary-language semantic interpreter. The Naran scoring
adapter is retained explicitly for comparable W04 metrics. Material uses
Moondream/Florence, tape uses crop Moondream only, and remaining features reuse
W04 observations. DINO is an embedding encoder, not a semantic classifier vote.

All previous tracked files, assets, manuscript, approvals, payments, usage ledger,
release gates and the 20/20 cap are unchanged. Raw images, archives, PDFs, model
code/weights and databases are excluded. No browser or old full-suite rerun is
claimed because this work has no UI change.
