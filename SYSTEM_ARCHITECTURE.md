> EXECUTION 05: Шинэчилсэн зурагтай дүр, асуулга, нууцлал, launcher болон бодит хязгаарын заавар: [PERSONALIZED_CHARACTER_MN.md](PERSONALIZED_CHARACTER_MN.md). Өмнөх release-ийн мэдээлэл нь түүхэн; зөрүүтэй бол EXEC05 зааврыг баримтална.

> **EXECUTION 02:** Шинэ нэгдсэн `FREE_CF_BOOK` туршилтын горимын заавар: [LIVE_BOOK_FACTORY_MN.md](LIVE_BOOK_FACTORY_MN.md). Өмнөх V4/LOCAL_PILOT баримт бичгийг түүхэн эх сурвалж болгон доор хадгалсан. Бодит AI, browser E2E, арилжааны эрх баталгаажаагүй.

# Architecture — modular local monolith

`studio.py` (localhost HTTP, auth/session/authorization) → `studio.sqlite3` (users, children, orders, jobs, audit) → worker → `studio_pipeline.py` → unchanged V4 `engine.py`, `providers.py`, `config.py`, `character_qa.py` → V4 `orders.sqlite3` + order-private files.

`knowledge.py` → `research/seed_kb.json`: 3 independently located source records, 1 narrow topic, 3 original scripted ideas. Mapping to canonical 160 topics/22 and 55 registries PENDING_MAPPING; reports are not the missing databases. `research_import.py` only stages raw candidates. No RAG/LLM evidence retrieval claimed.

Customer order binds topic, idea, KB version, owner, V4 private capability. Browser never receives capability token. Worker serializes state changes, jobs persist in SQLite. Three style candidates → selection hash → master/angle/cover/sample → approval revision and hashes → admin test authorization → build 9 story pages + cover → technical QA → guide PDF + flipbook → admin fixture-only release → private downloads. Technical QA checks lineage, asset bytes, dimensions, exact duplicates, not child likeness, quality or evidence efficacy.

Fixture renderer is procedural, not AI: source reference general fictional design only, not face comparison. Live V4 adapters retained; integrated style-aware route invokes same provider primitives if explicitly configured; no live execution evidence. No paid provider or fallback. Browser UI exposes only fixture path. No QPay/Messenger/TTS integrations. Separate account roles. No production deployment.

PDF 210mm square screen layout with embedded local Cyrillic font. No 3mm bleed or 300 DPI print guarantee. Offline flipbook reuses existing builder and template (desktop two-page, mobile single-page, keyboard, touch, zoom). Parent guide uses separate one-page PDF with clickable references. Audio, online expiring share links, 20/30 page flows, recovery encryption, full clinical workflow are outside the current verified slice.
