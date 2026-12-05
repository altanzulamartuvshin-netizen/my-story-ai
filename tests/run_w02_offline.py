"""Run selected pytest checks with non-loopback Python networking forbidden.

Usage: python tests/run_w02_offline.py OUTPUT.json [pytest arguments...]
Only model mocks and synthetic local fixtures are permitted. No credentials read.
"""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
os.environ['STORY_ENABLE_AI'] = '0'
denied = []


def audit(event, args):
    if event == 'socket.getaddrinfo':
        host = args[0]
    elif event in ('socket.connect', 'socket.sendto'):
        address = args[1]
        host = address[0] if isinstance(address, tuple) else address
    else:
        return
    if host not in ('127.0.0.1', 'localhost', '::1', b'127.0.0.1', b'localhost', b'::1'):
        denied.append({'event': event, 'host': str(host)})
        raise AssertionError('W02 offline test forbids external networking')


sys.addaudithook(audit)
import pytest


if __name__ == '__main__':
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    result = int(pytest.main(sys.argv[2:] or ['-q', 'tests/test_scene_contract.py']))
    report = {'pytest_exit': result, 'external_network_allowed': 0,
              'external_network_attempts_blocked': denied, 'live_inference_transmissions': 0}
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    raise SystemExit(result or bool(denied))
