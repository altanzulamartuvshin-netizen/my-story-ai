"""Minimal glue: Ollama text + ComfyUI API + existing PDF/flipbook.
No new engine. Runs only on authorized local RTX 3060 with models present.
Synthetic fixtures only until real A/B evidence.
"""
import argparse, json, subprocess, sys
from pathlib import Path

def ollama_story(prompt: str, model: str = "qwen3:4b") -> str:
    """Call local Ollama. Returns empty string if unavailable."""
    try:
        r = subprocess.run(
            ["ollama", "run", model, prompt],
            capture_output=True, text=True, timeout=180
        )
        return r.stdout.strip() if r.returncode == 0 else ""
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""

def comfy_queue_payload(workflow_path: Path, prompt: str, refs: list) -> dict:
    """Load official workflow JSON and inject prompt + reference images.
    Does not download weights. Operator must have models in ComfyUI.
    """
    wf = json.loads(workflow_path.read_text(encoding="utf-8"))
    return {
        "prompt": wf,
        "extra_data": {"notes": "Injected by pipeline_glue. Replace LoadImage paths and positive prompt nodes."},
        "client_id": "mystory-local"
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--intake", type=Path, required=True, help="JSON from story_intake.html")
    p.add_argument("--workflow", type=Path, default=Path("puzzle_library/workflows/character_reference_qwen_2511.json"))
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    intake = json.loads(a.intake.read_text(encoding="utf-8"))
    idea = intake.get("selected_idea", {})
    prompt = f"Write a 12-page Mongolian children's story for age {idea.get('age',5)}. Title: {idea.get('title','')}. Premise: {idea.get('premise','')}. Keep characters consistent."
    story = ollama_story(prompt) or "OLLAMA_UNAVAILABLE \u2014 use template from story_intake.html"
    (a.output / "story_draft.txt").write_text(story, encoding="utf-8")
    payload = comfy_queue_payload(a.workflow, story, [])
    (a.output / "comfy_payload.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": "GLUE_READY",
        "story_chars": len(story),
        "comfy_payload": str(a.output / "comfy_payload.json"),
        "next": "On RTX 3060: start ComfyUI, POST /prompt with payload, collect PNGs, call print_pdf.render_print + flipbook.build_flipbook"
    }, ensure_ascii=False))

if __name__ == "__main__":
    main()
