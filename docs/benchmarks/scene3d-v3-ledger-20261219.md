# V3 local deterministic 3D handoff · 2026-12-19

Start: ~08:02 Ulaanbaatar. Target 180 min maximum, incremental monetary budget 0. Branch candidate/my-story-hero-research-20261217. Baseline local 039e20c, remote e2ea25643df7b211ef4ec5ee55d97325519c1d84. No production / private data / real-photo usage.

- [x] Root failure review: prior T4 V2 output lacks rabbit and ball; prompt truncation guard already shipped.
- [x] Local Blender 4.3.2 available; no need to spend Colab T4 quota. Original persistent 3D geometry, one prop and explicit action timeline. Three rendered keyframes individually visually checked (before/transfer/after): both characters and ball present, ownership changes correctly. First CPU denoise failed due missing OpenImageDenoise; disabled denoise, improved legs, facial expression and lighting, 64 samples.
- [x] Fixed job + renderer + local admin preview / review + integrity checks. All previous V2 jobs immutable; no claim of photo likeness.
- [x] 17 focused tests passed; extended suite 82 tests + 10 subtests passed, plus 5 final scene/index tests passed. Fixture browser: Studio index and three test images, actual H.264 playback, 1280/390 viewport no overflow. This is fixture evidence, not real Blender quality.
- [x] Full actual Blender CPU run: 36/36 frames, 36 distinct decoded frames, 768×448, 12 fps, 3 s silent H.264; all three entities projected visibly and owner changed from rabbit to fox. Render stage 240.927 seconds. RGB MAE 1.694/1.764/1.782; decoded samples visually compared. Actual browser playback and Studio index passed 1280/390 layouts. Agent research-only review recorded; no independent human certification. Candidate code commit c2bef5d3232be90e4f0656a90048212bbda75d36. Evidence scene3d-v3-actual-20261219.json.
- [x] Recorded real run and prepared standalone verified MP4 for private Library delivery. No production deployment; rollback candidate commits and disable preview flag.
