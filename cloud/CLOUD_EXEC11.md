# CLOUD EXEC11 — fail-closed EPUB receipt boundary

Base: 6b7ca26977fd028e362a6bdec70b1e56c2c2f584. No changes to the underlying order schema, prices, SEO landing, renderer, private media storage or auth; no production deploy or public indexing.

Confirmed defect: both built entrypoints passed arbitrary EPUB base64 to the existing handlers. Existing runtime checks of the ZIP prefix did not establish that the bytes matched the trusted build. Corrupted bytes could reach the synthetic order state machine.

Fix: emit an exact SHA-256 receipt in the generated module; both entries apply a shared bounded canonical-base64 + SHA-256 check before handing off the EPUB payload. Cache only the resolved payload. Missing/changed receipt or bytes removes the EPUB from the payload, preserving other preview functionality. Build script copies the guard module. Old generated exports must be rebuilt into a new empty directory. This detects mismatch to the trusted build, not malicious replacement of both receipt and content or full EPUB conformance. Existing private access/noindex and quote-only catalog unchanged.

## Observed local evidence
- Baseline source blobs for build_epub, build_preview and both entries exactly matched the GitHub base. Existing sandbox_book.mjs d17724db562728ebd0faa9c84d51a7d352e8ae15, order_queue.mjs 6d2811dd89aafe64f7e3fd1b3c498a10b2ded9f5 and order_queue.sql d21eedd2ba9772aa92d523d18ac8154e364d016b matched and were not modified.
- RED: node --test cloud/test_epub_guard.mjs, 2 PASS / 7 FAIL, 239.573 ms; log sha256 401d1a0771e2e01e02dc98088e3ff89c6a55147388d02dc60732735ab19eb6a2.
- GREEN/final: 10 PASS / 0 FAIL / 0 SKIP, 1040.059885 ms, Node 22.16.0, Python 3.13.5. Log sha256 bc81a1b24e0e7543840f6e7f0d34a8658f305deb9ecb2c88f9f3df79851af389. Syntax checks passed for first implementation; final changed entrypoints exercised by Node tests.
- First 8 tests exercise actual entrypoint modules with observation-only downstream doubles; ninth tests build receipt serialization with upstream generator double. Tenth uses actual unchanged sandbox and orderStore modules on real local SQLite, generated synthetic 13-page EPUB-shaped ZIP, auth-boundary double. Changed/truncated bytes -> 503 and zero rows. Correct bytes -> 201, exact download -> 200, noindex preserved, replay -> 200, one row, receipt hash matched. No full real vendor EPUB build, EPUBCheck, deployed D1, real auth or customer/payment E2E run in EXEC11.
- New paid resources/API calls: 0. Actual private GPU, real D1/R2/Billing access, final scene inputs and full product E2E remain blocked by EXEC09/10. Do not rerun unchanged failed permission requests or claim release.
- Command: node --test cloud/test_epub_guard.mjs. Next: verify existing cloud permissions only when changed; authorized private deployment and full build/browser tests; audio order bridge and actual artifact delivery remain unfinished. Preserve exact approved source/reference hashes and never publish private media.
