# CLOUD EXEC03 — verified private media preview, production blocked

Base: 8293d2c28d7f1f632f45c8bb2cc12efe516a03ed. The standard preview remains unchanged. The opt-in sandbox entry can also serve three previously imported, technically validated private preview assets; it does not generate them or implement customer fulfillment. No child photos, audio, video or credentials are committed. Do not activate public/customer/paid delivery.

## Local evidence (2026-12-11)

- Both full build modes passed. Source build dependencies were matched to their Git blob IDs. Both 13-page synthetic EPUBs: 18,743 bytes, SHA-256 1fffc74e9458ede75a889666e9f130dba3d51ac1de79ff03b9616bff7f906261. ZIP CRC, XHTML, SVG and spine were checked.
- Node 22.16.0: node --test cloud/test_order_queue.mjs cloud/test_sandbox_book.mjs cloud/test_full_build.mjs cloud/test_private_media.mjs => 19 PASS, 0 FAIL, 0 skipped; 1.868 s. Actual preview authentication, 20 concurrent sandbox requests, 10 unique orders, SQLite persistence across reopen, byte-exact EPUB delivery. Local batch 117.76 ms including download verification; not a distributed load benchmark.
- Four private media tests separately passed with actual imported Naran readalong EPUB, WAV and MP4 bytes (R2-shaped local adapter, not real R2). Readalong EPUB: 13 pages and 12 MP3/SMIL pairs. Original MSTURBO: 12 clips with matching SHA-256 and scene durations. Preview MP4: 1920x1080, 24 fps, 2880 frames, H264 + mono AAC 24 kHz, both streams 120 s. Full decode passed. Source receipt states previously rendered vector animation, not high-quality generative AI film; provider provenance, full speech semantics, commercial rights and release not verified.
- Browser HTTPS test BLOCKED: Chromium returned ERR_BLOCKED_BY_ADMINISTRATOR. No browser PASS.
- Cloudflare account: Workers count 0, D1 list HTTP 401 (missing D1 scope), subscriptions HTTP 403 (missing Billing Read). No D1/Worker/R2 creation, no upload, no new paid or AI calls. Full repo suite and real online E2E NOT RUN.

## Opt-in operator-only media delivery

Build with python3 cloud/build_preview.py NEW_EMPTY_DIR --order-sandbox. Only after billing/quota and least-privilege deployment permissions are verified: use a private R2 binding MEDIA_BUCKET; keep public bucket access off. Upload each independently verified file under private-preview/<sha256>/<readalong|narration|video> with stored SHA-256 checksum (R2 Workers put sha256 option). Check metadata read-back before enabling. See https://developers.cloudflare.com/r2/api/workers/workers-api-reference/. Trusted server configuration MEDIA_PREVIEW_MANIFEST is JSON {schema:1,mode:"PRIVATE_IMPORTED_PREVIEW",release_allowed:false,assets:{readalong:{sha256,bytes},narration:{sha256,bytes},video:{sha256,bytes}}}. All three entries required. MEDIA_PREVIEW_ENABLED=1 is operator opt-in; PREVIEW_KEY remains required. GET/HEAD /api/private-media/readalong, /api/private-media/narration, /api/private-media/video. Missing object, absent SHA-256, mismatched size/hash or returned range fails closed. Only single byte ranges accepted. The existing sandbox order route is book-only; media is a separate operator preview, not a paid-order link. Stored checksums are verified against trusted manifest, not independently rehashed per ranged response. Real R2 runtime semantics still require testing.

Evidence files (local Git blob SHA):
- cloud/private_media.mjs ea249826ad7db39871fb82ac97366528a7ff750f
- cloud/test_private_media.mjs fe76e47efbddc8b351eed0d9da549217b3384b75
- cloud/build_preview.py d0d2d700a9ff8ab62facfd95c7c5f990694afe5a
- cloud/sandbox_entry.mjs 9f7f9a52bb769c10724b88ee7d3af29559b5ab13
- cloud/test_full_build.mjs e96fcc8a097f26001279bfafe4b86e891b220a04

Next gate: reconnect Cloudflare Billing Read and D1 Read/Write, verify Workers Write and R2 permissions plus actual free quota. Then deploy only private synthetic preview and run Worker/D1/R2 HTTPS E2E. Live Oyuna generation and real high-quality generative animation require a verified server provider, budget, rights and actual visual/audio acceptance; no replacement with vector fixture.
