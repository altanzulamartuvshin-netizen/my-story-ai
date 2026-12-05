# W07 story context and independent review forms

The running Studio at **http://127.0.0.1:8776/studio** now shows the original
Mongolian sentence above each artwork, previous/next plot context, explicit
Mongolian scene requirements and supporting-character reference status. Character
consistency and story alignment have separate forms and persistence.

The operator's four saved page12 character values were present before this change.
Their complete existing SQLite row, version 2 and review digest were preserved
exactly. No actual character/story judgment was submitted by implementation or
live browser verification. New story review rows remain zero at verification.

## Text and requirements

`samples/naran_verified_manuscript.json` contains the title and 12 original
sentences extracted from the existing SHA-verified book PDF using the W04 reader.
The PDF/archive hashes, derived plan hash and extracted text binding match W04.
The W02 illustrative wording is not used as the original manuscript. The source
JSON has a pinned SHA and forced LF endings so Windows checkout conversion cannot
change the hash. The original manuscript, PDF and artwork are unchanged.

The cover displays the title. Story page N remains PDF physical page N+1.
Previous/next controls and an adjacent-event panel show both original sentences
and the draft Scene Contract's Mongolian action descriptions. The last page does
not invent a following event. The expected cast, present objects/states, room,
action and forbidden entities are listed separately. The object state registry
does not make an absent/forbidden live bird into a required object.

The approved child master and angle remain visible. There is no approved mother
reference in the verified dataset, so the UI explicitly displays **Лавлах дүр
батлагдаагүй**. It never substitutes the child's reference as the mother, invents
an approved image, or generates a new reference. Supporting-reference cards can
render approved image entries when an approved source supplies them; the current
dataset supplies none. Expectations remain draft requirements, not a recovered
production approval or an AI verdict about the image.

## Independent persistence without rewriting legacy judgments

Additive migration `008_story_quality_review.sql` creates only
`quality_story_reviews`. W07 startup applies it without invoking engine/order
initialization, reimporting cases or replacing the database. Normal Studio
initialization also includes the migration.

The character form saves the four CHARACTER case values with `scope=CHARACTER`.
Existing legacy payloads/digests retain their original format and remain valid.
New scoped saves retain previous signal values and reviewed-case membership;
they do not mark untouched signal/story checks reviewed. No migration rewrites
old rows. Before changing the live service, a private ignored SQLite backup and
row fingerprints were captured.

The story form has its own checks for each expected character, object/state,
environment, action and forbidden entity, plus the existing six signal cases
where relevant. It uses `/api/admin/quality/story-review`, with its own version,
digest and CAS guard. Saving it never updates `quality_page_reviews` or its four
character values. Saving characters never updates the story-review table.
New story-only ratings do not create character judgments. The 58 imported case
IDs remain unchanged; the separate story-page count is displayed explicitly.

Story bindings include the image/contract/receipt context and verified text/
requirements. Stale images or changed text invalidate story reviews. A damaged
text artifact blocks the new story form while keeping already valid character
ratings available. Customer access remains admin-protected. Notes are rendered
as text and kept private to admin endpoints.

Character model scores appear only after saved character observations. Automatic
story guesses remain absent until a story review is saved, even if the four
character ratings were previously saved. Work drafts bind to the current combined
character/story digest. Editing either category makes previous work drafts stale.
No rating becomes a release, identity PASS or generation approval.

## Verification

Focused regression: **24 tests + 23 subtests PASS**. This includes the eight new
story-context/isolation checks plus existing product-quality and W07 boundary
checks relevant to the changed API, storage and DRAFT binding. JavaScript syntax
checks pass.

An isolated browser fixture verifies all 13 sentence/requirement views, separate
story save/reload, stale-story CAS and exact preservation of a legacy character
row. Its new labels are synthetic and discarded. The actual running W07 service
was then checked read-only in real Chromium at **390/768/1440**, including the
four visible saved values, sentence placement, adjacent events, mother placeholder,
real image/crop loading and no horizontal overflow. On the live service the
browser only logged in, navigated, captured screenshots and logged out. It made
zero review writes. The character rows and story-row count were checked unchanged.

The actual full pre-change page12 row fingerprint still matches after migration,
restart, navigation and browser verification. The database and backup, login
credentials, raw notes and raw original artwork are excluded from Git evidence.
Screenshots are of the real running UI and existing fictional AI illustrations.

New model calls, AI images, reservations and paid API calls are **0**. The same
W07 candidate branch is used, with no main merge or deploy. The 20/20 cap,
original assets, approval/ledger/payment protections and 143 release gates remain
unchanged. Mother provenance, original live-order reconciliation, calibration and
final book acceptance remain unresolved. **Production NOT_READY.**

Reload the already-open Studio tab to fetch the updated scripts. Existing saved
values are loaded from the preserved row; nothing is automatically submitted.
