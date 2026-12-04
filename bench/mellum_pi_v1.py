"""Paired native Pi profile diagnostic; immutable plans and raw records."""
import argparse
from collections import Counter
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import urllib.request

import ceiling
import ornith_full as host
import pi_composition as pi

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8081' + path, timeout=8) as r:
        return json.load(r)


def append(path, value):
    with path.open('a') as f:
        f.write(json.dumps(value) + '\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['cpu', 'run'])
    parser.add_argument('--plan', required=True, type=Path)
    options = parser.parse_args()
    plan = json.loads(options.plan.read_text())
    for path, digest in plan['source_sha256'].items():
        assert sha(ROOT / path) == digest, path
    assert sha(plan['binary']) == plan['binary_sha256']
    output = ROOT / plan['results_dir']
    output.mkdir(exist_ok=True)
    private = Path(tempfile.mkdtemp(prefix='incise-mellum-pi-', dir='/private/tmp'))
    extension = private / 'extension'
    extension.mkdir()
    shutil.copy(ROOT / 'plugins/pi/package.json', private / 'package.json')
    entry = extension / 'entry.ts'
    entry.write_text('import incise from ' + json.dumps(str(ROOT / 'plugins/pi/extension/index.ts')) + ';\n' +
        'import readGuard from ' + json.dumps(str(ROOT / 'bench/sensenova_read_guard.mjs')) + ';\n' +
        'export default async function(pi) { await incise(pi); await readGuard(pi); }\n')
    wrapper = private / 'incise'
    shutil.copy(ROOT / 'bench/mellum_checking_cli_v1.py', wrapper)
    wrapper.chmod(0o755)
    host.MODEL = plan['model_definition']
    host.PROFILES = plan['profiles']
    host.ALL_TOOLS = list(dict.fromkeys(host.ALL_TOOLS + ['section_delete_target', 'table_add_row_target',
        'table_delete_row_target', 'table_update_cell_target', 'read', 'list_readback_target']))
    host.ROUTED_TABLE_TASKS |= {'get-ordinal-table', 'get-whole-table'}
    args = argparse.Namespace(binary=str(wrapper), pi_sdk=plan['pi_sdk'],
        worker=str(ROOT / 'bench/pi_trial.mjs'), node='node', endpoint=plan['endpoint'],
        sandbox=str(private / 'fixtures'), timeout=180, thinking='off', max_tokens=2048,
        parallel_tool_calls='default', condition='standard')
    original_request = host.worker_request

    def request(*values):
        result = original_request(*values)
        result.update(extension=str(entry), maxTurns=6, recordProviderPayloads=True)
        return result

    host.worker_request = request
    os.environ['MELLUM_REAL_INCISE'] = plan['binary']
    tasks = host.load_tasks()
    records = []
    suffix = 'cpu.jsonl' if options.mode == 'cpu' else 'raw.jsonl'
    assert not (output / suffix).exists(), 'Never overwrite a run'
    for index, name in enumerate(plan['tasks']):
        task = tasks[name]
        # Alternate paired order; cache observations are descriptive, not causal speed claims.
        conditions = list(plan['profiles'])
        if index % 2:
            conditions.reverse()
        for condition in conditions:
            args.condition = condition
            fixture = Path(args.sandbox) / task['fixture']
            os.environ['SENSENOVA_ALLOWED_READ'] = str(fixture)
            os.environ['MELLUM_ALLOWED_FILE'] = str(fixture)
            trace = output / f'{condition}--{name}--{options.mode}-cli.jsonl'
            os.environ['MELLUM_CLI_TRACE'] = str(trace)
            if options.mode == 'cpu':
                host.reset_sandbox(args.sandbox, task)
                ideal = copy.deepcopy(task)
                if name == 'delete-install-macos':
                    ideal['ideal_calls'][0]['args']['subtree'] = True
                calls = []
                for item in ceiling._ideal_calls(ideal):
                    tool, values = ceiling.as_tool_call(ideal, 'compose_5', item)
                    for address in ('section', 'table', 'list'):
                        if isinstance(values.get(address), str):
                            values[address] = {'heading': values[address]}
                    calls.append({'name': tool, 'arguments': values})
                req = request(args, task, plan['seed'], pi.prompt_for(task, host.read_text(ROOT / task['fixture'])))
                req.update(mode='ideal', calls=calls)
                result = host.call_worker(args, req)
                row = {'tool_calls': [pi.raw_call(c['name'], c['arguments'], i) for i, c in enumerate(calls)],
                       'tool_results': result['toolResults'], 'error': None}
                before, after = host.read_text(ROOT / task['fixture']), host.read_text(fixture)
                outcome, detail = pi.grade_actual(task, row, before, after)
                row.update(outcome=outcome, detail=detail, condition=condition, task_id=name)
                append(output / suffix, row)
                assert outcome == 'correct', row
            else:
                assert get('/props') == plan['runtime'], 'Runtime changed'
                assert not any(s.get('is_processing') for s in get('/slots')), 'Server busy'
                assert (output / 'cpu.jsonl').exists()
                row, graded = host.run_one(args, task, plan['seed'])
                row.update(graded=graded, cli_trace=str(trace.relative_to(ROOT)))
                append(output / suffix, row)
                if row.get('error'):
                    raise RuntimeError(row['error'])
                print(condition, name, graded['outcome'], row['elapsed_s'], 's', row['completion_tokens'], 'tokens', flush=True)
            records.append(row)
    if options.mode == 'run':
        summary = {c: {'n': len([r for r in records if r['condition'] == c]),
                      'outcomes': dict(Counter(r['graded']['outcome'] for r in records if r['condition'] == c)),
                      'incorrect_changed': [r['task_id'] for r in records if r['condition'] == c and
                         r['graded']['document_outcome'] not in (None, 'correct')],
                      'capped': [r['task_id'] for r in records if r['condition'] == c and r.get('capped')]}
                   for c in plan['profiles']}
        (output / 'analysis.json').write_text(json.dumps(summary, indent=2) + '\n')
        print(json.dumps(summary, indent=2))
    else:
        print('Native CLI/plugin ceiling:', len(records), '/', len(records))


if __name__ == '__main__':
    main()
