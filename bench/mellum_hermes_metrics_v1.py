"""Audit sampler parameters on the wire and summarize recorded server/host metrics."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]


def metrics(plan_path):
    plan = json.loads(plan_path.read_text())
    pool = ROOT / plan['results_dir']
    rows = [json.loads(s) for s in (pool / 'run.jsonl').read_text().splitlines()]
    assert len(rows) == len(plan['tasks']) and {r['task_id'] for r in rows} == set(plan['tasks'])
    wire = [json.loads(s) for s in (pool / 'run-transport.jsonl').read_text().splitlines()]
    primary = [r for r in wire if 'seed' in r['request']]
    requests = [r for row in rows for r in row['provider_requests']]
    assert len(primary) == len(requests)
    timings, usage = [], []
    for request in requests:
        assert request['seed'] == plan['seed'] and request['model'] == plan['model']
        assert request['max_tokens'] == plan['max_tokens']
    for record in primary:
        payload = record['request']
        assert payload['seed'] == plan['seed'] and payload['model'] == plan['model'] and record['status'] == 200
        for key, expected in plan['sampling'].items():
            assert payload.get(key) == expected, (record['task_id'], key, payload.get(key), expected)
        last_usage, last_timing = None, None
        for line in record['response'].splitlines():
            if not line.startswith('data: ') or line == 'data: [DONE]':
                continue
            event = json.loads(line[6:])
            if event.get('usage'):
                last_usage = event['usage']
            if event.get('timings'):
                last_timing = event['timings']
        assert last_usage and last_timing, record['task_id']
        usage.append(last_usage)
        timings.append(last_timing)
    completion = sum(u['completion_tokens'] for u in usage)
    full_input = sum(u['prompt_tokens'] for u in usage)
    assert completion == sum(r['completion_tokens'] for r in rows)
    token_reports = [next(e['tokens'] for e in row['events'] if e['type'] == 'result') for row in rows]
    assert full_input == sum(sum(report.get(k, 0) for k in ['input', 'cache_read', 'cache_write']) for report in token_reports)
    decoded = [t for t in timings if t.get('predicted_ms', 0) > 0 and t.get('predicted_n', 0) > 1]
    return {'scope': 'Recorded actual Hermes task requests and server SSE timings. Startup probes are counted separately, not included in task token metrics.',
            'plan_sha256': hashlib.sha256(plan_path.read_bytes()).hexdigest(), 'sampler_verified_on_wire': True,
            'seed': plan['seed'], 'operations': len(rows), 'task_requests': len(primary),
            'startup_probe_requests': len(wire) - len(primary), 'task_timing_records': len(timings),
            'mean_output_tokens_per_operation': completion / len(rows),
            'mean_full_input_tokens_per_operation': full_input / len(rows),
            'mean_total_context_tokens_per_operation': (full_input + completion) / len(rows),
            'mean_uncached_input_tokens_per_operation': sum(t.get('input', 0) for t in token_reports) / len(rows),
            'mean_host_seconds_per_operation': statistics.mean(r['elapsed_s'] for r in rows),
            'median_host_seconds_per_operation': statistics.median(r['elapsed_s'] for r in rows),
            'median_server_decode_tokens_per_second': statistics.median(t['predicted_per_second'] for t in decoded),
            'weighted_server_decode_tokens_per_second': sum(t['predicted_n'] - 1 for t in decoded) * 1000 / sum(t['predicted_ms'] for t in decoded),
            'decode_definition': 'Uses the server-reported generated-token intervals: predicted_n minus one, divided by predicted_ms. The first token has no preceding decode interval.',
            'latency_limit': 'Host time includes CLI/process and model work. CPU-only tests overlapped part of development; these descriptive observations do not establish a causal speed comparison.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = metrics(args.plan)
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
