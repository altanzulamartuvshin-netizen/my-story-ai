# W07 Mongolian story context and separate reviews

**UI update verified on the running Studio. Production NOT_READY.**
http://127.0.0.1:8776/studio#quality-page12

- Original Mongolian sentence above each artwork; cover shows the original title.
- Previous/next navigation and adjacent sentences/events.
- Explicit Mongolian required cast, objects/states, room, action and forbidden entities.
- Existing approved child master/angle. Mother: **Лавлах дүр батлагдаагүй**; no false reference or new image.
- Separate character-consistency and story-alignment forms, notes, versions and storage.
- **All four prior page12 character values preserved**, including the complete legacy row, version 2 and digest.

Implementation: `0a58f6a` on `codex/w07-real-book-acceptance-20261205`.
The following evidence commit changes no implementation.

Actual-service browser checks passed at **390 / 768 / 1440**. Screenshots show
the preserved four values and the new story form still awaiting judgment. The
live browser made no review submissions. An isolated fixture separately tested
story save/reload, stale CAS and preservation of a legacy character row; its
new labels were synthetic and discarded. No actual human judgment was invented.

Focused regression: **24 tests + 23 subtests PASS**. No AI inference, generation,
reservation, paid API or model download. **20/20 unchanged.**

- [390px screenshot](w07-context-live-390.png)
- [768px screenshot](w07-context-live-768.png)
- [1440px screenshot](w07-context-live-1440.png)
- [preservation.json](preservation.json): exact before/after legacy-row hash equality; no private note or raw payload exported.
- [browser-results.json](browser-results.json): isolated save/reload and actual-service read-only checks.
- [checkpoint.json](checkpoint.json): scope, source hashes, acceptance and current limitations.
- [unit-summary.json](unit-summary.json), [unit-results.xml](unit-results.xml), [unit-network.json](unit-network.json).
- [evidence.json](evidence.json): commit/tree and artifact hashes.
- [Design and data-compatibility notes](../../docs/benchmarks/W07_STORY_REVIEW_CONTEXT.md).

Migration 008 only adds `quality_story_reviews`; the existing database, 58 case IDs,
old snapshots and character judgments are not replaced or reimported. The text
comes from the existing SHA-pinned real PDF, not the differing W02 sample wording.
The experimental contract is not promoted to production approval. Story AI guesses
remain withheld until story observations are saved; saved character ratings do not
unlock them. Work drafts use the current combined review digest and remain DRAFT.

The mother reference, original live-order provenance, calibration/holdout and final
book approval remain unresolved. Existing assets, manuscript, approvals, ledger,
payment protections and 143 gates are unchanged. Database backups, credentials
and private notes are excluded. Reload the existing Studio tab for the new UI.
