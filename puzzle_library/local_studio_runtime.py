"""Opt-in localhost-only transport for the existing Studio approval/receipt pipeline.
No model download, provider fallback, graph conversion or standalone rendering.
The operator supplies separately exported, reviewed API graphs (one and two refs).
"""
import copy
import hashlib
import io
import json
import re
import time
import uuid
from pathlib import Path

import requests
from PIL import Image

COMFY = 'http://127.0.0.1:8188'
OLLAMA = 'http://127.0.0.1:11434'
TEXT_MODEL = 'qwen3:4b'
SOURCE_BLOB = 'cc441da343a78c45f2fc7708228ba6e61032766a'
MODEL_FIELDS = {'UNETLoader': ('unet_name', 'flux-2-klein-4b-fp8.safetensors'),
                'CLIPLoader': ('clip_name', 'qwen_3_4b.safetensors'),
                'VAELoader': ('vae_name', 'flux2-vae.safetensors')}
ALLOWED = set(MODEL_FIELDS) | set('SaveImage LoadImage KSamplerSelect EmptyFlux2LatentImage ImageScaleToTotalPixels Flux2Scheduler CLIPTextEncode ConditioningZeroOut ReferenceLatent GetImageSize VAEEncode SamplerCustomAdvanced VAEDecode RandomNoise CFGGuider'.split())
LIMIT = 25 * 1024 * 1024


class LocalBlocked(RuntimeError):
    pass


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def graph_slots(entry, count):
    if not isinstance(entry, dict) or set(entry) != {'graph', 'reference_order'}:
        raise ValueError('API graph entry required')
    graph, refs = entry['graph'], entry['reference_order']
    if not isinstance(graph, dict) or not graph or len(graph) > 100:
        raise ValueError('API graph required')
    by_type = {}
    for key, node in graph.items():
        if not isinstance(key, str) or not key or not isinstance(node, dict) or node.get('class_type') not in ALLOWED or not isinstance(node.get('inputs'), dict):
            raise ValueError('Unreviewed or editor-format graph node')
        by_type.setdefault(node['class_type'], []).append(key)
        for value in node['inputs'].values():
            if isinstance(value, str) and value.strip().upper().startswith(('PLACEHOLDER', 'TODO_', '_EXAMPLE_')):
                raise ValueError('Unresolved graph binding')
            if isinstance(value, list):
                if len(value) != 2 or not isinstance(value[0], str) or value[0] not in graph or type(value[1]) is not int or value[1] < 0:
                    raise ValueError('Invalid graph edge')
            elif type(value) not in (str, int, float, bool):
                raise ValueError('Unsupported graph input')
    def only(kind, field):
        ids = by_type.get(kind, [])
        if len(ids) != 1 or field not in graph[ids[0]]['inputs']:
            raise ValueError('Exactly one explicit '+kind+' binding required')
        return ids[0]
    for kind, (field, value) in MODEL_FIELDS.items():
        if graph[only(kind, field)]['inputs'][field] != value:
            raise ValueError('Unexpected model filename')
    if graph[only('CLIPLoader', 'type')]['inputs']['type'] != 'flux2':
        raise ValueError('Unexpected text encoder type')
    if not isinstance(refs, list) or any(not isinstance(x, str) for x in refs) or len(refs) != count or len(set(refs)) != count or set(refs) != set(by_type.get('LoadImage', [])) or any('image' not in graph[r]['inputs'] for r in refs):
        raise ValueError('Explicit ordered reference binding required')
    text = only('CLIPTextEncode', 'text')
    seed = only('RandomNoise', 'noise_seed')
    save = only('SaveImage', 'filename_prefix')
    visited, visiting = set(), set()
    def walk(key):
        if key in visiting:
            raise ValueError('Graph cycle')
        if key in visited:
            return
        visiting.add(key)
        for value in graph[key]['inputs'].values():
            if isinstance(value, list):
                walk(value[0])
        visiting.remove(key)
        visited.add(key)
    walk(save)
    if visited != set(graph):
        raise ValueError('Graph must contain one connected output branch')
    return text, seed, save, refs


def load_manifest(path):
    p = Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file() or p.stat().st_size > 2_000_000:
        raise ValueError('Trusted local API manifest required')
    raw = p.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {'version', 'source_blob', 'graphs'} or data['version'] != 1 or data['source_blob'] != SOURCE_BLOB or not isinstance(data['graphs'], dict) or set(data['graphs']) != {'1', '2'}:
        raise ValueError('Reviewed one/two-reference manifest required')
    for n in (1, 2):
        graph_slots(data['graphs'][str(n)], n)
    return digest(raw), data['graphs']


def identity(path):
    sha, _ = load_manifest(path)
    return 'black-forest-labs/FLUX.2-klein-4B-FP8/ComfyUI@'+sha


def session():
    s = requests.Session()
    s.trust_env = False
    return s


def request(s, method, base, path, timeout=30, **kw):
    try:
        r = s.request(method, base+path, timeout=timeout, allow_redirects=False, **kw)
        if r.status_code != 200 or len(r.content) > LIMIT:
            raise LocalBlocked('Local service refused or response exceeds limit')
        return r
    except requests.RequestException:
        raise LocalBlocked('Local service unavailable or outcome unknown; no retry') from None


def response_json(r):
    try:
        result = r.json()
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except ValueError:
        raise LocalBlocked('Invalid local service response') from None


