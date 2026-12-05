"""Bounded Mellum diagnostic; existing schemas/oracle, real guarded CLI edits."""
import copy
import datetime
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import urllib.request
from collections import Counter

import armb
import armc
import ceiling
import grade
import runner

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'bench/results/mellum21_instruct_q8_screen_v1_20261204'
PLAN = BASE / 'plan.json'
CAPTURE = []
RECEIPTS = []
ORIGINAL_ARGV = armc._argv


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8081' + path, timeout=5) as r:
        return json.load(r)


def append(path, row):
    with path.open('a') as f:
        f.write(json.dumps(row) + '\n')


def tasks():
    return [(family, t) for family in ['tables', 'lists', 'sections', 'frontmatter', 'tables_read']
            for t in json.loads((ROOT / f'bench/tasks/{family}.json').read_text())['tasks']]


def guarded_argv(binary, sb, op, args):
    argv, error = ORIGINAL_ARGV(binary, sb, op, args)
    if error or not op.startswith(('table-', 'list-', 'section-', 'frontmatter-')):
        return argv, error
    path = args.get('path')
    if not path or not (Path(sb.root) / path).is_file():
        return argv, error
    digest = sha(Path(sb.root) / path)
    # Host inspections are receipts, not model-issued reads. No prompt changes.
    inspections = []
    for reader in ('tables', 'lists', 'outline', 'keys'):
        checked = subprocess.run([binary, reader, path, '--json'], cwd=sb.root,
                                 capture_output=True, text=True, timeout=15)
        inspections.append({'reader': reader, 'exit': checked.returncode,
                            'stdout': checked.stdout, 'stderr': checked.stderr})
    RECEIPTS.append({'phase': 'inspection', 'op': op, 'input_sha256': digest,
                     'readers': inspections})
    return argv + ['--if-match', digest], None


def checked_execute(binary, sb, op, args):
    argv, error = armc._argv(binary, sb, op, args)
    if error:
        return None, error, armc.EXIT_ESCAPED
    out, error, code = armc._run(argv, sb)
    if code == 0:
        p = subprocess.run([binary, 'check', args['path'], '--json'], cwd=sb.root,
                           capture_output=True, text=True, timeout=15)
        RECEIPTS.append({'phase': 'check', 'op': op, 'exit': p.returncode,
                        'final_sha256': sha(Path(sb.root) / args['path']),
                        'report': json.loads(p.stdout)})
    return (out.get('description') if out else None), error, code


