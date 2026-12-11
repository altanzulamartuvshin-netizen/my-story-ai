"""Private, offline LTX-Video renderer for the existing 13-scene pipeline.
No public demo uploads or remote generation; GPU execution is opt-in only.
"""
import argparse
import json
import os
from importlib.metadata import version
from pathlib import Path

from studio_animation import plan, run, raw, digest, MAX_FRAMES, MAX_IMAGE
from studio_media import local_file, sha256, MAX_CLIP

MODEL_ID = 'Lightricks/LTX-Video-0.9.8-13B-distilled'
REVISION = '7c64400e1861cc0d7b98d570a1926d5408ec60cd'
DIFFUSERS_VERSION = '0.35.1'
WIDTH, HEIGHT, FPS, STEPS = 1216, 704, 24, 8


def native_frames(frames):
    if type(frames) is not int or not 1 <= frames <= MAX_FRAMES:
        raise ValueError('Invalid scheduled frame count')
    return max(9, 8 * ((frames - 1 + 7) // 8) + 1)


def render_clip(generate, export, image, motion, frames, seed, output):
    image, output = Path(image), Path(output)
    local_file(image, MAX_IMAGE)
    if output.exists() or output.is_symlink():
        raise ValueError('Clip already exists; reconcile before retry')
    native = native_frames(frames)
    result = generate(image, motion, native, seed)
    if len(result) != native:
        raise ValueError('LTX returned unexpected frame count')
    # Never pad, repeat or speed up missing generated frames.
    export(result[:frames], output)
    local_file(output, MAX_CLIP)


def validate_snapshot(snapshot, receipt):
    if os.environ.get('STORY_ANIMATION_FREE_COMPUTE_CONFIRMED') != '1':
        raise ValueError('Verified private compute required')
    snapshot = Path(snapshot)
    if snapshot.is_symlink() or not snapshot.is_dir():
        raise ValueError('Local materialized model snapshot required')
    payload = raw(receipt, 65536)
    reviewed = json.loads(payload)
    index = local_file(snapshot / 'model_index.json', 65536)
    expected = dict(schema=1, model_id=MODEL_ID, revision=REVISION,
                    diffusers_version=DIFFUSERS_VERSION,
                    model_index_sha256=sha256(index), rights_reviewed=True,
                    private_compute_confirmed=True)
    if (not isinstance(reviewed, dict) or reviewed != expected
            or type(reviewed['schema']) is not int
            or reviewed['rights_reviewed'] is not True
            or reviewed['private_compute_confirmed'] is not True
            or json.loads(index.read_text()).get('_class_name') != 'LTXConditionPipeline'):
        raise ValueError('Reviewed LTX model receipt mismatch')
    # Receipt binds the model revision and operator approval, not every weight byte.
    identity = 'ltx-13b-distilled:' + REVISION + ':' + digest(payload) + ':1216x704-24fps-8steps-v1'
    return snapshot.resolve(), identity


def check_runtime():
    # Set before importing the model libraries. A server egress policy is still required.
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
    if version('diffusers') != DIFFUSERS_VERSION:
        raise ValueError('Unreviewed Diffusers version')
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('Compatible private CUDA GPU required')
    return torch


def load_renderer(snapshot):
    torch = check_runtime()
    from diffusers import LTXConditionPipeline
    from diffusers.utils import export_to_video
    from PIL import Image, ImageOps

    # https://huggingface.co/docs/diffusers/v0.35.1/en/api/pipelines/ltx_video
    # Explicit local pipeline; never download a missing component or execute remote code.
    pipe = LTXConditionPipeline.from_pretrained(str(snapshot), torch_dtype=torch.bfloat16,
                                                local_files_only=True, use_safetensors=True)
    pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()
    pipe.set_progress_bar_config(disable=True)

    def generate(image, motion, frames, seed):
        with Image.open(image) as source:
            reference = ImageOps.pad(source.convert('RGB'), (WIDTH, HEIGHT), color=(0, 0, 0))
        with torch.inference_mode():
            return pipe(image=reference, prompt=motion, height=HEIGHT, width=WIDTH,
                        num_frames=frames, frame_rate=FPS, num_inference_steps=STEPS,
                        guidance_scale=1.0, generator=torch.Generator(device='cpu').manual_seed(seed)).frames[0]

    def export(frames, output):
        export_to_video(frames, str(output), fps=FPS)

    return lambda *args: render_clip(generate, export, *args)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('book', 'source', 'manifest', 'job'):
        p.add_argument(name, type=Path)
    p.add_argument('--execute', action='store_true')
    p.add_argument('--snapshot', type=Path)
    p.add_argument('--receipt', type=Path)
    a = p.parse_args()
    manifest = json.loads(raw(a.manifest, 65536))
    rows = plan(a.book, a.source, manifest)
    if not a.execute:
        print(json.dumps(dict(mode='PLAN_ONLY', release_allowed=False, scenes=[
            dict(page=r['page'], required_frames=r['required_frames'], ltx_frames=native_frames(r['generate_frames'])) for r in rows])))
        return
    if manifest['mode'] != 'OPERATOR_PREVIEW_ONLY' or not a.snapshot or not a.receipt:
        raise SystemExit('Private approved preview and pinned local LTX snapshot required')
    snapshot, identity = validate_snapshot(a.snapshot, a.receipt)
    print(json.dumps(run(a.book, a.source, manifest, a.job, load_renderer(snapshot), identity)))


if __name__ == '__main__': main()
