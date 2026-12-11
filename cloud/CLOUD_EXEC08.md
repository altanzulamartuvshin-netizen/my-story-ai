# CLOUD EXEC08 — private LTX renderer integration

Base checkpoint: a57bf41d67bed9fbfdb3e1007524305b3dc75d14. Scope: add LTX to the existing private 13-scene animation queue; preserve Wan renderer, media assembler, schema and existing tests. No production merge.

## Implementation

- studio_ltx.py is a separate offline Diffusers LTXConditionPipeline adapter targeting Lightricks/LTX-Video-0.9.8-13B-distilled, revision 7c64400e1861cc0d7b98d570a1926d5408ec60cd. Candidate profile 1216x704, 24 fps, eight inference steps; not quality- or GPU-capacity-validated. Pin Diffusers 0.35.1; full transitive runtime lock remains required.
- It reuses the existing validated 13-page image/narration plan and private job state. Round native inference count up to 8n+1 (minimum 9, maximum 241), then trim exact frames for the existing assembler, without padding or repeating missing frames. Output remains release_allowed=false.
- Default PLAN_ONLY; execution requires a reviewed operator receipt and explicit free-compute confirmation. Local materialized model snapshot only; use_safetensors, local_files_only, offline library environment, BF16-capable CUDA, model CPU offload. Receipt binds model index SHA-256 and claimed reviewed revision; it does not independently verify all model weights, rights or actual billing. Enforce private server egress policy and verify every dependency and weight before use.
- cloud_animation_worker.py selects exactly one complete renderer configuration, retaining the original Wan options. LTX receipt and runtime checks run before a D1 claim. Existing process-group timeout, token isolation, fencing, reconciliation, replay and hash-bound delivery are preserved. No public demo endpoint, private-photo upload, customer checkout, or new paid call.

## Evidence (2026-12-11, local container)

RED: missing renderer_command import. GREEN: python3 -B -m unittest discover -s tests -p test_studio_ltx.py -v => 5 PASS in 5.382 s.
Regression: python3 -B -m unittest discover -s tests -p 'test_studio*.py' -v => 25 PASS (includes new 5), 0 FAIL, 28.301 s. python3 -B -m unittest discover -s tests -p test_cloud_animation_worker.py -v => 10 PASS, 0 FAIL, 27.002 s. Total unique affected-suite tests: 35 PASS. Full repository suite not run. Syntax compile PASS. Source blobs matched the locally tested files:
- studio_ltx.py a71fcdcb7f343679df7d1d10cce499380647b138
- cloud_animation_worker.py 1498ec859d22e4aaa49fb54ff035e54f9e67370a
- tests/test_studio_ltx.py 8d7e710d022ee8738a8281c32b8249275f059ccb
- studio_animation.py, studio_media.py, cloud/order_queue.sql and previous worker tests unchanged, verified by Git blob identity.

The 13-scene test runs actual SQLite and FFmpeg, with synthetic PNG frames and PCM silence instead of AI and Oyuna. Latest result: 89 output frames, 3.69525 s audio, 13.333 ms AV delta, 5217.54 ms local pipeline elapsed; MP4 SHA-256 30a2d2103bc2b741ea9bf5e748b1cdfdab7f3844fa141e711b972e1847492579. Hash verified before test temporary directory cleanup. Replay does not rerender. This is not LTX inference, private cloud latency or an accepted Naran movie.

Log SHA-256: studio-regression.log 4af7d36d8dd030bc15cb5d9e69ff674d596b715b6054c8a69ee8dc5138961e90; worker-regression.log 0e208161d404544d69dc971e90938486683076852a0d09379f1148142a25fe22.

## Blockers

- EXEC07 public LTX test returned an MP4 resource link in 6.687 s (requested two seconds); this turn direct download failed with DNS error, web opening and alternate download also failed. No verified actual MP4 bytes, duration, hash or visual quality. No repeat generation call.
- Local PyTorch 2.10.0+cpu, CUDA unavailable; Diffusers, Transformers and Accelerate absent. No model downloaded; actual 13B inference not run.
- Cloudflare connector scopes remain account/settings and Workers Scripts Read/Write only; Billing, D1, R2 not granted. Prior HTTP failures unresolved. D1/Worker/R2 not deployed. No live online E2E.
- Existing private static site is unchanged. Separate private free CPU QA Space creation (no hardware flavor) returned HTTP 402; no successful creation confirmed. No paid resource activated. Prior GPU creation HTTP 402 remains unresolved.
- Exact approved 13-scene high-quality image set and associated narration hashes are not confirmed accessible. Previously imported vector EPUB/audio preview is not a substitute.
- LTX license is conditional: verify revenue eligibility, use restrictions, AI-content disclosure, customer terms and data rights before commercial deployment. Public demo use does not authorize processing children's private images or establish a persistent commercial GPU service.

## Commands and next exact action

PLAN ONLY: python3 studio_ltx.py BOOK.epub PRIVATE_SCENE_DIR MANIFEST.json PRIVATE_JOB_DIR

After real private compute and rights verification, install a reviewed locked environment, materialize the pinned model snapshot, verify weights/config and prepare an operator-owned JSON receipt with schema=1, model_id, revision, diffusers_version, model_index_sha256, rights_reviewed=true and private_compute_confirmed=true. Do not set confirmation flags merely to bypass checks.

Existing queue CLI: python3 cloud_animation_worker.py ORDER_ID WORKER_ID BOOK.epub PRIVATE_SCENE_DIR MANIFEST.json PRIVATE_JOB_DIR --execute --ltx-snapshot MODEL_DIR --ltx-receipt RECEIPT.json --timeout 3600
Only on authorized server with STORY_ANIMATION_FREE_COMPUTE_CONFIRMED=1, STORY_D1_SANDBOX_CONFIRMED=1 and existing D1 server secrets configured. Keep original photo data out of renderer.

First unblock Cloudflare scopes and confirm authorized private GPU and exact approved inputs. Verify one actual scene (visual continuity and byte hash), then 13 scenes, narration sync, real resource/cost metrics, private delivery and online E2E. Do not call product complete until all pass.

References: https://huggingface.co/docs/diffusers/v0.35.1/en/api/pipelines/ltx_video ; https://huggingface.co/Lightricks/LTX-Video-0.9.8-13B-distilled/tree/7c64400e1861cc0d7b98d570a1926d5408ec60cd ; https://huggingface.co/Lightricks/LTX-Video/blob/main/LTX-Video-Open-Weights-License-0.X.txt .
