# W04: real-image offline semantic QA experiment

The asset blocker is resolved and the local vision model ran on all 15 original
Naran images. This experiment detects some missing supporting characters, but
misses both live-bird errors. **Production NOT_READY.** It cannot authorize a
repair, generation, character approval, payment, or release.

Canonical parent: `8dbe6ef03b14cddc6a72b6479c7686ba6930d507`, tree
`902c2afaab9542c8fa7f67c407f9cc5a4855d160`. Publication branch:
`codex/w04-real-image-quality-20261205`. See the
[measured checkpoint](../../EVIDENCE/w04_real_image_quality/checkpoint.json) and
[evidence index](../../EVIDENCE/w04_real_image_quality/evidence.json).

## Existing work and recovered inputs

W02/W03 Scene Contract, Studio, PDF/SQLite, font and public-API protections are
unchanged. The existing pixel QA remains intact. `EXEC20_VISION_CALIBRATION.py`
and the EXEC21/21B/21C scripts were inspected; they use Cloudflare vision APIs,
not local inference. Their old calibration cannot establish this model's quality.
They were not run. Existing Hugging Face caches had speech/translation models,
but no suitable local vision model. No new Codespace was created.

`Downloads/NARAN_REAL_BOOK_QA.zip` was found, size 32,189,094 bytes, SHA-256
`fcc97753cb9688c8c8cb8ad0e43efb567a509ba302282f335c821d4cacbd5389`.
It exactly matches the preserved December 4 checkpoint. Master, approved angle,
cover and all 12 pages pass the checkpoint's individual SHA-256, byte count,
PNG decoding and 1024-by-1024 dimension checks. The verified bytes were copied
only into ignored local storage and rehashed after inference.

`NARAN_AI_IMAGES_BACKUP.zip` was also inspected (5,462,592 bytes, SHA-256
`85036d8bc6dd12b3302bfdf8402e998d46f3132c20446ca3238c6ffac093bcaa`).
Its master matches, but its r1 angle is older than the approved r2 angle. It was
not substituted. The complete matching QA archive supplies all 15 inputs.
Raw pictures, archives, PDFs and model weights are not included in GitHub evidence.

The W02 sample's manuscript wording differs from the real PDF. The runner
verifies the original book PDF hash, extracts its 13 pages in memory, strips
the known header/footer, joins layout line wraps, and copies the actual words
into a new experimental reference. It retains page-text hashes in the receipt.
The W02 sample, original manuscript and PDF are unchanged. The reference is a
**DRAFT**, not an approved production contract. The original order's persisted
plan/approval digest is unavailable; no migration, live attachment or approval
is inferred from this derived reference. Semantic IDs and two action rules are
explicit protocol data, not model-generated IDs or manuscript interpretation.

## Model and license selection

Code and weights were checked separately, including the tokenizer dependency.

| Candidate | Code / weights | Decision and resource evidence |
| --- | --- | --- |
| Moondream2, April 14 2025 | Apache-2.0 upstream code / Apache-2.0 model card; January tokenizer separately pinned | Selected: direct visual questions and person boxes; actual RAM/VRAM/time below |
| Moondream2, June 21 2025 | Apache-2.0 model card; constructor requests a separate tokenizer with undeclared license metadata | Rejected for this run; no June weights downloaded or executed |
| Florence-2-base | MIT model card and license file | Alternative; not downloaded or benchmarked; no invented RAM or speed comparison |
| DINOv2 | Apache-2.0 code/license | Embeddings alone do not supply these object/action decisions; would require additional heads/calibration; not downloaded or benchmarked |

