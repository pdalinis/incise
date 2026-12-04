"""Transport-only cache diagnostic; never dispatch returned tool calls."""
import copy
import hashlib
import json
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan_path = ROOT / 'bench/sensenova_hermes_cache_probe_v2_20261201_plan.json'
    plan = json.loads(plan_path.read_text())
    assert sha(Path(__file__)) == plan['script_sha256']
    source = ROOT / plan['source_requests']
    assert sha(source) == plan['source_requests_sha256']
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    assert len(rows) == 2
    before, after = [row['payload'] for row in rows]
    assert before['tools'][:-1] == after['tools']
    assert before['tools'][-1]['function']['name'] == 'section_append_target'
    pool = ROOT / plan['results']
    assert not pool.exists(), 'Never overwrite a diagnostic pool'
    pool.mkdir()
    (pool / 'plan.json').write_bytes(plan_path.read_bytes())
    measurements = []
    for arm in plan['order']:
        for phase in ('before', 'after'):
            assert time.time() < plan['deadline_unix']
            slots = json.load(urllib.request.urlopen(plan['endpoint'] + '/slots', timeout=10))
            assert all(not slot['is_processing'] for slot in slots), 'Another inference is active'
            payload = copy.deepcopy(before if phase == 'before' else after)
            if arm == 'stable' and phase == 'after':
                payload['tools'] = copy.deepcopy(before['tools'])
            assert payload['max_tokens'] == 4096 and payload['seed'] == 809
            payload = json.loads(json.dumps(payload).replace(plan['source_work_prefix'], plan['namespaces'][arm]))
            body = json.dumps(payload).encode()
            request = urllib.request.Request(plan['endpoint'] + '/v1/chat/completions',
                data=body, headers={'Content-Type': 'application/json'})
            started = time.monotonic()
            with urllib.request.urlopen(request, timeout=660) as response:
                output = response.read().decode()
                status = response.status
            blocks = []
            for line in output.splitlines():
                if not line.startswith('data:'):
                    continue
                try:
                    blocks.append(json.loads(line[5:].strip()))
                except ValueError:
                    pass
            if not blocks:
                blocks = [json.loads(output)]
            usage = next((block['usage'] for block in reversed(blocks) if block.get('usage')), {})
            timings = next((block['timings'] for block in reversed(blocks) if block.get('timings')), {})
            record = {'arm': arm, 'phase': phase, 'status': status,
                'elapsed_s': time.monotonic() - started, 'payload': payload,
                'payload_sha256': hashlib.sha256(body).hexdigest(), 'response': output,
                'usage': usage, 'timings': timings, 'tool_calls_executed': 0}
            with (pool / 'raw.jsonl').open('a') as file:
                file.write(json.dumps(record) + '\n')
            small = {key: record[key] for key in ('arm', 'phase', 'elapsed_s', 'usage', 'timings', 'tool_calls_executed')}
            measurements.append(small)
            print(json.dumps(small), flush=True)
    closed = measurements[1]['timings']
    stable = measurements[3]['timings']
    control_valid = closed.get('cache_n', 1000000000) < .7 * measurements[1]['usage'].get('prompt_tokens', 0)
    result = {'control_valid': control_valid, 'scope': 'Read-only transport mechanism diagnostic, fixed order, no native file execution or model-accuracy qualification.',
        'measurements': measurements,
        'mechanism_signal': bool(control_valid and closed.get('prompt_ms', 0) > 0
            and stable.get('cache_n', 0) >= .7 * measurements[2]['usage'].get('prompt_tokens', 1000000000)
            and stable.get('prompt_ms', float('inf')) < .6 * closed['prompt_ms'])}
    (pool / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
