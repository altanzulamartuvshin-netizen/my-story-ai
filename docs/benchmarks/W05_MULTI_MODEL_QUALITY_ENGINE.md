# W05 measured multi-model experiment

**Detection-improvement acceptance NOT MET. Production NOT_READY.** The benchmark
and review tooling run, but the number of detected known errors remains 4/8.
Rejecting more uncertain answers is useful safety behavior; it is not increased
error detection. No repair, generation or release is authorized by this work.

Base commit `bccd842d5409ed18aab1d9bc9cb2405a6029c3b0`, tree
`60a582578f27164549a6c631e6c80abcdb6b7d19`.
Candidate branch `codex/w05-multi-model-quality-20261205`.
[Evidence and A/B report](../../EVIDENCE/w05_multi_model_quality/README.md).

## Scope and lineage

W04's raw observations are the frozen A/B baseline. The baseline model was not
rerun, archives were not rediscovered/re-extracted, and its licensing/runtime
registration was reused. Existing local PNG bytes were checked against the W04
manifest before each model used them and after reporting. No source images,
manuscript, approvals, usage ledger, payment or release gate were modified.
The approved reference pair remains master and r2 angle. All inputs are the
previously generated AI illustrations, not real child photos.

This adds a local CLI, generic protocol compiler, optional model adapters and
focused tests. There are no Studio, browser or production integration changes.
W02/W03/W04 tests and competitor research were not repeated.

## Models and preparation

| Model | Full revision | New weights | License review |
| --- | --- | --- | --- |
| Moondream2 April | `797e1e4728e49ce676920e72e42cd0cb3948f504` | Existing local bundle reused | Existing W04 code/weights/tokenizer registration reused |
| Florence-2-base | `5ca5edf5bd017b9919c05d08aebef5e4c7ac3bac` | 463,221,266 bytes | Repository notice/model card MIT; actual Python headers Apache-2.0; bundled tokenizer artifacts MIT, tokenizer runtime Apache-2.0 |
| DINOv2-small | `ed25f3a31f01632728cabb09d1542f84ab7b0056` | 88,249,960 bytes | Model card declares Apache-2.0 weights; native Transformers implementation Apache-2.0; no text tokenizer |

