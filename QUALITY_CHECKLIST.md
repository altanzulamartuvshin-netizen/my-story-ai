# Verification · bd8761fcc714654173e175f23eeefe1543dfc1f5

Fresh local copy of the 42 GitHub blobs below. All final commands exited 0. Local tools used Node v24.24.0, TypeScript 5.8.3, Python 3.12.16, Chromium 138.0.7204.0, FFmpeg 7.1.6.

- Initial node --test cloud/test_story_provider.mjs cloud/test_story_pipeline.mjs — 20/20 passed in 152.443848 ms.
- Initial TS2698 and TS2322 fixed with a typed provider contract and explicit terminal failure. The private runtime no longer imports the browser API.
- tsc -p cloud/tsconfig.storygen.json — PASS, 1.363 s.
- node --check cloud/studio_entry.mjs — PASS, syntax only.
- TEST_EPUB=/tmp/test.epub node --test cloud/test_*.mjs — 69 passed, 0 failed, 0 skipped, 296.929661 ms. Includes 20 baseline, 20 runtime, 13 unified engine, 16 studio. SQLite with D1-shaped statements, memory bucket, mock transport.
- python cloud/test_story_media.py — 1 passed in 0.417 s. Synthetic color and sine tracks, embedded subtitle and 48 kHz audio verified with ffprobe.
- CHROMIUM=/tmp/chrome python cloud/test_studio_browser.py — PASS, 1.753 s. Playwright against loopback, synthetic registration, upload, logout, login, reopen, mock generation, page navigation, editing, EPUB download and Chromium PDF bytes. Use CHROMIUM pointing to an available executable. The system launcher lacked a binary and the Playwright download returned 403. The local test used the Chromium binary from @sparticuz/chromium 138.0.2.
- Python zipfile and ElementTree — PASS for EPUB CRC, first mimetype entry, parseable XML and 12 sections. No EPUBCheck run.
- No live AI or cloud integration test. Human review and safety assessment remain pending. Target 95/100, unscored.

## Git blob SHA-1

```
be79a6c7bc23e70194e90739553438f4fbb1d4f8  cloud/book_export.mjs
dd8624f6019e3f67eddc6d09edb3d07a8ae00b40  cloud/fixtures/munkhnaran_12_pages.mock.json
178381eedf8301e4f6cf8ff8030c99bc17300ca5  cloud/migrations/0001_projects.sql
562837f75e556cec6b69e2ba69879b01a3a7ac37  cloud/migrations/0002_story_studio.sql
e9dc5c7df054679c076c20eeeb1c438c3468a256  cloud/project_auth.mjs
1ca6ecfb1ef61a9bc19a6b752fec418b0740783a  cloud/project_intake.mjs
c34aaa77b2fa9da3736ba8976872030178c9b0f9  cloud/project_media.mjs
0130b99829bcb8ab0a47babab213017d9a441978  cloud/project_storage.mjs
10f0e6a89f5be924b33c9c2c93cbaa034a9d7ad0  cloud/project_ui.mjs
2875ed867b6730a275eb537a2854339ebdcf36e6  cloud/project_validation.mjs
bdc3ff17d839df17196bbbd18b5fbd856e1a94c0  cloud/story_media.py
12367f58546cac54db54dd847481403dda997b63  cloud/story_pipeline.mjs
e8058aa4c9746ac095ae8626a812e3acf99fdb6e  cloud/story_provider.mjs
be6422276d3fc5c8b05b2034653e8d642b1d4c39  cloud/story_quality.mjs
491ea07d522f10ee38cd672cb783134a1c7eacb0  cloud/storybook_adapter.mjs
7d76af302c4ec123dee164887e0ff3e4bbcd143d  cloud/storygen_adapter.ts
b899f71a2d58f93d089dabc91ff68ed9561537bc  cloud/studio_entry.mjs
dee588f2fb4caf232288a04a85e1066b457770e8  cloud/studio_image.mjs
bedd39fc95cea27e6e375c10a0a58add0b9c854b  cloud/studio_router.mjs
cd1d48de9177e6e48585fe4f80a91152c9496ad2  cloud/studio_test_server.mjs
9651b30ce7f129bf47b6e4191c839ca5ee13cdae  cloud/studio_test_support.mjs
fdaf2db49602a34458988129b599d19e47b56e26  cloud/test_project_intake.mjs
2d5277c851542caa6d2975bec431a071693296d9  cloud/test_story_media.py
6859ff7082da2a5d36319ab6067892a2512d22f0  cloud/test_story_pipeline.mjs
cfda15ab5cf31c738baa4cf7b0803fafab412473  cloud/test_story_provider.mjs
538f5713c6c3c0edd74990d02a0194056e942c6e  cloud/test_storygen_adapter.mjs
8f811d86d81a7e369bb25c99ef7ac18391e0e31b  cloud/test_studio_browser.py
b3b43939e9e2df0f03d3f65eca0fa5b3595828e0  cloud/test_unified_story_engine.mjs
77b332d5b24a23c58438df1663c422c34ae51802  cloud/tsconfig.storygen.json
6d58b80463470bc7f3f84c9b5256566ec67c08d3  cloud/unified_story_engine.mjs
ab3f77ee8f76cc57567e58dff3693cab258b3aa9  cloud/vendor/storia/LICENSE
8b2a5b2496d4473ed6f3052c76242b1a29d28af1  cloud/vendor/storia/guides.mjs
084e888047c0fad2775f72edc5a79dae13dc9583  cloud/vendor/storia/reader.mjs
8fc374b1f55e03eaf3a8f4539ae0c777120c150c  cloud/vendor/storia/subtitles.py
3a8911a376d1d496390e0bcceb8d0070f34bd914  cloud/vendor/storygen/src/api.ts
ba0d94eb6edcb35b04dcafad94863314451528e7  cloud/vendor/storygen/src/appState.ts
81eac25f4b19072b18cd35d513f7e5c7a47454a2  cloud/vendor/storygen/src/pipeline.ts
5eab335349cf8321320ec167e38f7fd91ce9efdb  cloud/vendor/storygen/src/prompts/agent_prompts.ts
04f74b50b32072edd187a0fdbf6c02b3fc2a0667  cloud/vendor/storygen/src/prompts/system_policy.ts
17a44afe9b6e5624f1e694bd72c535c0911ee745  cloud/vendor/storygen/src/types.ts
6f161bfc49db026e19931855b54b94436298ad16  cloud/vendor/storygen/src/utils.ts
cdaecf1cbe36202b67723e36ee98f89e8ad0e904  cloud/worker.mjs
```