def png(raw):
    if not 0 < len(raw) <= LIMIT:
        raise ValueError('Invalid image size')
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != 'PNG' or getattr(im, 'n_frames', 1) != 1 or min(im.size) < 64 or im.width*im.height > 18_000_000:
            raise ValueError('Expected a bounded single-frame PNG')
        im.verify()
    return raw


class LocalComfyProvider:
    def __init__(self, path, reserve, expected_identity):
        self.path, self.reserve, self.expected_identity = path, reserve, expected_identity
        self.last_request_meta = None

    def generate(self, prompt):
        raise LocalBlocked('Reference-free generation not enrolled')

    def edit(self, references, prompt):
        self.last_request_meta = None
        sha, graphs = load_manifest(self.path)
        if self.expected_identity != 'black-forest-labs/FLUX.2-klein-4B-FP8/ComfyUI@'+sha:
            raise LocalBlocked('Operator manifest changed; existing order remains locked')
        if len(references) not in (1, 2) or not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 30000:
            raise LocalBlocked('Reference count or prompt unsupported')
        entry = graphs[str(len(references))]
        text, seed, save, slots = graph_slots(entry, len(references))
        graph = copy.deepcopy(entry['graph'])
        refs = []
        for ref in references:
            p = Path(ref)
            if p.is_symlink() or not p.is_file() or p.stat().st_size > LIMIT:
                raise LocalBlocked('Missing or invalid approved reference')
            refs.append(png(p.read_bytes()))
        run = 'msai_'+uuid.uuid4().hex
        graph[text]['inputs']['text'] = prompt
        graph[seed]['inputs']['noise_seed'] = int(digest(prompt.encode())[:12], 16)
        graph[save]['inputs']['filename_prefix'] = run
        self.last_request_meta = {'manifest_sha256': sha, 'wire_reference_sha256': [digest(x) for x in refs], 'usage': None, 'local_only': True}
        from .local_runtime_preflight import check_image
        with session() as s:
            check_image(s, entry, len(references))
            self.reserve('image')
            for i, (slot, raw) in enumerate(zip(slots, refs)):
                name = f'{run}_{i}.png'
                result = response_json(request(s, 'POST', COMFY, '/upload/image', files={'image': (name, raw, 'image/png')}, data={'type': 'input', 'overwrite': 'false'}))
                if result.get('name') != name or result.get('subfolder') != '' or result.get('type') != 'input':
                    raise LocalBlocked('Reference upload identity mismatch')
                graph[slot]['inputs']['image'] = name
            queued = response_json(request(s, 'POST', COMFY, '/prompt', json={'prompt': graph, 'client_id': run}))
            pid = queued.get('prompt_id')
            if not isinstance(pid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', pid) or queued.get('node_errors'):
                raise LocalBlocked('Graph rejected')
            self.last_request_meta['prompt_id'] = pid
            deadline = time.monotonic()+600
            while time.monotonic() < deadline:
                result = response_json(request(s, 'GET', COMFY, '/history/'+pid)).get(pid)
                if result:
                    status = result.get('status', {})
                    if status.get('status_str') != 'success' or status.get('completed') is not True:
                        raise LocalBlocked('Image generation did not complete successfully')
                    images = result.get('outputs', {}).get(save, {}).get('images', [])
                    if len(images) != 1:
                        raise LocalBlocked('Expected exactly one output image')
                    img = images[0]
                    name = img.get('filename', '')
                    if not re.fullmatch(run+r'_[0-9]+_?\.png', name) or img.get('subfolder') != '' or img.get('type') != 'output':
                        raise LocalBlocked('Output identity mismatch')
                    return png(request(s, 'GET', COMFY, '/view', params=img).content)
                time.sleep(1)
        raise LocalBlocked('Local image generation timed out; no retry')


def ollama_chat(messages, schema, *, model=TEXT_MODEL, num_ctx=None):
    if not isinstance(model, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}:[a-zA-Z0-9_.-]{1,80}', model) or any(x in model.casefold() for x in ('cloud', 'remote')):
        raise LocalBlocked('Explicit local model tag required')
    payload = {'model': model, 'messages': messages, 'format': schema,
               'stream': False, 'think': False, 'options': {'temperature': 0.4, 'num_predict': 9000, 'repeat_penalty': 1.1}}
    if num_ctx is not None:
        if type(num_ctx) is not int or not 16384 <= num_ctx <= 32768:
            raise LocalBlocked('Invalid bounded local context')
        payload['options']['num_ctx']=num_ctx
    with session() as s:
        result = response_json(request(s, 'POST', OLLAMA, '/api/chat', timeout=600, json=payload))
    if result.get('model') != model or result.get('done') is not True or result.get('done_reason') != 'stop':
        raise LocalBlocked('Local story response incomplete or wrong model')
    if num_ctx is not None:
        # Explicit context request plus server token counts. Fail near the
        # configured ceiling rather than accept a potentially clipped response.
        # These counts are not proof of semantic coverage or server configuration.
        prompt_count,output_count=result.get('prompt_eval_count'),result.get('eval_count')
        if (type(prompt_count) is not int or type(output_count) is not int
                or not 0<prompt_count<=num_ctx-payload['options']['num_predict']
                or not 0<output_count<=payload['options']['num_predict']
                or prompt_count+output_count>=num_ctx):
            raise LocalBlocked('Local story context or output token budget not verified')
    try:
        message = result['message']
        if message.get('role') != 'assistant' or message.get('tool_calls') or not isinstance(message.get('content'), str):
            raise ValueError()
        return json.loads(message['content'])
    except (KeyError, AttributeError, TypeError, ValueError):
        raise LocalBlocked('Local story is not structured JSON') from None
