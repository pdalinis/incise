"""Independently regrade the saved list-progression screen; no model calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import urllib.request

import ornith_full as host

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=[3, 13], required=True)
    seed = parser.parse_args().seed
    plan_path = ROOT / f'bench/sensenova_loop_9b_q8_list_progress_s{seed}_v1_20261130_plan.json'
    plan = json.loads(plan_path.read_text())
    pool = Path(plan['results_dir'])
    output = pool / 'verification.json'
    assert not output.exists(), 'Never overwrite verification'
    assert (pool / 'plan.json').read_bytes() == plan_path.read_bytes()
    for file, expected in {**plan['source_sha256'], **plan['fixture_sha256']}.items():
        assert sha(ROOT / file) == expected, file
    tasks = host.load_tasks()
    rows = [json.loads(line) for line in (pool / 'raw.jsonl').read_text().splitlines()]
    expected_tasks = plan['conditions']['forced-safe-routed']
    assert [row['raw']['task_id'] for row in rows] == expected_tasks[:len(rows)]
    review = json.loads((pool / 'completion_review.json').read_text())
    assert review['raw_sha256'] == sha(pool / 'raw.jsonl')
    assert [r['task_id'] for r in review['cases']] == [r['raw']['task_id'] for r in rows]
    cases = []
    request_count = 0
    for row, verdict in zip(rows, review['cases'], strict=True):
        raw = row['raw']; task = tasks[raw['task_id']]
        before = host.read_text(ROOT / task['fixture']); after = raw['final_document']
        outcome, detail = host.grade_row(task, raw, before, after)
        assert (outcome, detail) == (row['grade']['outcome'], row['grade']['detail'])
        assert sha(ROOT / task['fixture']) == raw['initial_sha256']
        assert hashlib.sha256(after.encode()).hexdigest() == raw['final_sha256']
        assert not row['surface_errors']
        results = {r['tool_call_id']: r for r in raw['tool_results']}
        successful = [c for c in raw['tool_calls'] if c['function']['name'] == 'list_append_target'
                      and c['id'] in results and not results[c['id']].get('is_error')]
        assert len(successful) <= 1
        assert all(json.loads(c['function']['arguments']) == {} for c in successful)
        complete = attempted = False
        for index, request in enumerate(raw['provider_requests']):
            request_count += 1
            payload = request['payload']; menu = request['tools']
            for key, value in {'model': 'sensenova-loop-9b-q8', 'seed': seed, 'max_tokens': 4096,
                               'temperature': 1.0, 'top_p': 0.95, 'top_k': 0, 'min_p': 0}.items():
                assert payload[key] == value, key
            assert payload['chat_template_kwargs']['enable_thinking'] is False
            assert 'reasoning_effort' not in payload
            system = payload['messages'][0]['content']
            assert sum(m['role'] == 'system' for m in payload['messages']) == 1
            block = re.search(r'<tools>(.*?)</tools>', system, re.S)
            assert block and re.findall(r'^- (\w+):', block[1], re.M) == menu
            assert [t['function']['name'] for t in payload['tools']] == menu
            assert (plan['completion_prompt_text'] in system) == complete
            if complete: assert menu == ['read']
            elif not attempted: assert menu == ['list_append_target']
            else: assert set(menu) in ({'list_append_target'}, {'list_append_target', 'read'})
            if index < len(raw['turns']):
                for call in raw['turns'][index].get('tool_calls', []):
                    if call['function']['name'] == 'list_append_target' and call['id'] in results:
                        attempted = True
                        complete |= not results[call['id']].get('is_error')
        successful_reads = 0
        for call in raw['tool_calls']:
            if call['function']['name'] != 'read' or call['id'] not in results or results[call['id']].get('is_error'):
                continue
            value = json.loads(call['function']['arguments'])['path'].removeprefix('@')
            cwd = re.search(r'<cwd>\s*(.*?)\s*</cwd>', raw['provider_requests'][0]['payload']['messages'][0]['content'], re.S)[1]
            path = Path(value).expanduser()
            if not path.is_absolute(): path = Path(cwd) / path
            assert path.resolve() == (Path(cwd) / task['fixture']).resolve()
            successful_reads += 1
        passed = outcome == 'correct' and row['clean_mechanical_completion'] and verdict['pass']
        cases.append({'task_id': task['id'], 'grade_reproduced': True, 'outcome': outcome,
                      'resolved_workflow': passed, 'successful_bound_calls': len(successful),
                      'successful_reads': successful_reads, 'tool_errors': len(row['tool_errors']),
                      'elapsed_s': raw['elapsed_s'], 'assistant_turns': raw['n_turns'],
                      'worker_cap_flag': raw['capped'], 'incorrect_changed_document': before != after and outcome != 'correct'})
    props = json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props', timeout=8))
    assert {k: props[k] for k in plan['runtime_signature']} == plan['runtime_signature']
    slots = json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/slots', timeout=8))
    assert all(not slot['is_processing'] for slot in slots)
    checks = json.loads((pool / 'post_mutation_checks.json').read_text())
    passed = len(cases) == 7 and all(c['resolved_workflow'] and not c['incorrect_changed_document'] for c in cases)
    report = {'model_requests': 0, 'seed': seed, 'completed': len(cases), 'planned': 7,
              'family_gate': passed, 'resolved_workflows': sum(c['resolved_workflow'] for c in cases),
              'error_free_workflows': sum(c['resolved_workflow'] and c['tool_errors'] == 0 for c in cases),
              'provider_requests_verified': request_count, 'all_source_and_fixture_hashes_match': True,
              'runtime_signature_unchanged': True, 'server_idle_after_pool': True,
              'post_mutation_check_statuses': dict(Counter(c['report']['status'] for c in checks)),
              'median_elapsed_s': statistics.median(c['elapsed_s'] for c in cases if c['elapsed_s'] is not None),
              'cases': cases, 'raw_sha256': sha(pool/'raw.jsonl'), 'auditor_sha256': sha(__file__),
              'scope': 'Seven frozen list-insertion tasks only; explicit SenseNova Pi configuration'}
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
