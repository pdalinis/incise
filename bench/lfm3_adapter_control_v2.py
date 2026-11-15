#!/usr/bin/env python3
"""Fresh base/LoRA pairs, with raw pre-parser output from an exclusive debug slot."""
from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import urllib.request

import lfm3_sampling_control as sampling

d = sampling.diagnostic
ROOT = d.ROOT
WORK = Path('/private/tmp/incise-lfm3-20261115')
PREFIX = ROOT / 'bench/results/lfm3_adapter_control_v2_20261115'
SEED = 505
CONDITIONS = ('base', 'hermes')
SCALES = {'base': 0, 'hermes': 1}
ADAPTER_SHA = '66f03073ac573cb0e2660ccd49e29bd883a54d1657564d172ecc814334708794'


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def api(args, route, data=None):
    request = urllib.request.Request(args.endpoint.removesuffix('/v1') + route,
        data=None if data is None else json.dumps(data).encode(),
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def sources():
    result = sampling.source_hashes()
    for path in ['bench/LFM3_ADAPTER_CONTROL_V2_PLAN.md', 'bench/lfm3_adapter_control_v2.py',
                 'bench/lfm3_adapter_trial_v2.mjs', 'bench/test_lfm3_adapter_control_v2.py',
                 'bench/lfm3_capture.mjs', 'bench/test_lfm3_capture.mjs']:
        result[path] = d.original.composition.sha256_file(ROOT / path)
    return result


def invoke(args, sandbox, task, profile, request, diagnostic=False):
    if not diagnostic:
        return ORIGINAL_INVOKE(args, sandbox, task, profile, request)
    request = {**request, 'adapterScale': SCALES[args.condition]}
    started = time.monotonic()
    process = subprocess.Popen([args.node, str(ROOT / 'bench/lfm3_adapter_trial_v2.mjs')],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True, env=d.worker_environment(args, sandbox, task, profile))
    try:
        stdout, stderr = process.communicate(json.dumps(request), timeout=args.timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            stdout, stderr = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
        return {'error': 'session wall timeout', 'wall_timeout': True,
                'elapsed_s': time.monotonic() - started, 'stdout': stdout, 'stderr': stderr}
    records = [line.removeprefix(d.original.composition.RESULT_PREFIX) for line in stdout.splitlines()
               if line.startswith(d.original.composition.RESULT_PREFIX)]
    if process.returncode or len(records) != 1:
        return {'error': f'worker exited {process.returncode}', 'worker_failure': True,
                'stdout': stdout, 'stderr': stderr, 'elapsed_s': time.monotonic() - started}
    return json.loads(records[0])


ORIGINAL_INVOKE = d.invoke


@contextmanager
def collector():
    saved_sampling, saved_invoke = d.original.SAMPLING, d.invoke
    d.original.SAMPLING = sampling.settings('original')
    d.invoke = invoke
    try:
        yield
    finally:
        d.original.SAMPLING, d.invoke = saved_sampling, saved_invoke


def paired_requests_match(left, right):
    if left is None or right is None:
        return False
    left, right = copy.deepcopy(left), copy.deepcopy(right)
    if left.pop('lora', None) != [{'id': 0, 'scale': 0}]:
        return False
    if right.pop('lora', None) != [{'id': 0, 'scale': 1}]:
        return False
    return left == right


def raw_errors(raw, payload, scale):
    errors = []
    if raw.get('status') != 200 or not raw.get('wire'):
        errors.append('missing successful HTTP response capture')
    slots = raw.get('slots', [])
    if len(slots) != 1:
        return errors + ['raw capture requires one exclusive slot']
    slot = slots[0]
    if slot.get('is_processing') or not isinstance(slot.get('generated'), str) or not slot.get('generated'):
        errors.append('missing completed raw generation')
    params = slot.get('params', {})
    if params.get('lora') != [{'id': 0, 'scale': scale}]:
        errors.append('effective adapter scale mismatch')
    if params.get('seed') != payload['seed']:
        errors.append('raw generation seed mismatch')
    if not isinstance(slot.get('prompt'), str) or not slot['prompt']:
        errors.append('missing rendered prompt')
    return errors


def validate_traces(row):
    trace = ROOT / row['trace_dir']
    errors = []
    for path in sorted(trace.glob('request-*.json')):
        payload = json.loads(path.read_text())
        raw_path = path.with_name(path.name.replace('request-', 'raw-'))
        if not raw_path.exists():
            # A timeout can interrupt a request; keep its outcome and partial evidence.
            if row['execution_status'] != 'wall_timeout':
                errors.append(f'{path.name}: missing raw capture')
            continue
        errors.extend(f'{path.name}: {e}' for e in raw_errors(
            json.loads(raw_path.read_text()), payload, SCALES[row['condition']]))
    return errors


def summarize(rows, complete=False):
    saved = sampling.CONDITIONS
    sampling.CONDITIONS = CONDITIONS
    try:
        result = sampling.summarize(rows, complete)
    finally:
        sampling.CONDITIONS = saved
    result['paired'] = {scoring: d.comparison(
        {r['task_id']: r['checkpoints']['8'][scoring]['outcome'] == 'correct' for r in rows.values() if r['condition'] == 'base'},
        {r['task_id']: r['checkpoints']['8'][scoring]['outcome'] == 'correct' for r in rows.values() if r['condition'] == 'hermes'})
        for scoring in ('strict', 'audit')}
    result['interpretation'] = ('Eight failure-selected tasks, fresh seed 505; Hermes LoRA transfer into Pi/Incise. '
                                'Not an overall accuracy estimate or reproduction of the Hermes author evaluation.')
    return result


def preflight(args):
    old, props = d.verify_runtime(args)
    adapter_hash = d.original.composition.sha256_file(args.adapter)
    if adapter_hash != ADAPTER_SHA:
        raise RuntimeError('adapter hash mismatch')
    adapters = api(args, '/lora-adapters')
    if len(adapters) != 1 or Path(adapters[0]['path']).resolve() != args.adapter.resolve():
        raise RuntimeError('unexpected adapter inventory')
    previous = json.loads((ROOT / 'bench/results/lfm3_sampling_control_v1_20261114_manifest.json').read_text())
    if props['chat_template'] != previous['server_props']['chat_template']:
        raise RuntimeError('runtime template changed')
    if len(api(args, '/slots')) != 1 or props['total_slots'] != 1:
        raise RuntimeError('expected one exclusive slot')
    ceilings = []
    for task in d.load_tasks():
        with d.tempfile.TemporaryDirectory(prefix='adapter-ceiling-', dir=d.original.RUNTIME_ROOT) as root:
            sandbox = Path(root)
            destination = d.original.copy_fixture(sandbox, task)
            before = d.original.composition.read_text(destination)
            request = d.worker_request(args, sandbox, task, 'standard', SEED, 'ideal',
                                       calls=d.original.composition.ideal_calls(task))
            result = ORIGINAL_INVOKE(args, sandbox, task, 'standard', request)
            result['tool_results'] = result.get('toolResults', [])
            grade = d.original.outcome_row(task, result, before, d.original.composition.read_text(destination))
            if grade['outcome'] != 'correct':
                raise RuntimeError(f'ideal task failed: {task["id"]}')
            ceilings.append({'task_id': task['id'], **grade})
    with d.tempfile.TemporaryDirectory(prefix='adapter-probe-', dir=d.original.RUNTIME_ROOT) as root:
        task = d.load_tasks()[0]
        sandbox = Path(root)
        d.original.copy_fixture(sandbox, task)
        request = d.worker_request(args, sandbox, task, 'standard', SEED, 'probe')
        probe = ORIGINAL_INVOKE(args, sandbox, task, 'standard', request)
        if probe.get('error') or probe['tools'] != previous['probe']['tools']:
            raise RuntimeError('tool schemas or prompt metadata changed')
    manifest = {'created_at': d.original.utcnow(), 'source_commit': d.original.composition.git_output('rev-parse', 'HEAD'),
        'source_hashes': sources(), 'seed': SEED, 'tasks': list(d.TASK_IDS), 'sessions': 16,
        'max_turns': 8, 'timeout': args.timeout, 'endpoint': args.endpoint,
        'conditions': SCALES, 'settings': sampling.settings('original'), 'server_props': props,
        'model_sha256': old['model_sha256'], 'runtime_sha256': old['runtime_sha256'],
        'binary_sha256': old['binary_sha256'], 'adapter_sha256': adapter_hash,
        'adapter_revision': '29624efd1658b637dde624acf717192caca84b56',
        'peft_revision': '9d96757a4d8f94dca024b745014955e1e5a3371b',
        'server_command': json.loads((WORK / 'server-command.json').read_text()),
        'server_env': {'LLAMA_SERVER_SLOTS_DEBUG': '1'}, 'ceilings': ceilings, 'probe': probe,
        'prompts': {t['id']: d.original.prompt_for(t) for t in d.load_tasks()}}
    d.original.composition.write_new_json(artifact(args, '_manifest.json'), manifest)
    print('Preflight passed: eight ideal tasks, unchanged schemas/template, pinned model/runtime/adapter.', flush=True)


def run(args):
    path = artifact(args, '_manifest.json')
    manifest = json.loads(path.read_text())
    if sources() != manifest['source_hashes'] or args.timeout != manifest['timeout'] or args.endpoint != manifest['endpoint']:
        raise RuntimeError('source or runtime arguments changed')
    d.verify_runtime(args)
    if d.original.composition.sha256_file(args.adapter) != manifest['adapter_sha256']:
        raise RuntimeError('adapter changed')
    adapters = api(args, '/lora-adapters')
    if len(adapters) != 1 or Path(adapters[0]['path']).resolve() != args.adapter.resolve():
        raise RuntimeError('server adapter changed')
    mh = d.original.composition.sha256_file(path)
    rows = {}
    pool = artifact(args, '_sessions.jsonl')
    if pool.exists():
        for line in pool.read_text().splitlines():
            row = json.loads(line)
            if row['manifest_sha256'] != mh or row['configuration_errors']:
                raise RuntimeError('invalid existing record')
            rows[(row['task_id'], row['condition'])] = row
    with collector(), pool.open('a') as handle:
        for index, task in enumerate(d.load_tasks()):
            for condition in CONDITIONS[::1 if index % 2 == 0 else -1]:
                key = (task['id'], condition)
                if key in rows:
                    continue
                local = copy.copy(args)
                local.condition = condition
                local.prefix = Path(str(args.prefix) + '_' + condition)
                # run_session creates trace directories exclusively; orphan attempts refuse to overwrite.
                row = d.run_session(local, task, 'standard', SEED, 0, mh)
                row['condition'] = condition
                row['configuration_errors'].extend(validate_traces(row))
                other = rows.get((task['id'], 'hermes' if condition == 'base' else 'base'))
                if other:
                    pair = {condition: row, other['condition']: other}
                    if not paired_requests_match(sampling.first_payload(pair['base']), sampling.first_payload(pair['hermes'])):
                        row['configuration_errors'].append('paired first requests differ beyond adapter scale')
                handle.write(json.dumps(row) + '\n')
                handle.flush()
                os.fsync(handle.fileno())
                rows[key] = row
                telemetry = artifact(args, '_progress.json')
                temp = telemetry.with_suffix('.tmp')
                temp.write_text(json.dumps(summarize(rows), indent=2) + '\n')
                os.replace(temp, telemetry)
                print(f'adapter {len(rows)}/16 {condition} {task["id"]} '
                      f'strict={row["checkpoints"]["8"]["strict"]["outcome"]} '
                      f'audit={row["checkpoints"]["8"]["audit"]["outcome"]} '
                      f'status={row["execution_status"]}', flush=True)
                if row['configuration_errors'] or row['execution_status'] == 'worker_failure':
                    raise RuntimeError(f'instrumentation/configuration failure: {row["configuration_errors"]}')
    if len(rows) != 16:
        raise RuntimeError('incomplete population')
    analysis = summarize(rows, True)
    analysis['manifest_sha256'] = mh
    d.original.composition.write_new_json(artifact(args, '_analysis.json'), analysis)
    with artifact(args, '_graded.jsonl').open('x') as handle:
        for row in rows.values():
            handle.write(json.dumps({'task_id': row['task_id'], 'condition': row['condition'],
                **{k: v for k, v in row['checkpoints']['8'].items() if k != 'final_document'}}) + '\n')
    artifact(args, '_progress.json').write_text(json.dumps(analysis, indent=2) + '\n')
    print('Adapter control complete: 16 sessions, eight fresh pairs.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['preflight', 'run'])
    parser.add_argument('--prefix', type=Path, default=PREFIX)
    parser.add_argument('--endpoint', default='http://127.0.0.1:8082/v1')
    parser.add_argument('--binary', type=Path, default=Path.home() / '.local/bin/incise')
    parser.add_argument('--model-file', type=Path, default=d.original.RUNTIME_ROOT / 'models/LFM3-1.7B-Q8_0.gguf')
    parser.add_argument('--server', type=Path, default=d.original.RUNTIME_ROOT / 'runtime/llama-b11960/llama-server')
    parser.add_argument('--adapter', type=Path, default=WORK / 'LFM3-1.7B-harbor-hermes-lora-F16.gguf')
    parser.add_argument('--node', default='node')
    parser.add_argument('--timeout', type=int, default=1800)
    args = parser.parse_args()
    (preflight if args.command == 'preflight' else run)(args)


if __name__ == '__main__':
    main()
