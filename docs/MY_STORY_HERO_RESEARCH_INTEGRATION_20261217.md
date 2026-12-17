# MY STORY HERO — research integration candidate (2026-12-17)

Base: `candidate/online-operator-ui-20261216` at `581fe8e5216126a4e08e6451b283ed23d36358da`. This is a private-preview candidate, not production approval. No paid inference, new subscription, or deployed configuration change.

## Implemented decisions

- Retain the existing Python Studio, SQLite, Cloudflare Worker/D1/R2, EPUB reader, and preconfigured local ComfyUI/Ollama path. Do not replace the working stack with Next.js/FastAPI/Pydantic or introduce an extra database just because the research recommends them.
- Restore the previous proposed MY STORY HERO catalog (9,900 / 19,900 / 39,900 MNT). New quote version is `2026-12-17-hero-preview-v1`, checkout stays false. Existing `2026-12-10-v1` orders retain their exact stored amounts and idempotency. Unknown or mismatched snapshots cannot be claimed by the Python delivery worker. Store version and price in new delivery receipts; retain hash-bound legacy receipts. New pricing is provisional, not proof of margins or commerce authorization.
- Portal and offline landing use the new brand and catalog. Preserve previously issued 13-page fixture EPUB bytes and auth realm, so the previous ledger remains valid. The verified old/new local EPUB SHA-256 is `1fffc74e9458ede75a889666e9f130dba3d51ac1de79ff03b9616bff7f906261`.
- Deterministic privacy tripwires on generated story text, title, summary, illustration prompts and scene metadata check likely contact details, Mongolian registration-number shape and invisible controls. Holds expose only issue codes. This does not establish PII-free output or classify names/addresses; human editorial approval remains required. Existing fictional-only input boundaries and safety gates remain in place.
- Reuse the existing localhost Ollama JSON-schema transport; bound output tokens, discourage repetition, reject tool calls, non-assistant output, truncation and wrong model, and compare installed model digest before and after generation. Preserve the existing production-disabled model default (Qwen3:4b), existing quota reservation and no fallback.
- New `puzzle_library.benchmark_story_text` is a synthetic-only offline comparison harness with predefined existing topics/interests, validated three-idea/12-page output, per-case digests and elapsed time. The model tag and approved installed digest must be supplied explicitly. No model pulls or external AI service calls. A clean result is not a fluency, cultural-fit, continuity, safety or production approval.

## Research admission decisions

| Candidate | Source | Decision |
|---|---|---|
| Ollama JSON schema | https://docs.ollama.com/api/chat ; https://docs.ollama.com/capabilities/structured-outputs | Reuse existing local adapter, no new runtime install in repo. |
| Kakugo 3B Mongolian | https://huggingface.co/ptrdvn/kakugo-3B-mon | Model card declares Apache-2.0; benchmark only after exact weight revision, base model provenance, compatibility and local digest verified; no assumed GGUF or Ollama conversion. |
| Qwen3:4b | https://huggingface.co/Qwen/Qwen3-4B | Existing local candidate retained, compare on identical inputs; no Mongolian proficiency assertion. |
| Whisper | https://github.com/openai/whisper/blob/main/LICENSE | Optional future local STT; not a TTS or a core-book dependency. No download. |
| FLUX.1-schnell | https://huggingface.co/black-forest-labs/FLUX.1-schnell | Secondary candidate; current FLUX.2-Klein reference adapter is more directly relevant. No weight import or GPU capacity claim. |
| MMS-TTS-mon | https://huggingface.co/facebook/mms-tts-mon | CC-BY-NC-4.0; do not include in commercial delivery. |
| Piper/eSpeak/SDXL | User-supplied research | Do not replace existing narration/image pipeline without model- and distribution-specific license admission and Mongolian tests. |
| Ink/inkjs, Presidio, NeMo | User-supplied research | Branching is not the existing linear 13-page deliverable; defer heavy dependencies. Small original privacy checks implemented instead. |

No third-party code copied or model weights distributed in this patch. Existing dependency pins/third-party notices remain unchanged. License and actual provider terms are still separate admission gates for commercial release.

## Operator commands (from repo root)

```sh
python -m venv .venv
# Activate this environment using the OS-specific command, then:
python -m pip install -r requirements.lock pytest
python -m pytest -q tests test_*.py
python -m pytest -q puzzle_library
node --test cloud/test_*.mjs tests/test_customer_live_contract.mjs
python cloud/build_preview.py /new/empty/build-dir --order-sandbox
python tests/browser_manuscript_13.py /new/empty/browser-qa-dir
```

Two separate pytest calls avoid the existing duplicate `test_pipeline.py` module basename during collection. Run only with synthetic test accounts, not real customers. Install the browser locally if absent. To benchmark a reviewed local model, first ensure Ollama is running in offline local-only mode, and record the digest of the preinstalled model. Use the identical `--cases` for both candidates:

```sh
python -m puzzle_library.benchmark_story_text --model qwen3:4b --approved-digest <verified-64-hex-digest> --cases 1 --output /new/private/benchmark.json --confirm-local-only
```

Repeat with the exact approved local model tag and digest only after Kakugo compatibility and license review. Start with one case; the full case grid exercises every existing preschool topic across the five predefined interests. Use the optional `--review-output /new/private/review.jsonl` to save validated fictional drafts for human scoring. Keep it private; a structural pass does not establish anonymization, linguistic accuracy, or quality. No model installed on this execution host was verified; actual inference is blocked.

## Remaining production gates

- Existing Cloudflare V9 import bridge is still active as confirmed read-only on 2026-12-17. Do not change deployment yet. Owner must complete the previously authorized two-file checksum-bound import in the existing authenticated page; verify target object hashes and receipt, preserve originals, verify quota and remove temporary bridge before enabling private audio flags. V8 rollback remains available.
- Actual model generation requires the owner's existing private GPU/service and license review. No real personal data or paid model requests. Run human Mongolian and illustration review on the fictional 13-page case.
- Real narrated/animated production, 60-second cartoon motion, verified payment settlement and private entitlement, data deletion/consent, cost/rights and release approval remain separately gated. No checkout, public indexing, or real child-photo generation activation in this candidate.
- Rollback source with the parent commit; keep the existing Cloudflare V9 and D1/R2 state untouched. Never run a price migration on prior orders.
