# Private cloud preview (2026-12-10)

Reuses pricing_catalog.public_catalog and flipbook/template.html. The new Worker serves only an authenticated, manually edited synthetic 13-page example and approved price quotes. The SVGs are schematic fixtures, not AI images. No customer intake, generation route, database, real photo, audio, video or payment binding. The compact manuscript adapter rejects truncated and malformed responses and known observed language errors; it is not a semantic or Mongolian fluency judge, and never auto-approves a manuscript.

Build: python3 cloud/build_preview.py /path/to/new-empty-output
Test: node --test cloud/test_preview.mjs (Node 22; 9 tests passed in isolated local module test).
Deploy only as a private test Worker after budget and access checks, using secret_text PREVIEW_KEY (random ASCII key, at least 32 characters) with no secret in Git. All routes deny access if missing or incorrect. Do not publish for customer use, enable paid AI, or attach persistent storage. Full original Studio regression, actual Worker HTTP/browser test and end-to-end production delivery require separate evidence.
