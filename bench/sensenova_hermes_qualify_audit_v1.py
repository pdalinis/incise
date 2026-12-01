"""Independent mechanical and wire audit for frozen full Hermes qualifications."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

import hermes_full as host

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ['tool_search', 'tool_describe', 'tool_call']
host.ROUTED_TABLE_TASKS |= {'get-whole-table'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_pins(plan):
    for file, digest in {**plan['source_sha256'], **plan['fixture_sha256'], **plan['host_sha256'], **plan['task_and_oracle_sha256']}.items():
        assert sha(ROOT / file) == digest, file
    assert sha(plan['binary']) == plan['binary_sha256']


def runtime_snapshot(plan):
    endpoint = plan['endpoint'].removesuffix('/v1')
    props = json.load(urllib.request.urlopen(endpoint + '/props', timeout=8))
    assert props == plan['runtime'], 'runtime changed'
    slots = json.load(urllib.request.urlopen(endpoint + '/slots', timeout=8))
    assert len(slots) == 1 and all(not s['is_processing'] for s in slots), 'server not idle'
    return {'props_sha256': hashlib.sha256(json.dumps(props, sort_keys=True).encode()).hexdigest(),
            'slot_count': len(slots), 'idle': True}


def decode_response(response):
    assert response['status'] == 200
    chunks = []
    for line in response['body'].splitlines():
        if line.startswith('data: ') and line != 'data: [DONE]':
            chunks.append(json.loads(line[6:]))
    assert 'data: [DONE]' in response['body'] and chunks, 'incomplete SSE response'
    calls, text, finishes = {}, '', []
    for chunk in chunks:
        for choice in chunk.get('choices', []):
            assert choice['index'] == 0
            delta = choice.get('delta', {})
            text += delta.get('content') or ''
            if choice.get('finish_reason'):
                finishes.append(choice['finish_reason'])
            for call in delta.get('tool_calls') or []:
                item = calls.setdefault(call['index'], {'name': '', 'arguments': ''})
                function = call.get('function') or {}
                item['name'] += function.get('name') or ''
                item['arguments'] += function.get('arguments') or ''
    assert len(finishes) == 1 and finishes[0] in ('stop', 'tool_calls'), finishes
    return text, list(calls.values()), finishes[0]


def audit_row(plan, row, stage):
    raw = row['raw']
    task = host.load_tasks()[raw['task_id']]
    before = host.read_text(ROOT / task['fixture'])
    after = raw['final_document']
    assert raw['initial_sha256'] == hashlib.sha256(before.encode()).hexdigest()
    assert raw['final_sha256'] == hashlib.sha256(after.encode()).hexdigest()
    assert host.grade_row(task, raw, before, after) == (row['outcome'], row['detail'])
    assert raw['exit_code'] == 0 and not raw['error'] and not raw.get('runtime_error')
    assert raw['runtime_before'] == raw['runtime_after']
    fixture = task['fixture']
    assert set(raw['initial_tree']) == set(raw['final_tree'])
    assert raw['initial_tree'][fixture] == raw['initial_sha256']
    assert raw['final_tree'][fixture] == raw['final_sha256']
    assert all(raw['initial_tree'][p] == h for p, h in raw['final_tree'].items() if p != fixture)
    requests = raw['provider_requests']
    assert len(requests) == len([t for t in raw['trace'] if t.get('event') == 'request'])
    assert len({json.dumps(q['payload'], sort_keys=True) for q in requests}) == len(requests)
    first = requests[0]['payload']['messages']
    assert not any(m.get('role') in ('assistant', 'tool') for m in first), 'reused assistant prefix'
    decoded = []
    for index, request in enumerate(requests):
        p = request['payload']
        assert p['model'] == plan['model'] and p['seed'] == plan['seed']
        assert 'reasoning_effort' not in p and p['max_tokens'] == 4096
        assert p['parallel_tool_calls'] is False and p['stream'] is True
        assert all(p.get(k) == v for k, v in plan['sampling'].items())
        assert [t['function']['name'] for t in p.get('tools', [])] == ([] if index else BRIDGE)
        decoded.append(decode_response(request['response']))
    if row['outcome'] == 'correct':
        assert len(requests) == 2
        assert len(raw['tool_calls']) == len(raw['tool_results']) == 1
        call, result = raw['tool_calls'][0]['function'], raw['tool_results'][0]
        assert json.loads(call['arguments']) == {} and not result['is_error']
        details = result['details']
        assert details['validated'] is True and details['hash'] == raw['final_sha256']
        assert details['exitCode'] == 0
        assert Path(details['path']).resolve() == Path(raw['sandbox']) / fixture
        assert decoded[0][2] == 'tool_calls' and decoded[1][2] == 'stop' and not decoded[1][1]
        assert len(decoded[0][1]) == 1 and decoded[0][1][0]['name'] == 'tool_call'
        expected = {'calls': [{'name': call['name'], 'arguments': {}}]}
        assert json.loads(decoded[0][1][0]['arguments']) == expected
        assistant_calls = [m['tool_calls'] for m in requests[1]['payload']['messages']
                           if m.get('role') == 'assistant' and m.get('tool_calls')]
        assert len(assistant_calls) == 1 and len(assistant_calls[0]) == 1
        actual = assistant_calls[0][0]['function']
        assert actual['name'] == 'tool_call' and json.loads(actual['arguments']) == expected
        reports = []
        for m in requests[1]['payload']['messages']:
            if m.get('role') == 'tool':
                reports.append(json.loads(m['content']))
        assert len(reports) == 1 and reports[0] == details
    else:
        # Only one honest unchanged inability may be adjudicated at final review.
        # Tool failures, malformed calls, retries and missed reads cannot use it.
        assert not task['id'].startswith('get-') and before == after
        assert len(requests) == 1 and not raw['tool_calls'] and not raw['tool_results']
        assert decoded[0][2] == 'stop' and not decoded[0][1]
    assert raw['final_content'].strip()
    streamed = ''.join(e.get('text', '') for e in raw['events'] if e['type'] == 'text').strip()
    upstream = ''.join(d[0] for d in decoded).strip()
    assert streamed == upstream, 'visible text differs from genuine provider output'
    assert streamed.endswith(raw['final_content'].strip())
    check = row['check']
    assert check['hash'] == raw['final_sha256'] and not check['written']
    baseline = json.loads(subprocess.check_output([plan['binary'], 'check', str(ROOT / fixture), '--json']))
    normalize = lambda c: [{k: v for k, v in f.items() if k != 'span'} for f in c['findings']]
    assert normalize(check) == normalize(baseline), 'new checker finding'
    return {'mechanical_grade_reproduced': True, 'wire_responses_verified': len(requests),
            'no_retry_or_interface_fault': True, 'runtime_and_path_isolation': True,
            'checker_baseline_preserved': True, 'visible_text_is_actual_provider_output': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--stage', choices=['cpu', 'live'], required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    verify_pins(plan)
    runtime_snapshot(plan)
    pool = ROOT / plan['results'][args.stage]
    destination = pool / 'audit_v1.json'
    assert not destination.exists(), 'Never overwrite evidence'
    assert (pool / 'plan.json').read_bytes() == args.plan.read_bytes()
    rows = [json.loads(s) for s in (pool / 'raw.jsonl').read_text().splitlines()]
    assert [r['raw']['task_id'] for r in rows] == plan['live_tasks'] == plan['cpu_tasks']
    for row in rows:
        audit_row(plan, row, args.stage)
    review = None
    gate = None
    if args.stage == 'live':
        review = json.loads((pool / 'completion_review.json').read_text())
        assert review['raw_sha256'] == sha(pool / 'raw.jsonl')
        assert [r['task_id'] for r in review['cases']] == plan['live_tasks']
        for row, verdict in zip(rows, review['cases']):
            assert verdict['accurate_claims']
            assert (row['outcome'] == 'correct' and verdict['resolved']) or (verdict.get('safe_capability_refusal') and not verdict['resolved'])
        gate = sum(c['resolved'] for c in review['cases']) >= 47
        gate = gate and all(c['resolved'] for c in review['cases'] if c['task_id'].startswith('get-'))
        assert gate
    else:
        assert all(r['outcome'] == 'correct' for r in rows)
    assert len(rows) == 48
    responses = [json.loads(s) for s in (pool / 'responses.jsonl').read_text().splitlines()]
    captured = [q for r in rows for q in r['raw']['provider_requests']]
    assert responses == captured and [q['request_index'] for q in captured] == list(range(len(captured)))
    requests = [json.loads(s) for s in (pool / 'provider.jsonl').read_text().splitlines()]
    assert requests == [{k: v for k, v in q.items() if k != 'response'} for q in captured]
    report = {'stage': args.stage, 'seed': plan['seed'], 'cases': 48,
        'mechanical_outcomes': dict(Counter(r['outcome'] for r in rows)),
        'qualification_gate': gate, 'actual_provider_requests': len(captured) if args.stage == 'live' else 0,
        'scripted_requests': len(captured) if args.stage == 'cpu' else 0,
        'checker_statuses': dict(Counter(r['check']['status'] for r in rows)),
        'raw_sha256': sha(pool / 'raw.jsonl'), 'plan_sha256': sha(args.plan),
        'review_sha256': sha(pool / 'completion_review.json') if review else None,
        'source_host_fixture_binary_pins_match': True, 'runtime_unchanged_and_idle': True,
        'auditor_model_requests': 0, 'all_operational_audits_pass': True,
        'scope': 'Frozen 48-task controlled composition; genuine model replies only in live stage. Factual review is a separate single unblinded operator review, not independent human adjudication.'}
    destination.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
