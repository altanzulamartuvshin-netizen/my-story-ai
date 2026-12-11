# CLOUD EXEC04 — private AI animation candidate

Base checkpoint: b1424638ce09fe45c7499d40f78337ec37830f56.
CLOSED: EXEC03 existing synthetic book and private media integration. This increment does not replace those files.

## Implemented
- studio_animation.py validates all 13 ordered PNG references and mono 24 kHz PCM WAV segments against a hash-bound private manifest before generating any scene. It checks the EPUB spine, calculates a cumulative 24 fps schedule, rounds each requested Wan frame count to 4n+1, bounds each scene to 241 generated frames and supplies a reference continuity prompt.
- Trusted Linux GPU operator entry, PLAN_ONLY by default. Explicit --execute, OPERATOR_PREVIEW_ONLY, STORY_ANIMATION_FREE_COMPUTE_CONFIRMED=1, clean pinned Wan git revision, Python/weights paths and operator-reviewed weights receipt are mandatory. These are operator gates, not automatic billing, model-weight verification, licensing, or production authorization. No provider endpoint or GPU resource is provisioned. The script uses official Wan2.2-TI2V-5B command flags and the existing studio_media.assemble() implementation. A process is started per scene (model reload overhead remains unmeasured).
- Private operator-owned job directory, exclusive file lock, immutable input checks, persisted RUNNING before invocation, hash-checked DONE scenes, blocked unknown outcomes, reuse of completed delivery, no release authorization. Current code is single-host private GPU batch, not a cloud HTTP API, remote queue, or customer checkout. Output state requires human character continuity/visual quality review. Prompt constraints cannot prove visual likeness.

## Evidence
- New focused tests: 7 PASS. RED: missing studio_animation module; GREEN: 7 PASS in 6.553 s. Existing media tests plus new tests: 20 PASS, 0 FAIL, 23.285 s in Python 3.13.5 with FFmpeg. Existing studio_media.py and tests/test_studio_media.py Git blobs matched base. New tests exercise 13 synthetic PNG scenes and PCM silence, real FFmpeg rendering/assembly with a test renderer (not Wan inference), 167 output frames, AV delta <=42 ms, replay without rerender, invalid input/order, short clip and interrupted job. No full repository suite run.
- Existing Naran private vector readalong EPUB SHA-256 03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76: PLAN_ONLY check, 13 pages and imported 12 MP3 narration tracks converted to 24 kHz PCM, 1 s synthetic cover silence. 786624 samples, 32.776 s, 787 required frames, 809 planned generation frames, longest scene 77 frames. This is not a final AI film or a newly generated Oyuna voice. No user media committed.
- Cloudflare fresh read: Workers count 0, D1 list 401, R2 list 403, subscriptions 403. No real deployment, real Wan inference, high-quality animation acceptance, paid calls, or online E2E. Local environment has no confirmed GPU.
- Source Git blobs: studio_animation.py d4dfa2bce76fbe18f738fd38602e4dc4043d5ead; tests/test_studio_animation.py 3c329e9f315dee864d64f53af893e2bfe0b5f6c0.

## Run and next gate
python3 -m unittest discover -s tests -p 'test_studio*.py' -v
python3 studio_animation.py BOOK.epub PRIVATE_SCENE_DIR MANIFEST.json PRIVATE_JOB_DIR

Manifest schema=1, mode=OPERATOR_PREVIEW_ONLY, book_sha256, pages (13 records, page 0..12, image_sha256, audio_sha256, motion). Input names page-00.png / page-00.wav through page-12. Duration policy 0.25–10 seconds per scene; longer scenes need explicit subdivision work. Plan does not start inference. Use the existing private approved illustrations, never original child photos. Live --execute must be done on an authorized server with confirmed compute costs, pinned official code/weights, privacy protections, appropriate model/license review. Wan's upstream example specifies a 24 GB GPU with offloading; free weights do not mean free compute. 241-frame scene bound is not a measured capacity.
Reference: https://github.com/Wan-Video/Wan2.2 ; https://github.com/Wan-Video/Wan2.2/blob/main/generate.py ; https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B (Apache-2.0 model card).
Next: grant required Cloudflare scopes and verify free quotas; confirm authorized remote GPU and actual approved page inputs. Validate one real scene, then full 13-scene quality/sync/latency/cost, connect server job queue and private media delivery, then run genuine HTTPS E2E. Never substitute vector preview for AI acceptance.
