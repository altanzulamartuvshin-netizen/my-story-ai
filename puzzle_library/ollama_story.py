"""Ollama structured story generation for cover + 12 scenes.
Returns BLOCKED if Ollama is unavailable. Never returns GLUE_READY on failure.
"""
import json
import subprocess
from typing import Optional

SYSTEM_PROMPT = """You are a Mongolian children's book writer. Output ONLY valid JSON with this exact schema:
{
  "title": "string",
  "cover_prompt": "string",
  "pages": [
    {
      "page_id": "page01",
      "text_mn": "string",
      "image_prompt": "string",
      "characters": ["id1"],
      "setting": "string",
      "objects": ["string"]
    }
  ]
}
Exactly 12 pages with page_id page01..page12. Keep character IDs consistent. Mongolian Cyrillic for text_mn."""

def generate_story(idea_json: dict, model: str = "qwen3:4b") -> dict:
    """Call local Ollama. Raises SystemExit with BLOCKED status if unavailable."""
    user = json.dumps(idea_json, ensure_ascii=False)
    try:
        r = subprocess.run(
            ["ollama", "run", model, f"{SYSTEM_PROMPT}\n\nIdea:\n{user}"],
            capture_output=True, text=True, timeout=180
        )
    except FileNotFoundError:
        raise SystemExit(json.dumps({"status": "BLOCKED", "reason": "OLLAMA_NOT_INSTALLED"}))
    except subprocess.TimeoutExpired:
        raise SystemExit(json.dumps({"status": "BLOCKED", "reason": "OLLAMA_TIMEOUT"}))
    if r.returncode != 0:
        raise SystemExit(json.dumps({"status": "BLOCKED", "reason": "OLLAMA_FAILED", "stderr": r.stderr[:500]}))
    text = r.stdout.strip()
    start = text.find("{")
    end = text.rfind("}") + 1
    if start < 0 or end <= start:
        raise SystemExit(json.dumps({"status": "FAILED", "reason": "OLLAMA_NO_JSON"}))
    try:
        story = json.loads(text[start:end])
    except json.JSONDecodeError as e:
        raise SystemExit(json.dumps({"status": "FAILED", "reason": "OLLAMA_BAD_JSON", "error": str(e)}))
    if not isinstance(story.get("pages"), list) or len(story["pages"]) != 12:
        raise SystemExit(json.dumps({"status": "FAILED", "reason": "OLLAMA_WRONG_PAGE_COUNT", "got": len(story.get("pages", []))}))
    return story
