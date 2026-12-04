---
name: my-story-book-qa
description: Validate MY STORY AI picture books from Character Lock and preview through the 13-page Mongolian PDF, print export, and flipbook. Use for book release checks, manuscript regressions, or comparing fixture and live Cloudflare FLUX results.
---

# MY STORY AI book QA

1. Run from the MY STORY AI source root. Record the source commit and selected book. Use the project Python environment with `requirements.txt`, pytest, Playwright, and its Chromium browser.
2. Start with the existing zero-cost checks. Use only the isolated synthetic account and sandbox payment in the browser test. Write outputs outside the working tree.
   ```bash
   python -m pytest -q tests/test_own_story.py tests/test_character_review.py tests/test_character_revision.py tests/test_live_book_factory.py tests/test_print_native_dpi.py tests/test_reader_access.py
   python tests/browser_manuscript_13.py /absolute/path/to/book-qa-output
   ```
3. Open `browser-results.json` and the downloaded files. Confirm desktop and mobile each open the 3-page preview, download the cover plus 12 story pages in both PDF exports, preserve the approved Cyrillic text in order, and advance through the reader. Confirm print output meets the project's 300 effective DPI gate. Keep preview, final PDFs, and reader evidence tied to the same order.
4. For a named live book, reuse its existing approved master, angle, preview, final pages, and exports when available. Visually compare each page to the approved character for face, hair, clothing and accessories, apparent age, and body proportions. Record each mismatch by page. Confirm the preview matches the corresponding final artwork and the PDF and reader use the approved manuscript. A face similarity score or a passing fixture cannot establish live character continuity.
5. For an explicitly authorized fresh live run, use the existing private MY STORY AI runtime and its built-in quota and usage tracking. Verify the free plan and current usable quota before inference. Use synthetic subject data for QA. Stop on a quota or provider hold and preserve completed work. Report the checked artifacts, failures or blocked checks, fixture or live provider, new calls, and any verified cost.
