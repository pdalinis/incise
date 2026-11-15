#!/usr/bin/env python3
"""Reconstruct delivered calls; pre-parser original tokens are unavailable."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
POOLS = ('lfm3_diagnostic_v1_20261113', 'lfm3_sampling_control_v1_20261114')


def collect():
    manifest = json.loads((ROOT / 'bench/results/lfm3_sampling_control_v1_20261114_manifest.json').read_text())
    config = {k: manifest['server_props'][k] for k in ('chat_template', 'bos_token', 'eos_token')}
    cases, sessions = [], []
    for pool in POOLS:
        path = ROOT / 'bench/results' / (pool + '_sessions.jsonl')
        for row in map(json.loads, path.read_text().splitlines()):
            trace = ROOT / row['trace_dir']
            turns, requests = sorted(trace.glob('turn-*.json')), sorted(trace.glob('request-*.json'))
            if not turns or not requests:
                raise RuntimeError(f'missing traces: {trace}')
            tools = json.loads(requests[0].read_text())['tools']
            calls = markers = 0
            for message in json.loads(turns[-1].read_text())['messages']:
                if message['role'] != 'assistant':
                    continue
                for part in message.get('content', []):
                    if part['type'] == 'toolCall':
                        calls += 1
                        cases.append({'id': f'{row["trace_dir"]}:{calls}', 'name': part['name'],
                                      'arguments': part.get('arguments', {}), 'tools': tools})
                    if part['type'] == 'text' and any(t in part.get('text', '') for t in
                            ('<tool_call>', '<function=', '<parameter=')):
                        markers += 1
            sessions.append({'pool': pool, 'task': row['task_id'], 'profile': row['profile'],
                'condition': row.get('condition'), 'strict': row['checkpoints']['8']['strict']['outcome'],
                'calls': calls, 'unparsed_text_markers': markers})
    config['cases'] = cases
    return config, sessions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    config, sessions = collect()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'config.json'
        path.write_text(json.dumps(config))
        result = subprocess.run([str(args.probe.resolve()), str(path)], text=True, capture_output=True, check=True)
    records = json.loads(result.stdout)
    assert len(records) == 2 * len(config['cases'])
    evidence = {'scope': 'Reconstruction of delivered parsed calls; original pre-parser tokens were not recorded. '
                         'Cannot establish absent or dropped calls.',
        'sessions': sessions, 'delivered_calls': len(config['cases']),
        'observed_order_pass': sum(r['pass'] for r in records if not r['required_first']),
        'required_first_pass': sum(r['pass'] for r in records if r['required_first']),
        'unparsed_text_markers': sum(s['unparsed_text_markers'] for s in sessions), 'records': records,
        'config_sha256': hashlib.sha256(json.dumps(config).encode()).hexdigest(),
        'provenance': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__), ROOT / 'bench/lfm3_recorded_call_probe.cpp', args.probe)}}
    with args.output.open('x') as handle:
        json.dump(evidence, handle, indent=2)
        handle.write('\n')
    print(json.dumps({k: evidence[k] for k in ('delivered_calls', 'observed_order_pass', 'required_first_pass')}))


if __name__ == '__main__':
    main()
