"""Opt-in, local-only W12 3D candidate pipeline. Never mutates Studio orders."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
PAGES = ['cover'] + [f'page{i:02d}' for i in range(1, 13)]


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def vector(value, limit=100):
    require(isinstance(value, list) and len(value) == 3 and all(
        type(v) in (int, float) and math.isfinite(v) and abs(v) <= limit for v in value),
        'Invalid transform')
    return value


def read_glb(root, entry):
    """Only reviewed, self-contained GLB assets; declarations are not legal proof."""
    require(set(entry) == {'file', 'sha256', 'license', 'source', 'reviewed'}, 'Asset fields')
    require(entry['license'] in ('CC0-1.0', 'OWNED') and entry['reviewed'] is True
            and isinstance(entry['source'], str) and bool(entry['source'].strip()), 'Asset rights pending')
    root = Path(root).resolve()
    rel = Path(entry['file'])
    require(not rel.is_absolute() and '..' not in rel.parts, 'Asset path escape')
    p = (root / rel).resolve()
    require(p.is_relative_to(root) and p.suffix.lower() == '.glb' and p.is_file(), 'Local GLB required')
    require(20 <= p.stat().st_size <= 128 * 1024 * 1024 and sha(p) == entry['sha256'], 'Asset hash/size')
    with p.open('rb') as f:
        magic, version, length = struct.unpack('<4sII', f.read(12))
        size, kind = struct.unpack('<I4s', f.read(8))
        require(magic == b'glTF' and version == 2 and length == p.stat().st_size
                and kind == b'JSON' and 0 < size <= min(length - 20, 8 * 1024 * 1024), 'GLB header')
        doc = json.loads(f.read(size))
    require(isinstance(doc, dict) and not doc.get('extensionsRequired'), 'Unsupported GLB extensions')
    require(all('uri' not in x for k in ('buffers', 'images') for x in doc.get(k, [])), 'External asset URI')
    return p


def compile_jobs(data, root):
    import visual_continuity as vc
    require(data.get('synthetic_only') is True, 'Synthetic pilot only')
    plan = data['plan']
    require(len(plan['pages']) == 12, 'Cover plus 12 pages required')
    registry = vc.validate(data['registry'], plan)
    require(not vc.continuity_checks(registry), 'Continuity declarations failed')
    require(data['reviewed_registry_sha256'] == vc.digest(registry), 'Registry approval missing or stale')
    require(set(data['layouts']) == set(PAGES), 'All page layouts required')
    entities = {e['entity_id']: e for e in registry['entities']}
    jobs, used = [], {}
    for page in [registry['cover'], *registry['pages']]:
        pid = page['page_id']
        layout = data['layouts'][pid]
        require(set(layout) == {'camera', 'target', 'transforms'}, 'Layout fields')
        camera, target = vector(layout['camera']), vector(layout['target'])
        require(camera != target, 'Camera equals target')
        require(set(layout['transforms']) == set(page['present_ids']), 'Missing or extra entity placement')
        assets = []
        for key in page['present_ids']:
            state = page['object_states'].get(key, 'base')
            entry = data['assets'][key][state]
            identity = (key, state)
            if identity not in used:
                used[identity] = read_glb(root, entry)
            transform = layout['transforms'][key]
            require(set(transform) == {'location', 'rotation', 'scale'}, 'Transform fields')
            scale = vector(transform['scale'], 10)
            require(all(v > 0 for v in scale), 'Positive scale required')
            assets.append({'entity': key, 'kind': entities[key]['kind'], 'state': state,
                           'path': str(used[identity]), 'sha256': entry['sha256'],
                           'location': vector(transform['location']), 'rotation': vector(transform['rotation'], 360), 'scale': scale})
        jobs.append({'page': pid, 'camera': camera, 'target': target, 'assets': assets})
    return jobs


def render(data, asset_root, output, blender='blender', resolution=1800):
    from PIL import Image
    require(type(resolution) is int and 1800 <= resolution <= 2400, 'Native candidate resolution 1800-2400')
    jobs = compile_jobs(data, asset_root)
    executable = shutil.which(blender)
    if not executable:
        raise RuntimeError('BLOCKED: Blender executable unavailable')
    output = Path(output).resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = {'status': 'CANDIDATE_ONLY', 'identity': 'UNVERIFIED', 'release': False,
                'api_calls': 0, 'pages': []}
    for job in jobs:
        page = job['page']
        for asset in job['assets']:
            require(sha(asset['path']) == asset['sha256'], 'Asset changed after planning')
        job['resolution'] = resolution
        job['output'] = str(output / (page + '.png'))
        spec = output / (page + '.json')
        spec.write_text(json.dumps(job, ensure_ascii=False), encoding='utf-8')
        with (output / (page + '.log')).open('wb') as log:
            subprocess.run([executable, '--background', '--factory-startup', '--disable-autoexec',
                            '--python-exit-code', '17', '--python', str(ROOT / 'puzzle3d_blender.py'),
                            '--', str(spec)], check=True, timeout=600, stdout=log, stderr=subprocess.STDOUT)
        image = Path(job['output'])
        with Image.open(image) as im:
            require(im.format == 'PNG' and im.size == (resolution, resolution), 'Render dimensions')
            im.verify()
        manifest['pages'].append({'page': page, 'sha256': sha(image), 'visual_review': 'PENDING'})
        (output / 'candidate.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    require(len({p['sha256'] for p in manifest['pages']}) == 13, 'Duplicate candidate pages')
    import print_pdf
    from flipbook.build_flipbook import build
    pdf = output / 'candidate.pdf'
    layout = print_pdf.render_print(data['plan'], output / 'cover.png',
        [output / (p + '.png') for p in PAGES[1:]], pdf, '3D CANDIDATE')
    report = print_pdf.preflight(pdf, layout)
    require(report['preflight_pass'] and report['pages'] == 13, 'PDF preflight failed')
    html = output / 'candidate.html'
    require(build(pdf, html, label='MY STORY AI - 3D туршилт') == 13, 'Reader page count')
    manifest.update({'pdf_sha256': sha(pdf), 'html_sha256': sha(html), 'print_preflight': report})
    (output / 'candidate.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['plan', 'render'])
    p.add_argument('manifest', type=Path)
    p.add_argument('assets', type=Path)
    p.add_argument('--output', type=Path)
    p.add_argument('--blender', default='blender')
    a = p.parse_args()
    data = json.loads(a.manifest.read_text(encoding='utf-8'))
    if a.mode == 'plan':
        print(json.dumps({'status': 'PLAN_ONLY', 'jobs': compile_jobs(data, a.assets)}, ensure_ascii=False))
    else:
        require(a.output is not None, 'New output folder required')
        print(json.dumps(render(data, a.assets, a.output, a.blender), ensure_ascii=False))


if __name__ == '__main__':
    main()
