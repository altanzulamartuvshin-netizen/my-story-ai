# CLOUD EXEC12 — reuse-first audio order adapter

Base: 181ed4b7acf39cebd9085893c86c745d83f23ae2. Private candidate only. No new external engine, API generation, deployment or payment activation.

## Factory assembly record
- Reuse existing studio_media assembler, studio_animation file utilities, pricing_catalog, D1Query and fenced queue from cloud_animation_worker; no new dependencies or queue schema migration.
- Extract the existing media input validation into a shared function, retain assembly behavior and add the audio package to the common worker. Price comes from the existing catalog. Add a small audio CLI with PLAN_ONLY default and explicit operator-preview, zero-cost and sandbox confirmations before D1 access.
- Audio order validates exact 13-page EPUB and all 13 WAV inputs before claim. The existing assembler actually encodes MP3; the adapter preserves exact EPUB bytes. Verify local receipt, sample timeline and output hashes before ASSEMBLED_TEST. A completed receipt is verified on replay, and existing/uncertain work is never overwritten or blindly retried.
- Inputs are operator-provided. This is not customer authorization, TTS, payment, R2 delivery, full EPUB conformance or public release. No live AI or real child images used. No paid API calls or resource purchases.

## Observed local evidence
Python 3.13.5; FFmpeg 7.1.5-0+deb13u1. Real local SQLite with remote D1 interface substituted. Real FFmpeg on synthetic WAV/EPUB and animation fixtures.
- RED: unittest discovery of new test file failed because cloud_audio_worker did not exist (1 import error; no functional test ran). Log SHA-256 dccd3fde27940bf9428337384ddb6a0aff956853910bedd3066b9a0221ad8845.
- GREEN: new audio suite 14 PASS, 0 FAIL, 0 SKIP in 1.491 s. Log SHA-256 c2962a5f4b3893666f514f331d6aa521d3a0346247b7752f3b5be8b553883637.
- Final combined worker regression: 24 PASS, 0 FAIL, 0 SKIP in 28.302 s (14 new audio + 10 unchanged animation tests). Log SHA-256 60b469756ee07c695b946758a349fd8e26f6dc71aa1c11157d8b805f1b27bd6e.
- Final media regression: 13 PASS, 0 FAIL, 0 SKIP in 16.868 s. Log SHA-256 73f09e5955ec0d7d690bd316e928b683dee7fa876d1701b234d1f8d17a237248.
- Total final unique tests 37, 0 FAIL. No full repository test suite. Test times are suite wall times, not product performance benchmarks.
- Checks include exact EPUB copy, MP3 SHA-256 and decoded sample length, unchanged output after restart, bad hash/missing cover, wrong package/price, unauthorized order, lost claim/completion, altered input and artifact, existing delivery, changed manifest and expired lease. Synthetic audio contains tones, not validated Oyuna narration.
- Original component/test blobs verified: studio_media.py ab3358f0765a8cd8d5accd824e172c76fb85eb67; cloud_animation_worker.py 1498ec859d22e4aaa49fb54ff035e54f9e67370a; studio_animation.py d4dfa2bce76fbe18f738fd38602e4dc4043d5ead; pricing_catalog.py 631b2893febbb296dd72cfb756e03a1ab187fddb; cloud/order_queue.sql d21eedd2ba9772aa92d523d18ac8154e364d016b; tests/test_cloud_animation_worker.py f5eafc894640137a468a0373a80859a799032952; tests/test_studio_media.py c3973808b493eee4064b0e1e7d81f2c7f1f92895.
- Candidate tested blobs: studio_media.py 93a61849c4540591f554f065fb3a4ef18a7c91ba; cloud_animation_worker.py 03123c4c798b3cf070a76b53671568a1b97fac5c; cloud_audio_worker.py 43091e736adbdf3195e0b85c4dd0b4e9757726ad; tests/test_cloud_audio_worker.py 8c83c35bb35d1b6349497fd931e43e4af3792ac1.

## Reproduce
python -B -m unittest discover -s tests -p 'test_cloud_*worker.py' -v
python -B -m unittest discover -s tests -p 'test_studio_media.py' -v
Audio CLI defaults to PLAN_ONLY: python cloud_audio_worker.py ORDER_ID WORKER_ID BOOK SOURCE MANIFEST JOB

## Remaining release gates
Previously verified D1/R2/Billing permission failures and GPU/asset blockers were not re-probed or bypassed. Need confirmed private cloud resources, real 13-page accepted image and narration manifest (existing 12 clips; cover timing unresolved), safe storage, actual private three-package online E2E, live payment sandbox, browser and final review. No public publishing. Audio technical assembly uses existing verified modules; no replacement of approved source images, voice or generation engine.
