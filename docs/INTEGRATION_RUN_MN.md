# MY STORY AI — Puzzle Integration Run (2026-12-07)

Branch: `puzzle-integration-20261207` from `codex/hybrid-3d-puzzle-20261206` @ 4facca2d

## Status
- Real ComfyUI / Ollama / Blender inference: **NOT RUN in this session** (sandbox has no GPU).
- Structural fixture book (13 synthetic PNGs + PDF): generated as proof of assembly path. Not real AI.
- Glue script and official workflow pointers added. No new core engine.

## Local run on RTX 3060 12GB (owner machine)
1. `git checkout puzzle-integration-20261207`
2. Install Ollama, pull `qwen3:4b`. Start ComfyUI with FLUX.2 Klein 4B (Apache-2.0) or Qwen-Image-Edit-2511 GGUF Q4.
3. Open existing `puzzle_library/story_intake.html` → export selected idea JSON.
4. `python puzzle_library/pipeline_glue.py --intake mystory_selected_story_idea.json --output /private/run1`
5. In ComfyUI load official FLUX.2 Klein or the existing `character_reference_qwen_2511.json`, inject prompt + approved synthetic refs, queue.
6. Collect 13 PNGs → use existing `print_pdf.render_print` + `flipbook.build_flipbook.build`.
7. Record VRAM (`nvidia-smi`), wall time, hashes. Only then claim real A/B or full book.

## Evidence
- `puzzle_library/pipeline_glue.py` — minimal Ollama + ComfyUI payload glue.
- Official sources: ComfyUI FLUX.2 Klein docs, Qwen-Image-Edit-2511 template, existing Node-RED + print_pdf + flipbook.

Next exact step: owner runs 3-scene A/B on local GPU and commits the real PNGs + timing log.
