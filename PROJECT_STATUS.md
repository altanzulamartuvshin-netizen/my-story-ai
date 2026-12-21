# MY STORY AI · 2026-12-21

Verified code snapshot bd8761fcc714654173e175f23eeefe1543dfc1f5 on candidate/picture-book-first-20261221.
See QUALITY_CHECKLIST.md for the execution record and blob IDs.

The private studio and 12-page story pipeline run locally with synthetic inputs.
Fast uses one story request plus one layout request. High uses seven agents plus one layout request. Retries add transport attempts. The engine rejects mismatched page text and unknown or changed cast records. A single cast, page narration and scene metadata are shared. Free text and visual continuity need human review.

The browser test supplies a mock service explicitly. The optional Worker entry cloud/studio_entry.mjs uses the existing preview gate and ORDER_DB / MEDIA_BUCKET bindings. The entry ships without AI services. The studio requires STORY_STUDIO=synthetic and a separate server secret STORY_PEPPER (at least 32 characters). The existing Worker entry remains unchanged. Build with tsc -p cloud/tsconfig.storygen.json before bundling. Keep .story-dist local. The existing preview build must also supply preview-data.mjs and epub-data.mjs.

No deployment, live migration, production user, real child data, live AI, provider quality score or finished illustrated book. The text edition supports browser print-to-PDF and EPUB. Local FFmpeg verifies assembly of supplied tracks only.
