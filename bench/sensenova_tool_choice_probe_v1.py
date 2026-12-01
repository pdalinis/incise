"""Read-only backend capability probe; never dispatch the generated tools."""
import hashlib
import json
from pathlib import Path
import time
import urllib.request
from sensenova_deadline_v1 import remaining, read_response

ROOT = Path(__file__).resolve().parents[1]


def main():
    plan_path = ROOT / 'bench/sensenova_tool_choice_probe_v1_20261201_plan.json'
    plan = json.loads(plan_path.read_text())
    for name, digest in plan['source_sha256'].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    pool = ROOT / plan['results']
    assert not pool.exists()
    pool.mkdir()
    (pool / 'plan.json').write_bytes(plan_path.read_bytes())
    source = json.loads((ROOT / plan['payload']).read_text())
    for mode in plan['modes']:
        assert time.time() < plan['deadline_unix']
        assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1') + '/slots')))
        payload = dict(source)
        if mode == 'auto':
            payload.pop('tool_choice', None)
        elif mode == 'none':
            payload['tool_choice'] = 'none'
        deadline = min(plan['deadline_unix'], time.time() + 120)
        request = urllib.request.Request(plan['endpoint'] + '/chat/completions', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=remaining(deadline)) as response:
            body = read_response(response, deadline).decode()
            status = response.status
        calls, content, finish = {}, '', None
        for line in body.splitlines():
            if not line.startswith('data: {'):
                continue
            event = json.loads(line[6:])
            for choice in event.get('choices', []):
                finish = choice.get('finish_reason') or finish
                delta = choice.get('delta', {})
                content += delta.get('content') or ''
                for call in delta.get('tool_calls', []):
                    function = call.get('function', {})
                    record = calls.setdefault(call.get('index', 0), {'name': '', 'arguments': ''})
                    for key in record:
                        record[key] += function.get(key) or ''
        record = {'mode': mode, 'status': status, 'payload': payload, 'body': body, 'calls': list(calls.values()), 'content': content, 'finish_reason': finish, 'tools_dispatched': 0}
        (pool / (mode + '.json')).write_text(json.dumps(record, indent=2) + '\n')
        print(mode, json.dumps({'calls': record['calls'], 'content': content, 'finish_reason': finish}), flush=True)


if __name__ == '__main__':
    main()
