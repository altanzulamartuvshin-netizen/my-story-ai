# Colab cast V2 · execution ledger (2026-12-19)

Goal: validate separate fictional reference-to-scene composition and controllable short video on free T4, then import review-only evidence into My Story AI. Production and real-person data remain closed. Baseline local c87a5cb / remote d65d05f8602628c03089597eb74dac3e93dd9f75. Start 07:46 Ulaanbaatar, target 180 minutes maximum; no new spending.

- [x] Inventory: V1 ZIP was imported, 25 decoded frames and browser playback verified; visual action failed. Private cast/story pipeline already requires individual references, full manuscript and reviewed media.
- [x] Research: Diffusers 0.36.0 SDXL IP-Adapter Plus spatial masks support separate references; AnimateDiff SparseCtrl RGB supports multiple conditioning frames and motion prompts. FP16 examples exist, free T4 feasibility not yet demonstrated. AnimateDiff upstream academic-use disclaimer: research only, production/commercial use not authorized. No FaceID/face recognition. See design guide for source URLs.
- [x] Implement a fixed synthetic job contract and isolated runner, strict archive importer, local-only operator preview and per-criterion evidence review.
- [x] Exercise synthetic fixture and regression: 11 pilot tests, 68 regression tests and 16 subtests, desktop/mobile browser review form passed (synthetic only).
- [x] First actual free T4 run: CUDA/FP16 and dependency installation passed; runtime explicitly crashed after using all 12.67 GB available host RAM while loading models. No generated artifacts verified.
- [ ] One bounded retry: transfer base SDXL to GPU before loading separate encoder, avoiding simultaneous CPU offload copies. No paid fallback.
- [x] Initial V2 candidate verified at remote 4918d44b62e4c1141203a0d7701a228446bc8eaa; retry and outcome pending. No main or production deployment. Rollback: revert candidate commit (no production migration).