def call(endpoint, payload):
    plan = json.loads(PLAN.read_text())
    assert get('/props') == plan['runtime'], 'Runtime changed'
    if any(s.get('is_processing') for s in get('/slots')):
        raise RuntimeError('Server busy; stop without cancelling other work')
    request = copy.deepcopy(payload)
    request.update(plan['sampling'], model=plan['model'], stream=False)
    entry = {'request': request, 'started_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        response, elapsed = runner.call(endpoint, request, timeout=180)
        entry.update(response=response, elapsed_s=elapsed)
        assert response['model'] == plan['model']
        return response, elapsed
    except Exception as e:
        entry['error'] = repr(e)
        raise
    finally:
        CAPTURE.append(entry)
        append(BASE / 'requests.jsonl', entry)


def replay(task, row, binary):
    before = (ROOT / task['fixture']).read_text()
    with armc.Sandbox(task) as sb:
        for c in row.get('tool_calls') or []:
            fn = c['function']
            try:
                args = json.loads(fn['arguments'])
                if fn['name'] in armb.READS:
                    armc.execute_read(binary, sb, fn['name'], args)
                else:
                    op, args = armb.normalize(fn['name'], args)
                    armc.execute(binary, sb, op, args)
            except Exception:
                pass
        after = sb.read()
        return {'changed': before != after, 'final_sha256': sb.sha256(),
                'document_outcome': grade.check_result(task, before, after)[0]
                if before != after else None}


def summarize(rows):
    frames = [f for r in rows for f in r['transport'] if 'response' in f]
    timings = [f['response'].get('timings', {}) for f in frames]
    generated = sum(t.get('predicted_n', 0) for t in timings)
    seconds = sum(t.get('predicted_ms', 0) for t in timings) / 1000
    return {'trials': len(rows), 'outcomes': dict(Counter(r['outcome'] for r in rows)),
            'mean_completion_tokens_per_task': statistics.mean(r['completion_tokens'] for r in rows),
            'median_completion_tokens_per_task': statistics.median(r['completion_tokens'] for r in rows),
            'mean_prompt_tokens_per_task': statistics.mean(r['prompt_tokens'] for r in rows),
            'mean_wall_seconds_per_task': statistics.mean(r['operation_seconds'] for r in rows),
            'median_wall_seconds_per_task': statistics.median(r['operation_seconds'] for r in rows),
            'aggregate_decode_tokens_per_second': generated / seconds if seconds else None,
            'mean_tool_calls_per_task': statistics.mean(len(r['tool_calls']) for r in rows),
            'requests': len(frames), 'generated_tokens': generated, 'decode_seconds': seconds,
            'truncated_requests': sum(f['response']['choices'][0]['finish_reason'] == 'length' for f in frames),
            'families': {fam: dict(Counter(r['outcome'] for r in rows if r['family'] == fam))
                         for fam in sorted({r['family'] for r in rows})}}


def main():
    plan = json.loads(PLAN.read_text())
    binary = plan['binary']
    for path, digest in plan['input_sha256'].items():
        assert sha(ROOT / path) == digest, path
    assert sha(binary) == plan['binary_sha256']
    armc._argv = guarded_argv
    armc.execute = checked_execute
    armc.call = call
    if sys.argv[1] == 'ceiling':
        rows = []
        for family, task in tasks():
            ideal = copy.deepcopy(task)
            if ideal['id'] == 'delete-install-macos':
                ideal['ideal_calls'][0]['args']['subtree'] = True
            calls = []
            for item in ceiling._ideal_calls(ideal):
                name, args = ceiling.as_tool_call(ideal, 'compose_5', item)
                calls.append({'function': {'name': name, 'arguments': json.dumps(args)}})
            outcome, detail = armc.grade_one(task, {'tool_calls': calls}, binary)
            rows.append({'task_id': task['id'], 'outcome': outcome, 'detail': detail})
        (BASE / 'ceiling.json').write_text(json.dumps(rows, indent=2) + '\n')
        assert all(r['outcome'] == 'correct' for r in rows), rows
        print('Ceiling passed', len(rows))
        return
    assert not (BASE / 'raw.jsonl').exists(), 'Preserve original run'
    rows = []
    work = [('first_call', seed, family, task, 1) for seed in plan['seeds'] for family, task in tasks()]
    work += [('workflow', 0, family, task, 4) for family, task in tasks() if task['id'] in plan['workflow_tasks']]
    for condition, seed, family, task, turns in work:
        CAPTURE.clear()
        RECEIPTS.clear()
        started = time.monotonic()
        row = {'condition': condition, 'seed': seed, 'family': family, 'task_id': task['id'], 'error': None}
        try:
            row.update(armc.run_trial(plan['endpoint'], binary, task, 'compose_5', seed, turns))
            row['operation_seconds'] = time.monotonic() - started
            row['outcome'], row['detail'] = armc.grade_one(task, row, binary)
            row['document_audit'] = replay(task, row, binary)
        except Exception as e:
            row.update(error=repr(e), outcome='harness_or_transport_error', completion_tokens=0, tool_calls=[],
                       operation_seconds=time.monotonic() - started)
        row.update(wall_seconds=time.monotonic() - started, transport=copy.deepcopy(CAPTURE),
                   receipts=copy.deepcopy(RECEIPTS),
                   prompt_tokens=sum(f.get('response', {}).get('usage', {}).get('prompt_tokens', 0) for f in CAPTURE))
        append(BASE / 'raw.jsonl', row)
        rows.append(row)
        print(len(rows), '/', len(work), condition, task['id'], row['outcome'],
              round(row['wall_seconds'], 2), 's', row['completion_tokens'], 'tokens', flush=True)
        if row['error']:
            break
    assert not armc.HASH_MISMATCHES, armc.HASH_MISMATCHES
    summary = {c: summarize([r for r in rows if r['condition'] == c]) for c in sorted({r['condition'] for r in rows})}
    (BASE / 'analysis.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
