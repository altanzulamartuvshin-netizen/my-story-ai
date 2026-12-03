# EXEC07 security notes

Local pilot only. This does not replace the EXEC05/EXEC06 limits below.

Checked in this pass:

- Customer HTTP calls to `confirm-bank` and `confirm-sandbox` return 403. The customer pages do not render those actions.
- Admin `GET` of a child's source photo returns 403. The new admin overview, user list and audit feed do not include password hashes, salts, nicknames or image bytes.
- A second browser context cannot read another account's order or book (403).
- Consent withdrawal from the profile page erased two synthetic child profiles. Financial invoice rows are kept and were already shown by EXEC06 not to contain the child nickname.
- Book bytes stay 403 until review completes, and return to 403 for the customer after a refund is recorded.
- Login lockout behavior was re-run with the EXEC06 tests (15/15 including withdrawal and print).
- Framing stays `DENY` unless `STORY_PREVIEW=1`, which is only for the operator console. The packaged server still binds to loopback unless `--bind` is set.
- `STORY_PREVIEW_ADMIN_PASSWORD` is read from the environment and is not stored in this repository. It must not be reused as a production password.

Not claimed: penetration test, TLS, encryption at rest, PostgreSQL row security, forensic deletion, legal review, or a production deployment.

---


> **EXECUTION 06 update (supersedes the "no rate limiting" and "no full account deletion" limits below, for these items only):** login lockout (5 failures / 15 min per username, identical for unknown names, HTTP 429) and a signup throttle exist, in-process only, verified by automated and real-HTTP tests. Guardian consent withdrawal (`withdraw-consent`) erases a child's orders, files, photos, questionnaire and profile; settled invoices remain as pseudonymous financial records. Payment settlement is admin-attested; callbacks and screenshots are never accepted. Still absent: DoS hardening, TLS, encryption at rest, key management, retention scheduler, independent penetration test, legal review.

> EXECUTION 05: Шинэчилсэн зурагтай дүр, асуулга, нууцлал, launcher болон бодит хязгаарын заавар: [PERSONALIZED_CHARACTER_MN.md](PERSONALIZED_CHARACTER_MN.md). Өмнөх release-ийн мэдээлэл нь түүхэн; зөрүүтэй бол EXEC05 зааврыг баримтална.

> **EXECUTION 02:** Шинэ нэгдсэн `FREE_CF_BOOK` туршилтын горимын заавар: [LIVE_BOOK_FACTORY_MN.md](LIVE_BOOK_FACTORY_MN.md). Өмнөх V4/LOCAL_PILOT баримт бичгийг түүхэн эх сурвалж болгон доор хадгалсан. Бодит AI, browser E2E, арилжааны эрх баталгаажаагүй.

# Security report — synthetic local pilot only

Verified in direct and actual localhost HTTP tests: separate sessions, PBKDF2-SHA256 salted passwords, hashed expiring tokens, HttpOnly/SameSite cookie, logout revocation, role-based pilot authorization, order/asset owner scoping, request-header/origin guard, no unauthenticated access, idempotency, active job exclusivity, explicit restart handling, private file/hash checks, deletion, local backup/restore. V4 normalization removes EXIF; V4 regression passed. New studio does not accept photo upload or free-form AI instructions. No credentials in delivered archive, no real child records/photos in generated samples. Source reports can contain historical family context and should remain private.

Limits: no independent penetration test, no production TLS, no rate limiting/DoS hardening, no encryption at rest for SQLite/capabilities/backup, no key management, no audited retention scheduler, no full account deletion, no third-party privacy/legal review, no review workflow for real AI output, no independently reviewed child-development guidance. Local admin sees all pilot orders; access is intentionally operator-scoped. Runtime protected by loopback/Host guard, not safe to expose online. Backups preserve data outside normal deletion and require operator handling. SQLite dual-database writes are not distributed transactions; crash can leave orphaned data and requires reconciliation. Legacy server should not share data concurrently. External provider output/terms not independently verified in live execution. No production release or real child data allowed.
