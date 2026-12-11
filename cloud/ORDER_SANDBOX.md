# CLOUD EXEC02 — private synthetic book order to EPUB

Base checkpoint: e9fc80e062f3925596721589ce6167ca9f3b945d.

This opt-in entry is not production and does not enable actual customer accounts, payments, photo uploads, external AI generation, audio or animation. The default read-only preview entry is unchanged. The sandbox uses fixed fictional identities and the existing private preview's health authentication boundary; it must never be exposed as customer authentication. It accepts 10 bounded idempotent test slots and requires same-origin HTTPS POST. Order authorization is synthetic, not a payment. The completion receipt stores the SHA-256 of the trusted build-time EPUB, and changed bytes are refused at delivery. The build-time fixture is not personalized AI output. No claim of real-customer data deletion or distributed concurrency is made.

Build opt-in package: python3 cloud/build_preview.py NEW_EMPTY_DIR --order-sandbox
Default package: python3 cloud/build_preview.py NEW_EMPTY_DIR

A future isolated deployment must first pass account free-quota/budget/access checks, configure the existing preview auth, apply cloud/order_queue.sql to a dedicated test D1 database, bind ORDER_DB, and set ORDER_SANDBOX_ENABLED=1. No deployment performed in this increment. Do not enable for customers. POST /api/sandbox/book-orders with JSON containing only integer slot 1–10 and exact same-origin Origin header. GET /api/sandbox/book-orders/{id} and /api/sandbox/book-orders/{id}/epub. Never retry an interrupted external job blindly.

## Local evidence

Node 22.16.0. Actual command: node --test cloud/test_order_queue.mjs cloud/test_sandbox_book.mjs
Result: 14 passed, 0 failed, 0 skipped; 7 new tests and 7 existing. SQLite with two connections, real Request/Response objects, an embedded small synthetic EPUB fixture and a test double for the existing preview authentication boundary. The opt-in build script was syntax-checked with Python and the entry with node --check; complete build/real Worker authentication/browser/D1/production E2E not run. No external provider calls or additional paid services.

Locally tested Git blob IDs:
- cloud/order_queue.mjs: 6d2811dd89aafe64f7e3fd1b3c498a10b2ded9f5
- cloud/sandbox_book.mjs: d17724db562728ebd0faa9c84d51a7d352e8ae15
- cloud/test_sandbox_book.mjs: 574785594db21292be488c63779edf787c4ef253
- cloud/build_preview.py: 25963e0d9e82e237a5cb9ca8cf3e788a454a160f
- cloud/sandbox_entry.mjs: 21c8651aa395f47db9698bc741db9258feb9c76b

Next: verify full 13-page build and existing auth, then gated real D1/Worker test. Audio and animation must use verified actual artifacts, not placeholder completion. No public release or production merge. The recorded Cloudflare billing/pages permission blocker must be resolved before new resource provisioning.
