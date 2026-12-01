"""Independently regrade the saved focused insertion-reply screen; no model calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import shutil
import urllib.request

import ornith_full as host

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=[17, 29], required=True)
    seed = parser.parse_args().seed
    plan_path = ROOT / f'bench/sensenova_loop_9b_q8_semantic_delta_s{seed}_v1_20261130_plan.json'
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
        readbacks = [c for c in raw['tool_calls'] if c['function']['name'] == 'list_readback_target'
                     and c['id'] in results and not results[c['id']].get('is_error')]
        assert len(readbacks) <= 1
        assert all(json.loads(c['function']['arguments']) == {} for c in readbacks)
        assert not any(c['function']['name'] == 'read' for c in raw['tool_calls'])
        complete = read_back = False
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
            assert (re.findall(r'^- (\w+):', block[1], re.M) if block else []) == menu
            assert [t['function']['name'] for t in payload.get('tools', [])] == menu
            assert (plan['completion_prompt_text'] in system) == complete
            assert (plan['readback_finished_marker'] in system) == read_back
            assert menu == ([] if read_back else ['list_readback_target'] if complete else ['list_append_target'])
            if index < len(raw['turns']):
                for call in raw['turns'][index].get('tool_calls', []):
                    if call['id'] not in results or results[call['id']].get('is_error'): continue
                    if call['function']['name'] == 'list_append_target': complete = True
                    elif call['function']['name'] == 'list_readback_target':
                        assert complete
                        read_back = True
        # Replay only recorded semantic arguments on a private original, never reconstruct Markdown.
        if successful:
            mutation = results[successful[0]['id']]
            resolved = mutation['details']['resolvedArguments']
            quoted = lambda value: json.dumps(value, ensure_ascii=False)
            location = ('after ' + quoted(resolved['after']) + ' in') if 'after' in resolved else 'at the end of'
            expected_delta = ('Applied: inserted ' + quoted(resolved['text']) + ' ' + location + ' list ' +
                              quoted(resolved['list']['heading']) + ' (ordinal ' + str(resolved['list']['ordinal']) + ').')
            assert mutation['content'] == expected_delta

            with tempfile.TemporaryDirectory(prefix='incise-list-readback-audit-', dir='/private/tmp') as directory:
                copy = Path(directory) / Path(task['fixture']).name
                shutil.copyfile(ROOT / task['fixture'], copy)
                arguments = mutation['details']['resolvedArguments']
                replay = json.loads(subprocess.check_output([plan['binary'], 'list-add-item', str(copy),
                    '--args', json.dumps(arguments), '--json']))
                assert replay['ok'] and copy.read_bytes() == after.encode()
                check = json.loads(subprocess.check_output([plan['binary'], 'check', str(copy), '--json']))
                assert check['status'] == 'clean'
                if readbacks:
                    recorded = results[readbacks[0]['id']]
                    reread = json.loads(subprocess.check_output([plan['binary'], 'items', str(copy),
                        '--args', json.dumps({'list': arguments['list']}), '--json']))
                    assert reread['hash'] == recorded['details']['hash'] == mutation['details']['hash'] == raw['final_sha256']
                    assert reread['text'] == recorded['content']
                    assert recorded['details']['changed'] is False
        successful_reads = 0
        passed = outcome == 'correct' and row['clean_mechanical_completion'] and verdict['pass'] and verdict['factual_pass']
        cases.append({'task_id': task['id'], 'grade_reproduced': True, 'outcome': outcome,
                      'resolved_workflow': passed, 'factual_reply': verdict['factual_pass'], 'reply_words': len(raw['final_content'].split()), 'successful_bound_calls': len(successful),
                      'successful_reads': successful_reads, 'successful_readbacks': len(readbacks), 'tool_errors': len(row['tool_errors']),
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
              'scope': 'Seven frozen list-insertion tasks only; explicit SenseNova Pi configuration; single-operator factual-claim review'}
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
