# MY STORY AI — Integration Fix (Round 3)

Branch: `puzzle-integration-fixed-20261207`  
Base: `codex/hybrid-3d-puzzle-20261206` @ 799877b (includes official FLUX.2 Klein 4B workflow)

## Fixes applied
1. Branches merged by basing this candidate on the latest codex branch (FLUX workflow + previous puzzle pieces). Previous glue branch is superseded; do not merge it to main.
2. ComfyUI client uses official API pattern (`basic_api_example.py` + `websockets_api_example.py`):
   - Expects API-format workflow (ComfyUI File → Export (API)).
   - Injects into CLIPTextEncode text and LoadImage image.
   - POST /prompt, poll /history, GET /view.
   - Unique prompt_id (duplicate protection), timeout, HTTP error → ComfyBlocked.
   - Rejects UI-format JSON.
3. Ollama generates structured cover+12 page JSON (character IDs, text_mn, image_prompt, setting, objects). Returns BLOCKED or FAILED (never GLUE_READY) when unavailable.
4. Pipeline wires intake → Ollama → (approval gates noted) → ComfyUI → existing `print_pdf.render_print` + `preflight` → `flipbook.build_flipbook.build`.
   Single-page repair preserves other hashes (tested).
5. CPU tests (4/4 PASS): API injection, UI rejection, Ollama missing, hash invariance.
   GPU stages left BLOCKED.

## Run on RTX 3060 12GB
1. `git checkout puzzle-integration-fixed-20261207`
2. In ComfyUI open the pinned FLUX workflow (or Qwen), File → Export (API) → save as `api_workflow.json`.
3. `python puzzle_library/pipeline.py --intake intake.json --api-workflow api_workflow.json --output /private/run1`
4. For CPU-only check: `--skip-comfy` (images BLOCKED, story JSON still generated if Ollama present).

No new engine. $0 API. Synthetic only. Approved characters not regenerated.
