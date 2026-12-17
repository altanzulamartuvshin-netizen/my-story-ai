"""Read-only loopback readiness checks; no model pulls or generation."""
import argparse
import json
import re
from . import local_studio_runtime as rt


def choices(spec):
    if not isinstance(spec, list) or not spec:
        raise rt.LocalBlocked('Unsupported runtime input schema')
    if isinstance(spec[0], list):
        return spec[0]
    if spec[0] == 'COMBO' and len(spec) > 1 and isinstance(spec[1], dict):
        return spec[1].get('options')
    return None


def validate_graph(entry, count, info):
    _, _, save, refs = rt.graph_slots(entry, count)
    graph = entry['graph']
    for key, node in graph.items():
        kind = node['class_type']
        schema = info.get(kind)
        if not isinstance(schema, dict) or not isinstance(schema.get('input'), dict):
            raise rt.LocalBlocked('Runtime node missing: '+kind)
        required = schema['input'].get('required', {})
        optional = schema['input'].get('optional', {})
        if not isinstance(required, dict) or not isinstance(optional, dict):
            raise rt.LocalBlocked('Unsupported runtime node schema: '+kind)
        fields = required | optional
        inputs = node['inputs']
        if not set(required) <= set(inputs) or not set(inputs) <= set(fields):
            raise rt.LocalBlocked('Runtime input schema mismatch: '+kind)
        if key == save and schema.get('output_node') is not True:
            raise rt.LocalBlocked('Runtime output node mismatch')
        for field, value in inputs.items():
            spec = fields[field]
            allowed = choices(spec)
            if key in refs and field == 'image':
                if not isinstance(value, str):
                    raise rt.LocalBlocked('Reference must be a replaceable filename')
                # The operator sample is replaced by a newly uploaded reference.
                continue
            if isinstance(value, list):
                source = info.get(graph[value[0]]['class_type'], {})
                outputs = source.get('output')
                if not isinstance(outputs, list) or value[1] >= len(outputs):
                    raise rt.LocalBlocked('Runtime output slot mismatch: '+kind)
                continue
            if allowed is not None and value not in allowed:
                raise rt.LocalBlocked('Runtime option or model unavailable: '+kind+'.'+field)
            expected = spec[0]
            if isinstance(expected, str):
                valid = {'INT': type(value) is int, 'FLOAT': type(value) in (int, float),
                         'BOOLEAN': type(value) is bool, 'STRING': isinstance(value, str)}
                if expected in valid and not valid[expected]:
                    raise rt.LocalBlocked('Runtime literal type mismatch: '+kind+'.'+field)
        if kind in rt.MODEL_FIELDS:
            field, model = rt.MODEL_FIELDS[kind]
            allowed = choices(fields[field])
            if not isinstance(allowed, list) or model not in allowed:
                raise rt.LocalBlocked('Installed model not confirmed: '+kind)


def check_image(s, entry, count):
    info = rt.response_json(rt.request(s, 'GET', rt.COMFY, '/object_info', timeout=15))
    validate_graph(entry, count, info)


def check_text(model=rt.TEXT_MODEL):
    with rt.session() as s:
        data = rt.response_json(rt.request(s, 'GET', rt.OLLAMA, '/api/tags', timeout=15))
    matches = [m for m in data.get('models', []) if isinstance(m, dict) and m.get('name') == model] if isinstance(data.get('models'), list) else []
    if len(matches) != 1 or matches[0].get('remote_model') or matches[0].get('remote_host') or not isinstance(matches[0].get('digest'), str) or not re.fullmatch(r'(?:sha256:)?[a-f0-9]{64}', matches[0]['digest']):
        raise rt.LocalBlocked('Required Ollama model not installed or digest unavailable')
    return matches[0]['digest']


def inspect(manifest):
    sha, graphs = rt.load_manifest(manifest)
    with rt.session() as s:
        info = rt.response_json(rt.request(s, 'GET', rt.COMFY, '/object_info', timeout=15))
        for count in (1, 2):
            validate_graph(graphs[str(count)], count, info)
    return {'status': 'CONFIGURATION_PROBE_PASS', 'manifest_sha256': sha,
            'ollama_installed_digest': check_text(), 'generation_calls': 0,
            'inference': 'NOT_RUN', 'quality': 'NOT_RUN'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', required=True)
    try:
        print(json.dumps(inspect(p.parse_args().manifest), indent=2))
    except (rt.LocalBlocked, ValueError, OSError, TypeError, KeyError):
        print(json.dumps({'status': 'BLOCKED', 'generation_calls': 0,
                          'reason': 'Missing service, model or valid API manifest'}))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