Primary references: [Moondream code license](https://github.com/m87-labs/moondream/blob/main/LICENSE),
[pinned April model card](https://huggingface.co/vikhyatk/moondream2/blob/797e1e4728e49ce676920e72e42cd0cb3948f504/README.md),
[January tokenizer revision](https://huggingface.co/vikhyatk/moondream2/tree/adcbcd1a6d27fc19974b18dc128eb51ef6837879),
[Florence-2 license](https://huggingface.co/microsoft/Florence-2-base/blob/main/LICENSE),
[DINOv2 license](https://github.com/facebookresearch/dinov2/blob/main/LICENSE).
These are permissive commercial-use license declarations; no third-party model
or weights are redistributed here.

Selected revision: `797e1e4728e49ce676920e72e42cd0cb3948f504`.
Safetensors: 3,854,538,376 bytes, SHA-256
`96dce588e4a319fde7af3c70fbf27e726f4850e22522d0fdc4b165d5e6003ad5`.
All 28 source/config/tokenizer files and the weights are verified before loading.
The upstream code-license Git blob is recorded independently from the model card.
The bundled tokenizer exactly matches Git blob
`c1148447551675ea739c440ee3e247df9f354d8f` at the model-specified January revision.
Its constructor's network tokenizer fetch is replaced temporarily in memory with
that verified local file. Source and weights are unmodified. Safetensors is
required; no pickle fallback or runtime remote code download is used.

Hardware: Windows, Python 3.11.15, 34,189,160,448 bytes system RAM, RTX 3060
12,288 MiB. Initial disk headroom was 18,858,381,312 bytes. Preparation needed
the 3.85 GB model plus an isolated CUDA environment/cache; this is not a claim
that the whole environment fits in 3.85 GB. CUDA 12.6 PyTorch 2.7.1 and the exact
dependency freeze are recorded. No CPU fallback or other GPU has been measured.

## Observation and comparison

`run_real_image_qa.py` is a separate local CLI, with no Studio, generation-provider,
order, payment, approval or usage-ledger write path. `real_image_inputs.py` reuses
the existing bounded image validator and safe reads. It rejects wrong hashes,
missing images, duplicate aliases, ZIP traversal/symlinks and differing existing
destination files. Missing inputs or an unavailable model produce **BLOCKED**.

The model sees only an RGB image and the same eight fixed questions for every
image, plus a fixed person detector request. It does not see filenames, page
numbers, contracts, manuscript, expected answers or historical findings. Image
writing is treated as data. Raw answers and boxes are saved before historical
human labels are read. Output parsing is bounded and strict; non-enum,
explanatory, truncated or uncertain answers remain UNKNOWN. Count requires VQA
and box-count agreement; both come from the same model, not independent evidence.

Comparison checks expected cast count, an adult-woman appearance proxy, tape,
torn paper, blue wings, paper versus live bird, joint repair and adult/child
interaction. It never proves kinship, gratitude as an internal state or exact
identity. In particular, face similarity is not used as character identity proof.
Master and angle are processed as reference controls, but cross-view character
identity remains **UNKNOWN**. This version does not implement general identity
or arbitrary Scene Contract language understanding.

A model contradiction (joint adult action YES with adult absent or fewer than
two people) becomes UNKNOWN, not an extra detected error. Raw and conservative
metrics are both retained. Model/protocol questions and weights were not tuned
after viewing the test results. The contradiction gate was added after the first
measured run; final raw answers were unchanged on the rerun. This is a development
experiment on one known book, not a held-out calibration or unbiased benchmark.

The local loader uses offline library flags, explicit local files and a Python
socket audit deny hook. There were zero socket attempts during final inference.
The hook is not an operating-system firewall. Public package/model downloads
were preparation transfers; there were no paid inference API calls.

## Measured quality and speed

Historical findings were decomposed into eight definite issue checks, two
nonissue controls and one ambiguous check. Joint repair/gratitude negatives
derive from the prior operator's missing-mother finding; they are not separate
human action annotations. Page 09's unclear blue wings are a human UNKNOWN,
not a definite negative. Human source text and hashes are bound to the preserved
checkpoint. There was no new human relabeling of the images.

| Page | Expected problem | Final local result against prior human finding |
| --- | --- | --- |
| 07 | Mother and tape absent | Missing adult detected; tape UNKNOWN |
| 08 | Mother absent from joint repair | Missing adult detected; raw joint-action YES contradicted adult absence, so action UNKNOWN |
| 09 | Blue wings unclear | Model UNKNOWN; human UNKNOWN; excluded from correctness counts |
| 10 | Live bird instead of paper craft | Model PAPER_CRAFT: missed issue |
| 11 | Live bird instead of paper craft | Model PAPER_CRAFT: missed issue |
| 12 | Mother absent from gratitude | Missing adult and absent adult/child interaction detected; exact gratitude/identity unproven |

Final conservative counts: **4 true-positive issue checks, 0 false-positive
issue checks, 2 missed issue checks, 2 correct nonissues, 2 model UNKNOWN and
1 human UNKNOWN**. Of eight definite issues, four remain unresolved (two misses
plus two UNKNOWN). Raw model counts before the contradiction gate: 4 true
positives, 0 false positives, 3 misses, 2 correct nonissues, 1 model UNKNOWN,
1 human UNKNOWN. The gate does not improve the true-positive count.

Zero false positives applies only to **two** declared controls (cover paper craft
and page 04 torn paper). Six additional contract issue flags are unscored against
human labels, including torn-paper alerts on pages 05 and 06. They could include
false alarms; they are not credited as true positives. The five automatic repair
drafts (05, 06, 07, 08, 12) all require operator review. No broad false-positive
rate or character-identity accuracy can be inferred from this sample.

Final run: 135 local calls on 15 images; processing total **21.468 s**, median
**1.327 s/image**. Model load 2.194 s; bundle hash verification 2.818 s; full
runner wall time 32.278 s. GPU peak allocated 4,434,208,768 bytes, reserved
4,722,786,304 bytes; process peak RSS 4,511,842,304 bytes. These are measured
on this already-prepared machine and exclude download/install time.

Attempt history is preserved: 001 BLOCKED on the Transformers local copier's
missing nested module; 002 completed with the template-wording reference;
003 completed with pinned PDF words and the conservative contradiction gate.
002 and 003 use identical model/questions and produced identical raw answers.
No synthetic parser fixture is counted as real visual recognition.

## Reproduction and focused tests

Keep the existing application/test environments intact. In a separate Python
3.11 environment, install the official CUDA wheels first, then the optional
requirements. Public downloads are not inference API calls.

```powershell
uv venv --python 3.11 .venv/w04-semantic
uv pip install --python .venv/w04-semantic/Scripts/python.exe torch==2.7.1+cu126 torchvision==0.22.1+cu126 --index-url https://download.pytorch.org/whl/cu126
uv pip install --python .venv/w04-semantic/Scripts/python.exe -r requirements-w04-local.txt
```

Download only the exact files in `samples/w04_moondream2_lock.json` plus
`model.safetensors`, from that lock's full Hugging Face revision into a dedicated
model directory. For example, use `huggingface_hub.snapshot_download` with
`revision=lock['revision']`, `allow_patterns=list(lock['source_files']) +
['model.safetensors']`, `local_dir=...`, `token=False`; disable implicit tokens
and put `HF_HOME` in ignored local storage before importing the library. The
runner rechecks every hash and rejects unexpected executable `.py` files.
Preparation may use the network; inference must use the separate CLI below.

```powershell
.venv/w04-semantic/Scripts/python.exe run_real_image_qa.py --archive C:/path/NARAN_REAL_BOOK_QA.zip --images .venv/w04-real-assets --model .venv/w04-model/797e1e4728e49ce676920e72e42cd0cb3948f504 --cache .venv/w04-hf --output .venv/w04-new-run
.venv/test-env/Scripts/python.exe tests/run_w02_offline.py .venv/w04-unit-network.json -q tests/test_w04_semantics.py
```

Use a new output directory each time. A failure receipt is retained as BLOCKED;
never replace missing real inputs with synthetic images. Unit result:
**13 tests and 14 subtests passed**, including intake preservation, parser
uncertainty, contradictions, metrics, separate license/hash gates, loopback
network denial and missing-real-input BLOCKED behavior. Synthetic fixtures test
software contracts only. Old 212 Python/82 subchecks/18 JS results remain prior
evidence; they were not rerun or claimed as W04 checks. There are no UI changes,
so no new browser run is claimed.

The 20/20 image cap, previous approvals and all 143 release criteria remain
unchanged. The existing cover-reference metadata hold also remains. Drafts
carry input/protocol/plan hashes, UNKNOWN operator observation and
`generation_authorized=false`; they are never persisted into a live order.
