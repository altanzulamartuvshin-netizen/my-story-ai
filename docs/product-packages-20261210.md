# MY STORY AI: approved product catalog (2026-12-10)

## Owner-approved pricing

| Package | Price MNT | Includes |
| --- | ---: | --- |
| book | 19900 | Online reader |
| audio | 25900 | Online reader + narration |
| animation | 39900 | Online reader + narration + animated story |

Upgrade quote: book to audio 6000; audio to animation 14000; book to animation 20000. Use the same approved character references, story and illustrated pages, not a second order requiring regeneration.

## Scope and release gate

- GET /api/packages returns the canonical versioned price catalog, cumulative features and upgrade quotes. It is read-only; checkout_enabled is false.
- This candidate does not enable payment, issue invoices, grant paid access, deploy, call an AI provider or move funds. Legacy single-price pilot orders and invoices remain unchanged. Reject package fields on legacy order creation to avoid billing at the old price.
- Before enabling checkout, implement an immutable server-side order/package/quote snapshot, owner isolation, verified invoice settlement with idempotency, cumulative entitlement, exactly-once upgrade, and refund/access reconciliation. Never grant entitlement from a client claim, screenshot or provider callback alone.
- Gate each tier on real delivery: 13-page approved reader; verified Mongolian narration; verified animation with consistent multi-character identities. Confirm per-order production costs, commercial rights and privacy controls. Do not collect payment for unavailable packages.
- Use fictional fixtures and no paid calls by default. Preserve existing approved books and references.

## Verification

Local standard-library tests: python3 -m unittest discover -s tests -p 'test_pricing_catalog.py' -v: 10 PASS.
Module and test compilation passed. Full studio HTTP/browser tests, real payment, audio/animation production, and deployment are NOT_RUN.
Base: 8a46ba6def780966487f366f9085f7b57279755a (fictional cast QA; includes local runtime and puzzle integration).