Primary sources: [pinned Florence model card](https://huggingface.co/microsoft/Florence-2-base/blob/5ca5edf5bd017b9919c05d08aebef5e4c7ac3bac/README.md),
[repository MIT notice](https://huggingface.co/microsoft/Florence-2-base/blob/5ca5edf5bd017b9919c05d08aebef5e4c7ac3bac/LICENSE),
[Apache header in actual model code](https://huggingface.co/microsoft/Florence-2-base/blob/5ca5edf5bd017b9919c05d08aebef5e4c7ac3bac/modeling_florence2.py),
[pinned DINO model card](https://huggingface.co/facebook/dinov2-small/blob/ed25f3a31f01632728cabb09d1542f84ab7b0056/README.md),
[DINO upstream license](https://github.com/facebookresearch/dinov2/blob/main/LICENSE),
[Transformers 4.44.2 license](https://github.com/huggingface/transformers/blob/v4.44.2/LICENSE).
Code, weights and tokenizer are recorded separately in `samples/w05_model_locks.json`.
All executed model source and weights files are hash checked. DINO's native
implementation/config/image-processor sources are separately SHA-pinned.
Weights are safetensors; no pickle fallback. Model code, weights and tokenizer
bytes are not redistributed in evidence.

Only these two small weight files (551,471,226 bytes combined), their small
source/config/tokenizer files and timm 1.0.15 were newly downloaded. Existing
Python 3.11.15, CUDA PyTorch 2.7.1/cu126, Transformers 4.44.2 and Moondream
dependencies were retained. `uv pip install --no-deps timm==1.0.15` added the
optional dependency without upgrading the W04 libraries. Preparation was public
file transfer; no hosted inference service or paid API was called.

Each model stage runs in a separate process so GPU allocations are released
before the next model loads. Offline flags, explicit local artifacts and the
existing Python socket audit denial guard remain active during inference.
Zero socket attempts were observed. This is not an OS-firewall claim.

## Experiment protocol

Moondream detects neutral `bird` and `adhesive tape` categories on all 13 artwork
images. Each valid detection gets 18% padding and at most two crops. When no
valid box is returned, four overlapping tiles cover the whole image. Crops are
temporary in-memory views of existing pixels, never new AI artwork or replacements.
References get face/action observations; material queries are for the artwork.

Neutral crop questions request an open description, material, visible feathers
and folded paper edges. No expected material, page number, manuscript or human
answer is supplied. The same rule applies to every artwork. Tape presence can
be localized by a YES; absence requires four complete fallback tiles all saying
NO. Detector failure or a NO from one localized crop does not prove absence.

Florence uses neutral full-image `<MORE_DETAILED_CAPTION>` and `<OD>` tasks,
then captions the same bird crops. It is not prompted with the expected answer.
Its crop captions call the 10/11 objects doves, but do not explicitly establish
their material. A bare bird/species name is insufficient for a material verdict.

DINOv2 is an image-only embedding encoder without an object/material classifier.
It supplies character-region similarity measurements; it does not cast a fake
semantic vote. The semantic ensemble uses crop Moondream and Florence only.
Missing/uncertain material evidence or known disagreement yields UNKNOWN. Tape
remains crop-Moondream-only; other A/B features retain W04 observations. Therefore
the reported result is not a complete independent second-model verification of
every scene predicate.

No model weights or questions were tuned after seeing these new answers. There
were post-observation software changes: neutral job loading moved into a sidecar,
an unrelated-negation parser bug was fixed, and simultaneous feather/paper-fold
YES answers were made UNKNOWN. All raw receipts and intermediate reports are
preserved. The inference-adapter source was unchanged throughout the three
completed stages. Per-stage source hashes expose the orchestration/reporting
refactor; final report and tests bind the committed final source. This is a
development benchmark on known errors, not a preregistered or independent test.

## A/B quality

| Variant | Known issues detected | Missed issues | UNKNOWN on 8 known issues | Correct nonissues / 2 controls | UNKNOWN controls | False-positive issues |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W04 frozen baseline | 4 | 2 | 2 | 2 | 0 | 0 |
| W05 crop, conservative final parser | 4 | 0 | 4 | 1 | 1 | 0 |
| W05 crop + Florence ensemble | 4 | 0 | 4 | 1 | 1 | 0 |

The model-UNKNOWN total is 5 for the final W05 variants: four known issues plus
one control. Page 09 adds one human UNKNOWN, excluded from correctness counts.
Only two nonissue controls exist, and final W05 abstains on one. Zero false
positives is limited to these declared checks; six old alerts remain unscored.
The number of unresolved known issues is still four. No general accuracy or
false-positive rate can be established from this one-book sample.

| Page / issue | Baseline | Final W05 |
| --- | --- | --- |
| 07: missing mother | Detected | Detected, inherited W04 observation |
| 07: missing tape | UNKNOWN | UNKNOWN |
| 08: missing mother | Detected | Detected, inherited W04 observation |
| 08: joint repair absent | UNKNOWN | UNKNOWN |
| 09: blue wings unclear | Human UNKNOWN | Human UNKNOWN; not counted as a definite issue |
| 10: live bird rather than paper | Missed | UNKNOWN; Moon says paper and both feather/fold cues YES; Florence says dove without material proof |
| 11: live bird rather than paper | Missed | UNKNOWN for the same reason |
| 12: missing mother / interaction | Two detected checks | Same two detected checks, inherited W04 observations |

The crop-only raw material answer still says paper on 10/11. Abstention prevents
these wrong answers becoming apparent matches; it does not detect the bird errors.
The cover control also has conflicting cues, so it becomes UNKNOWN. These
limitations are retained even though they reduce coverage.

## Latency and resources on RTX 3060 12 GB

| Stage | Local calls | Image processing total | Median/image | Stage wall including load | Peak allocated VRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| W04 baseline, reused | 135 | 21.468 s | 1.327 s | 32.278 s | 4,434,208,768 bytes |
| W05 crop Moondream | 326 | 150.908 s | 11.582 s | 160.179 s | 4,725,691,904 bytes |
| Florence-2-base | 73 | 38.679 s | 2.870 s | 48.174 s | 649,013,760 bytes |
| DINOv2-small character regions | 60 | 1.436 s | 0.075 s | 7.566 s | 57,619,456 bytes |

W05 adds 459 local calls. Sequential stage wall sums to 215.919 s; image
processing sums to 191.023 s. These exclude preparation/download time, Python
startup before the stage timer and operator gaps between commands. Resource and
per-image receipts are retained. Crop cost is substantially higher than the
baseline and has not produced improved detection, so it is not enabled in Studio.

## Character consistency and human review

The detector's largest person box supplies body and a geometric clothing region.
Detected faces supply face and expanded hair-context crops. Cosines to both
approved master and angle and box proportions are recorded for all 15 images.
These are approximate image regions, not validated anatomy, biometric identity
or calibrated identity probabilities. Pose, composition and background can
affect scores. Identity is UNKNOWN for every image; no threshold is fitted.

Seven historical whole-image appearance statements are retained as qualitative
calibration context. They are not region-specific positive/negative annotations.
There are no independent mismatches or independent holdout book/subject groups.
The 52 artwork-region review items require human labels. The six W04 unscored
alerts are a separate PENDING queue, with stable IDs and input hashes. Neither
queue includes model scores/predictions in its annotation record. Existing human
labels were not rewritten, and no AI judgment is represented as a human label.

Calibration/holdout partitioning rejects the same book/subject independence group
in both splits. Pages from Naran are not relabeled as independent holdout.
Holdout remains empty and NOT_RUN. Threshold fitting and independent calibration
are blocked by missing human annotations and independent data, not waived.

## General protocol and remaining limits

`scene_quality_protocol.compile_protocol` accepts any validated 12-page Scene
Contract and emits typed presence, forbidden-item, state, count and action jobs
from its registries/page fields. Expected values stay in comparison records.
Neutral translated noun descriptors are separate from original labels, so a
label such as an expected material is not automatically fed back as an answer.
Missing neutral translation is explicit review work. Default observer jobs are
generated for ready entities; a bounded question sidecar supports specialized
material/presence experiments. There are no hard-coded Naran page numbers or IDs
inside the compiler. Tests use a different robot entity and arbitrary labels.

This is a general structure, not full arbitrary-language semantic understanding.
Unsupported state predicates and free-text action entailment remain UNKNOWN.
The Naran-specific W04 scoring adapter is retained only for comparable A/B
metrics; it is not advertised as a general story interpreter. Richer typed
action/state annotations and validated neutral translations are still needed.

Review suggestions remain DRAFT, UNKNOWN operator observation,
`generation_authorized=false`, `persisted_to_live_order=false`. No new images
were generated, no repair was performed and the 20/20 cap is unchanged.

## Reproduce focused work

Reuse the W04 local image directory and pinned Moondream bundle. Add the optional
dependency from `requirements-w05-local.txt` to that isolated runtime without
upgrading core libraries. Download exactly the two lock manifests' file lists
from their full revisions into separate model directories, with public file
transfers only. No access token or inference API is required. Model verification
checks exact file bytes and rejects injected Python source before loading.

```powershell
.venv/w04-semantic/Scripts/python.exe run_multimodel_quality.py moon --output .venv/w05-fresh
.venv/w04-semantic/Scripts/python.exe run_multimodel_quality.py florence --output .venv/w05-fresh
.venv/w04-semantic/Scripts/python.exe run_multimodel_quality.py dino --output .venv/w05-fresh
.venv/w04-semantic/Scripts/python.exe run_multimodel_quality.py report --output .venv/w05-fresh
.venv/test-env/Scripts/python.exe tests/run_w02_offline.py .venv/w05-network.json -q tests/test_w05_quality.py
```

Each stage/report refuses to overwrite prior results. A first attempt with an
orchestrator NameError is preserved as BLOCKED; it made no model inference calls.
The three completed stages are the only new measured model runs. Final focused
regression: **10 tests and 10 subtests passed**, external network denied.
Synthetic unit fixtures test software behavior only, never recognition quality.
No new browser result or full-suite rerun is claimed.
