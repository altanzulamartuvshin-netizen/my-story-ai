# W03 offline quality evidence

**Production NOT_READY · Additional inference cost $0 · Real AI images generated 0**

Tested implementation: [`8fcf00b9f29a69ea393f7cfaffdab7f814fa894f`](https://github.com/altanzulamartuvshin-netizen/my-story-ai/commit/8fcf00b9f29a69ea393f7cfaffdab7f814fa894f).
Parent: W02 `691d3e57b3248dd05e04805a56135ca082912536`.
This evidence commit adds test artifacts only; implementation source is unchanged.

| Verification | Actual result |
| --- | --- |
| Full offline Python regression | 212 passed; 82 subtests passed; exit 0 |
| JS customer/generation/payment contract | 18 passed; exit 0 |
| W03 Studio, 390 / 768 / 1440 | PASS; document widths exactly match viewports |
| Contract UI | Create, edit, save, stale-revision rejection: PASS |
| Admin notes | Customer detail/list omit internal data; customer QA action rejected: PASS |
| Offline pixel comparison | Actual hashes, dimensions, blank/reuse signals and reference distances computed |
| Automatic scene/identity semantics | UNKNOWN; no calibrated recognition model |
| Desktop/mobile manuscript book | 3-page preview, both 13-page PDFs, exact text, reader and restart: PASS |
| Print preflight | Native 300.03 effective DPI; both pinned font faces verified; not printer certification |
| PDF layout inspection | Both PDFs rendered; 26/26 pages inspected in contact sheets |
| Preservation | Existing assets, manuscript, approvals, payment/release gates and 20/20 cap retained |

The six Naran page07–12 tests use synthetic images and explicitly bound operator
test observations. Page09's unclear blue wings stay UNKNOWN. The actual Naran
pixel files are absent from this checkout; **fresh real-image semantics are
NOT_RUN/UNKNOWN**. Historical findings are not treated as new pixel recognition.

Windows PDF readers, the first flipbook page, and read-only SQLite connections
close explicitly. The browser harness stops only its owned Windows process tree.
Font verification uses pinned upstream bytes/license and embedded font names;
the old filename heuristic is removed. No cap or human-release gate was loosened.

- [Commands, source/tree IDs, hashes, limitations and detailed results](evidence.json)
- [Final offline network guard](final-regression-network.json)
- [Studio browser results](studio-browser-results.json)
- [Desktop/mobile book results and export hashes](manuscript-browser-results.json)
- [390 screenshot](w03-quality-390.png), [768 screenshot](w03-quality-768.png), [1440 screenshot](w03-quality-1440.png)
- [Screen PDF contact sheet](desktop-fixture-book-contact.png), [print PDF contact sheet](desktop-fixture-print-contact.png)
- [Font release provenance and hashes](../../assets/fonts/dejavu-2.37/manifest.json)

Full source and API details: [W03 documentation](../../docs/benchmarks/W03_OFFLINE_QUALITY_ENGINE.md).
