"""Full pipeline glue: intake -> Ollama -> (approval gates) -> ComfyUI -> PDF -> Flipbook.
Reuses existing print_pdf.render_print / preflight and flipbook.build_flipbook.build.
No new core engine. Synthetic only. GPU parts BLOCKED when unavailable.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from comfy_client import ComfyBlocked, run_and_collect, inject_prompt_and_refs
from ollama_story import generate_story

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--intake", type=Path, required=True)
    p.add_argument("--api-workflow", type=Path, required=True, help="API-format workflow (File->Export API)")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--server", default="127.0.0.1:8188")
    p.add_argument("--skip-comfy", action="store_true", help="CPU-only mode; leave images BLOCKED")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    intake = json.loads(a.intake.read_text(encoding="utf-8"))
    try:
        story = generate_story(intake.get("selected_idea", intake))
    except SystemExit as e:
        print(e.code)
        sys.exit(1)
    (a.output / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    if not a.skip_comfy:
        try:
            api_wf = json.loads(a.api_workflow.read_text(encoding="utf-8"))
            pages = []
            for page in story["pages"]:
                imgs = run_and_collect(api_wf, page["image_prompt"], [], a.server)
                if not imgs:
                    raise ComfyBlocked("NO_IMAGES")
                out_png = a.output / f"{page['page_id']}.png"
                out_png.write_bytes(imgs[0])
                pages.append(out_png)
            cover_imgs = run_and_collect(api_wf, story.get("cover_prompt", story["title"]), [], a.server)
            cover = a.output / "cover.png"
            cover.write_bytes(cover_imgs[0])
        except ComfyBlocked as e:
            (a.output / "comfy_status.json").write_text(json.dumps({"status": "BLOCKED", "reason": str(e)}), encoding="utf-8")
            print(json.dumps({"status": "BLOCKED", "stage": "COMFYUI", "reason": str(e)}))
            sys.exit(2)
    else:
        (a.output / "comfy_status.json").write_text(json.dumps({"status": "BLOCKED", "reason": "SKIP_COMFY_CPU_ONLY"}), encoding="utf-8")
    images = sorted(a.output.glob("page*.png"))
    cover = a.output / "cover.png"
    if cover.exists() and len(images) == 12:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import print_pdf
        from flipbook.build_flipbook import build as build_flipbook
        plan = {"title": story["title"], "pages": [{"text": pg["text_mn"]} for pg in story["pages"]]}
        pdf = a.output / "book.pdf"
        layout = print_pdf.render_print(plan, cover, images, pdf, "SYNTHETIC_PIPELINE")
        report = print_pdf.preflight(pdf, layout)
        html = a.output / "book.html"
        build_flipbook(pdf, html)
        result = {"status": "PDF_OK" if report.get("preflight_pass") else "PDF_PARTIAL", "preflight": report}
    else:
        result = {"status": "BLOCKED", "stage": "IMAGES_MISSING", "note": "GPU required for real images"}
    (a.output / "CHECKPOINT.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))

if __name__ == "__main__":
    main()
