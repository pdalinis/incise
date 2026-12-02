"""Audit actual paired native declarations and resumed prompt-cache observations."""
import argparse
import hashlib
import json
from pathlib import Path


def timings(record):
    result = {}
    for line in record['response']['body'].splitlines():
        if line.startswith('data:'):
            try:
                block = json.loads(line[5:].strip())
            except ValueError:
                continue
            if block.get('timings'):
                result = block['timings']
    return result


def audit(pool):
    pool = Path(pool)
    records = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    summary = json.loads((pool / 'summary.json').read_text())
    evidence, errors = [], []
    for case in ['table-read-then-update', 'task-idempotence']:
        turns = [[r for r in records if r['case'] == case and r['turn'] == n] for n in [1, 2]]
        if not all(turns):
            errors.append([case, 'Missing paired native requests'])
            continue
        first, resumed = turns[0][0], turns[1][0]
        same_tools = first['payload']['tools'] == resumed['payload']['tools']
        system = lambda r: [m for m in r['payload']['messages'] if m['role'] == 'system']
        same_system = system(first) == system(resumed)
        prefix = turns[0][-1]['payload']['messages'][:4] == resumed['payload']['messages'][:4]
        stats = timings(resumed)
        cache = stats.get('cache_n', 0)
        if not same_tools or not same_system or not prefix:
            errors.append([case, 'Native declarations/system/history prefix differ'])
        if summary['stage'] == 'live' and cache < 4000:
            errors.append([case, 'Resumed first request requires at least4000 actual cached tokens'])
        evidence.append({'case': case, 'exact_tools_equal': same_tools,
                         'exact_system_equal': same_system, 'first_four_history_messages_equal': prefix,
                         'resumed_first_request_index': resumed['index'], 'timings': stats})
    if summary.get('stopped') is not None or summary['recorded_turns'] != 4:
        errors.append('Require complete matched four-turn pool')
    return {'decision': 'FAIL native guarded family prefix' if errors else 'PASS native guarded family prefix',
            'errors': errors, 'evidence': evidence,
            'responses_sha256': hashlib.sha256((pool / 'responses.jsonl').read_bytes()).hexdigest(),
            'scope': 'Supplementary repeated-seed native cache mechanism observation only; preserve all timings, no causal speed or independent accuracy claim. Original factual/workflow/final56 gates still apply.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    print(json.dumps(audit(parser.parse_args().pool), indent=2))
