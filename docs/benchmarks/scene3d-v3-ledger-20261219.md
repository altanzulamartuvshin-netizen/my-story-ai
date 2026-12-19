# V3 local deterministic 3D handoff · 2026-12-19

Start: ~08:02 Ulaanbaatar. Target 180 min maximum, incremental monetary budget 0. Branch candidate/my-story-hero-research-20261217. Baseline local 039e20c, remote e2ea25643df7b211ef4ec5ee55d97325519c1d84. No production / private data / real-photo usage.

- [x] Root failure review: prior T4 V2 output lacks rabbit and ball; prompt truncation guard already shipped.
- [x] Local Blender 4.3.2 available; no need to spend Colab T4 quota. Original persistent 3D geometry, one prop and explicit action timeline. Three rendered keyframes individually visually checked (before/transfer/after): both characters and ball present, ownership changes correctly. First CPU denoise failed due missing OpenImageDenoise; disabled denoise, improved legs, facial expression and lighting, 64 samples.
- [x] Fixed job + renderer + local admin preview / review + integrity checks. All previous V2 jobs immutable; no claim of photo likeness.
- [x] 17 focused tests passed; extended suite 82 tests + 10 subtests passed, plus 5 final scene/index tests passed. Fixture browser: Studio index and three test images, actual H.264 playback, 1280/390 viewport no overflow. This is fixture evidence, not real Blender quality.
- [ ] Full actual 36-frame render, encoded clip, system import-equivalent preview, browser desktop/mobile, operator visual review, regression and candidate push.
- [ ] Record real run and archive standalone test MP4 privately in Library. No production deployment; rollback candidate commits and disable preview flag.
