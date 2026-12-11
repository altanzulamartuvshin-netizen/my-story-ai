# Private cloud preview (2026-12-10)

Reuses pricing_catalog.public_catalog and flipbook/template.html. The Worker serves only an authenticated, manually edited synthetic 13-page example and approved price quotes. The SVGs are schematic fixtures, not AI images. No customer intake, generation route, database, real photo, audio, video or payment binding. The compact manuscript adapter rejects truncated and malformed responses and known observed language errors; it is not a semantic or Mongolian fluency judge, and never auto-approves a manuscript.

Build (Python 3 and Node 22): `python3 cloud/build_preview.py /path/to/new-empty-output`. The build-only vendored JSZip 3.10.1 creates `example.epub` and `epub-data.mjs`. Upload only `entry.mjs`, `worker.mjs`, `preview-data.mjs`, `epub-data.mjs`, and `epub_guard.mjs` for the standard entry (the sandbox adds its existing three modules); no Node runtime or ZIP generation is needed in the Worker. Third-party notices are in `cloud/vendor/THIRD_PARTY_NOTICES.txt`.

Test: `node --test cloud/test_preview.mjs cloud/test_epub.mjs cloud/test_download.mjs`. The authenticated route `/download/book.epub` serves the prebuilt fixture, or fails closed if missing. EPUBCheck and real e-reader compatibility have not been established by these tests.

Deploy only as a private test Worker after budget and access checks, using secret_text PREVIEW_KEY (random ASCII key, at least 32 characters) with no secret in Git. All routes deny access if missing or incorrect. Do not publish for customer use, enable paid AI, or attach persistent storage. Full original Studio regression, actual Worker HTTP/browser test and end-to-end production delivery require separate evidence.

EXEC11 integrity gate: rebuild old export directories into a new empty output; old `epub-data.mjs` files without the build-time SHA-256 export are refused for EPUB download and sandbox order creation. This gate checks bytes against the trusted build receipt, not EPUB conformance or publication approval. Keep the private preview auth and noindex protections. Focused regression: `node --test cloud/test_epub_guard.mjs`.
