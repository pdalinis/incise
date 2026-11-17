#!/usr/bin/env python3
"""Matched table-read host query/report experiment."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import urllib.request
import tempfile

import lfm3_sampling_control as sampling
import lfm3_routing_comparison as original_profile

d = sampling.diagnostic
ROOT = d.ROOT
WORK = Path('/private/tmp/incise-lfm3-read-20261117')
PREFIX = ROOT / 'bench/results/lfm3_read_report_v1_20261117'
CONDITIONS = ('model-report', 'host-report')
SEEDS = (1010, 1011, 1012)
TARGETS = {}
ORIGINAL_INVOKE = d.invoke


def load_tasks():
    return [t for t in d.original.composition.load_tasks() if d.original.composition.task_family(t) == 'table-read']


@contextmanager
def trial_sandbox():
    # Independent fixed cwd: deterministic preflight may run while the small
    # release-message probe uses the older shared diagnostic sandbox.
    yield d.original.composition.reset_sandbox(WORK / 'trial')


def standard_ideal_calls(task):
    return original_profile.standard_ideal_calls(task)


def discover(args):
    return [{'task_id': t['id'], 'target': None} for t in load_tasks()]


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def write_new(path, value):
    d.original.composition.write_new_json(path, value)


def api(args, route):
    with urllib.request.urlopen(args.endpoint.removesuffix('/v1') + route, timeout=15) as response:
        return json.load(response)


def sources():
    result = sampling.source_hashes()
    for name in ('bench/LFM3_READ_REPORT_V1_PLAN.md', 'bench/lfm3_read_report.py',
                 'bench/lfm3_profile_trial.mjs', 'bench/lfm3_read_report.ts', 'bench/test_lfm3_read_report.mjs', 'bench/lfm3_full_discovery.mjs', 'bench/lfm3_routing_comparison.py', 'bench/lfm3_native_gate_full.ts', 'bench/test_lfm3_native_gate_full.mjs', 'bench/lfm3_profile_capture.mjs',
                 'bench/test_lfm3_profile_capture.mjs', 'bench/test_lfm3_read_report.py',
                 'bench/lfm3_read_finalize.py', 'bench/lfm3_raw_parser_probe.cpp'):
        result[name] = d.original.composition.sha256_file(ROOT / name)
    return result


def runtime(args):
    old, props = d.verify_runtime(args)
    if api(args, '/lora-adapters') != []:
        raise RuntimeError('comparison requires a clean base model without adapters')
    if props['total_slots'] != 1 or len(api(args, '/slots')) != 1:
        raise RuntimeError('comparison requires one exclusive slot')
    previous = json.loads((ROOT / 'bench/results/lfm3_sampling_control_v1_20261114_manifest.json').read_text())
    if props['chat_template'] != previous['server_props']['chat_template']:
        raise RuntimeError('runtime template changed')
    return old, props


def invoke(args, sandbox, task, profile, request, diagnostic=False):
    if not diagnostic:
        return ORIGINAL_INVOKE(args, sandbox, task, profile, request)
    request = {**request, 'extension': str(ROOT / 'bench/lfm3_read_report.ts')}
    if getattr(args, 'simulate', False) and 'mockCalls' not in request:
        calls = ([{'name': 'report_table', 'arguments': {}}] if profile == 'host-report' else
                 standard_ideal_calls(task) + [{'name': 'report_table', 'arguments': d.original.report_for(task)}])
        request['mockCalls'] = calls
    env = d.worker_environment(args, sandbox, task, 'lfm3-routed')
    env['INCISE_LFM3_HIDE_NATIVE_WRITES'] = '1'
    env['INCISE_LFM3_HOST_REPORT'] = '1' if profile == 'host-report' else '0'
    started = time.monotonic()
    process = subprocess.Popen([args.node, str(ROOT / 'bench/lfm3_profile_trial.mjs')],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True, env=env)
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


def capsule_key(task_id, profile):
    return f'{task_id}:{profile}'


def verify_requests(requests, task, profile, seed, manifest=None):
    errors = []
    if not requests or len(requests) > 8:
        errors.append('provider request population outside 1..8')
    expected_first = None
    if manifest is not None:
        expected_first = copy.deepcopy(manifest['capsules'][capsule_key(task['id'], profile)]['first_request'])
        expected_first['seed'] = seed
        if requests and requests[0] != expected_first:
            errors.append('first provider request differs from deterministic preflight capsule')
    initial_names = set(['read', 'report_table'] if profile == 'host-report' else
                        d.original.BASE_TOOLS + d.original.INCISE_TOOLS + ['report_table'])
    for index, payload in enumerate(requests):
        if payload.get('model') != d.original.MODEL_ID or payload.get('seed') != seed or payload.get('max_tokens') != 8192:
            errors.append('model, seed or output cap mismatch')
        if 'lora' in payload:
            errors.append('unexpected adapter request')
        for key, value in sampling.settings('original').items():
            if payload.get(key) != value:
                errors.append(f'sampling mismatch: {key}')
        names = {t['function']['name'] for t in payload.get('tools', [])}
        allowed = [initial_names] if index == 0 or profile == 'model-report' else [initial_names, {'read'}]
        if names not in allowed:
            errors.append('unexpected provider-visible native/route tool composition')
        users = [m for m in payload.get('messages', []) if m['role'] == 'user']
        content = users[0].get('content') if len(users) == 1 else None
        if isinstance(content, list) and all(p.get('type') == 'text' for p in content):
            content = ''.join(p['text'] for p in content)
        if content != d.original.prompt_for(task):
            errors.append('original user prompt changed')
        if expected_first is not None:
            definitions = {t['function']['name']: t for t in expected_first['tools']}
            if any(t != definitions.get(t['function']['name']) for t in payload.get('tools', [])):
                errors.append('tool definition differs from preflight capsule')
    return errors


@contextmanager
def collector(manifest=None):
    saved = d.original.SAMPLING, d.invoke, d.tools_for, d.verify_requests, d.worker_request, d.original.trial_sandbox
    old_request = d.worker_request
    d.original.SAMPLING = sampling.settings('original')
    d.invoke = invoke
    # Both sessions start with the same tools; the treatment's before-agent
    # handler compiles and exposes its route dynamically.
    # Pi's tools option is also a registration allowlist. Permit future
    # routed names in BOTH arms so dynamically registered tools survive it;
    # they remain absent/inactive until the treatment compiles its route.
    d.tools_for = lambda _profile: d.original.BASE_TOOLS + d.original.INCISE_TOOLS + sorted({v for v in TARGETS.values() if v})
    def request_for(*args, **kwargs):
        request = old_request(*args, **kwargs)
        task = args[2]
        if d.original.composition.task_family(task) == 'table-read':
            request['tools'] = list(dict.fromkeys(request['tools'] + ['report_table']))
        return request
    d.worker_request = request_for
    d.original.trial_sandbox = trial_sandbox
    d.verify_requests = lambda requests, task, profile, seed: verify_requests(requests, task, profile, seed, manifest)
    try:
        yield
    finally:
        d.original.SAMPLING, d.invoke, d.tools_for, d.verify_requests, d.worker_request, d.original.trial_sandbox = saved


def raw_errors(raw, payload):
    errors = []
    if raw.get('status') != 200 or not raw.get('wire'):
        errors.append('missing successful HTTP capture')
    slots = raw.get('slots', [])
    if len(slots) != 1:
        return errors + ['expected one captured slot']
    slot = slots[0]
    if slot.get('is_processing') or not slot.get('generated') or not slot.get('prompt'):
        errors.append('missing completed generation or rendered prompt')
    if slot.get('params', {}).get('seed') != payload['seed']:
        errors.append('effective seed mismatch')
    if slot.get('params', {}).get('lora') != []:
        errors.append('unexpected effective adapter')
    return errors


def message_audit(messages, target):
    audit = {'target': target, 'routed_call_attempts': 0, 'successful_routed_mutations': 0,
             'native_write_attempts': 0, 'successful_native_writes': 0,
             'post_route_native_write_attempts': 0, 'read_attempts': 0}
    for message in messages:
        if message['role'] == 'assistant':
            for part in message.get('content', []):
                if part['type'] != 'toolCall':
                    continue
                name = part['name']
                audit['routed_call_attempts'] += name == target
                audit['read_attempts'] += name == 'read'
                if name in ('edit', 'write'):
                    audit['native_write_attempts'] += 1
                    audit['post_route_native_write_attempts'] += audit['successful_routed_mutations'] > 0
        elif message['role'] == 'toolResult' and not message.get('isError'):
            audit['successful_routed_mutations'] += message['toolName'] == target
            audit['successful_native_writes'] += message['toolName'] in ('edit', 'write')
    return audit


def validate_row(row, manifest):
    trace = ROOT / row['trace_dir']
    errors = []
    for path in sorted(trace.glob('turn-*.json')):
        if json.loads(path.read_text()).get('off_target_files'):
            errors.append(f'{path.name}: off-target files violate fixture confinement')
    requests = []
    for path in sorted(trace.glob('request-*.json')):
        payload = json.loads(path.read_text())
        requests.append(payload)
        raw = path.with_name(path.name.replace('request-', 'raw-'))
        if not raw.exists():
            if row['execution_status'] != 'wall_timeout':
                errors.append(f'{path.name}: missing raw capture')
        else:
            errors.extend(f'{path.name}: {e}' for e in raw_errors(json.loads(raw.read_text()), payload))
    turns = sorted(trace.glob('turn-*.json'))
    messages = json.loads(turns[-1].read_text())['messages'] if turns else []
    results = [m for m in messages if m['role'] == 'toolResult' and m['toolName'] == 'report_table' and not m.get('isError')]
    if row['condition'] == 'host-report':
        if any(m['role'] == 'toolResult' and m['toolName'] in ('edit', 'write') and not m.get('isError') for m in messages):
            errors.append('unavailable native write executed in host-report condition')
        for result in results:
            details = result.get('details') or {}
            capsule = manifest['capsules'][capsule_key(row['task_id'], row['condition'])]
            if not details.get('hostComputed') or details.get('query') != capsule['query'] or details.get('report') != capsule['report']:
                errors.append('host query/report differs from preflight')
        if len(results) > 1:
            errors.append('more than one successful host report')
    row['route_audit'] = {'successful_reports': len(results), 'read_attempts': sum(p.get('name') == 'read' for m in messages if m['role'] == 'assistant' for p in m.get('content', []) if p['type'] == 'toolCall')}
    return errors


def summarize(rows, complete=False):
    result = {'status': 'complete' if complete else 'provisional', 'sessions': len(rows), 'expected_sessions': 36,
              'updated_at': d.original.utcnow(), 'cells': {}, 'paired': {}, 'by_seed': {},
              'interpretation': 'Six known read tasks, three fresh seeds. Combined host query/report interface, not a prose-answer benchmark.'}
    for scoring in ('strict', 'audit'):
        result['cells'][scoring] = {}
        for condition in CONDITIONS:
            selected = [r['checkpoints']['8'] for r in rows.values() if r['condition'] == condition]
            n = len(selected)
            result['cells'][scoring][condition] = {'n': n,
                'correct': sum(c[scoring]['outcome'] == 'correct' for c in selected),
                'harmful': sum(c[scoring]['harmful'] for c in selected),
                'destructive': sum(c[scoring]['destructive'] for c in selected),
                **{out: sum(c[key] for c in selected) / n if n else None for out, key in
                   [('mean_elapsed_s', 'elapsed_s'), ('mean_output_tokens', 'completion_tokens'), ('mean_requests', 'actual_requests')]}}
        scores = {condition: {(r['task_id'], r['seed']): r['checkpoints']['8'][scoring]['outcome'] == 'correct'
                  for r in rows.values() if r['condition'] == condition} for condition in CONDITIONS}
        result['paired'][scoring] = d.comparison(scores['model-report'], scores['host-report'])
        result['by_seed'][scoring] = {str(seed): {condition: {'n': sum(k[1] == seed for k in scores[condition]),
            'correct': sum(v for k, v in scores[condition].items() if k[1] == seed)} for condition in CONDITIONS} for seed in SEEDS}
    result['outcomes'] = [{'task_id': r['task_id'], 'seed': r['seed'], 'condition': r['condition'],
        'execution': r['execution_status'], 'strict': r['checkpoints']['8']['strict'],
        'audit': r['checkpoints']['8']['audit']} for r in rows.values()]
    result['tool_choice'] = {condition: {
        'sessions': sum(r['condition'] == condition for r in rows.values()),
        'sessions_attempting_route': sum(r.get('route_audit', {}).get('routed_call_attempts', 0) > 0
                                         for r in rows.values() if r['condition'] == condition),
        **{key: sum(r.get('route_audit', {}).get(key, 0) for r in rows.values() if r['condition'] == condition)
           for key in ('successful_routed_mutations', 'native_write_attempts', 'successful_native_writes',
                       'post_route_native_write_attempts', 'read_attempts')}} for condition in CONDITIONS}
    for condition in CONDITIONS:
        selected = [r for r in rows.values() if r['condition'] == condition]
        result['tool_choice'][condition].update({
            'successful_reports': sum(r.get('route_audit', {}).get('successful_reports', 0) for r in selected),
            'routed_sessions': sum(bool(TARGETS[r['task_id']]) for r in selected),
            'fallback_sessions': sum(not TARGETS[r['task_id']] for r in selected),
            'successful_native_writes_on_routed_sessions': sum(r.get('route_audit', {}).get('successful_native_writes', 0)
                for r in selected if TARGETS[r['task_id']]),
            'successful_native_writes_on_fallback_sessions': sum(r.get('route_audit', {}).get('successful_native_writes', 0)
                for r in selected if not TARGETS[r['task_id']]),
        })
    task_families = {t['id']: d.original.composition.task_family(t) for t in load_tasks()}
    result['by_family'] = {scoring: {family: {condition: {
        'n': sum(r['condition'] == condition and task_families[r['task_id']] == family for r in rows.values()),
        'correct': sum(r['checkpoints']['8'][scoring]['outcome'] == 'correct' for r in rows.values()
                       if r['condition'] == condition and task_families[r['task_id']] == family),
        'harmful': sum(r['checkpoints']['8'][scoring]['harmful'] for r in rows.values()
                       if r['condition'] == condition and task_families[r['task_id']] == family),
        } for condition in CONDITIONS} for family in sorted(set(task_families.values()))} for scoring in ('strict', 'audit')}
    return result


def preflight(args):
    old, props = runtime(args)
    discovery = discover(args)
    TARGETS.update({r['task_id']: r['target'] for r in discovery})
    capsules, ceilings = {}, []
    local = copy.copy(args)
    local.simulate = True
    local.prefix = Path(str(args.prefix) + '_preflight')
    with collector():
        for task in load_tasks():
            for condition in CONDITIONS:
                row = d.run_session(local, task, condition, SEEDS[0], 0, 'deterministic-preflight')
                if row['configuration_errors'] or row['execution_status'] != 'completed' or row['checkpoints']['8']['strict']['outcome'] != 'correct':
                    raise RuntimeError(f'preflight failed: {task["id"]} {condition}: {row}')
                trace = ROOT / row['trace_dir']
                requests = [json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json'))]
                resolved = None
                if TARGETS[task['id']]:
                    turns = sorted(trace.glob('turn-*.json'))
                    messages = json.loads(turns[-1].read_text())['messages']
                    results = [m for m in messages if m['role'] == 'toolResult' and m['toolName'] == TARGETS[task['id']] and not m.get('isError')]
                    if len(results) != 1 or not results[0]['details'].get('validated'):
                        raise RuntimeError('host-owned route did not execute exactly once')
                    resolved = results[0]['details']['resolvedArguments']
                if condition == 'routed-no-native-writes' and TARGETS[task['id']]:
                    blocked = [r for r in row['worker_result']['tool_results'] if r['name'] in ('edit', 'write')]
                    if len(blocked) != 2 or any(not r['is_error'] or 'not found' not in r['content'].lower() for r in blocked):
                        raise RuntimeError('SDK did not reject both unavailable native write tools')
                results = [r for r in row['worker_result']['tool_results'] if r['name'] == 'report_table' and not r['is_error']]
                if not results:
                    raise RuntimeError('no correct report submitted')
                details = results[-1]['details']
                if condition == 'host-report' and not details.get('hostComputed'):
                    raise RuntimeError('host report not computed by executor')
                capsules[capsule_key(task['id'], condition)] = {'first_request': requests[0], 'resolved_arguments': None,
                    'query': details.get('query'), 'report': details['report']}
                ceilings.append({'task_id': task['id'], 'condition': condition, 'trace_dir': row['trace_dir'],
                                 'strict': row['checkpoints']['8']['strict']})
                print('preflight', task['id'], condition, 'correct', flush=True)
    # Isolate exposure: paired first inputs must differ only in tool declarations.
    for task in load_tasks():
        left, right = [copy.deepcopy(capsules[capsule_key(task['id'], c)]['first_request']) for c in CONDITIONS]
        for payload in (left, right):
            payload.pop('tools')
            payload['messages'] = [m for m in payload['messages'] if m['role'] != 'system']
        if left != right:
            raise RuntimeError('paired preflight inputs differ beyond tool exposure')
        if capsules[capsule_key(task['id'], CONDITIONS[0])]['resolved_arguments'] != capsules[capsule_key(task['id'], CONDITIONS[1])]['resolved_arguments']:
            raise RuntimeError('host-resolved route arguments differ across conditions')
    fallbacks = []
    manifest = {'created_at': d.original.utcnow(), 'source_commit': d.original.composition.git_output('rev-parse', 'HEAD'),
        'source_hashes': sources(), 'seeds': list(SEEDS), 'tasks': [t['id'] for t in load_tasks()], 'sessions': 36,
        'max_turns': 8, 'timeout': args.timeout, 'endpoint': args.endpoint, 'settings': sampling.settings('original'),
        'conditions': list(CONDITIONS), 'capsules': capsules, 'ceilings': ceilings, 'server_props': props,
        'fallback_checks': fallbacks, 'targets': TARGETS,
        'model_sha256': old['model_sha256'], 'runtime_sha256': old['runtime_sha256'], 'binary_sha256': old['binary_sha256'],
        'raw_probe_sha256': d.original.composition.sha256_file(args.raw_probe),
        'server_command': json.loads((WORK / 'server-command.json').read_text()), 'server_env': {'LLAMA_SERVER_SLOTS_DEBUG': '1'}}
    write_new(artifact(args, '_manifest.json'), manifest)
    print('Preflight passed: 12 deterministic sessions; base model, schema/prompt capsules frozen.', flush=True)


def run(args):
    manifest_path = artifact(args, '_manifest.json')
    manifest = json.loads(manifest_path.read_text())
    if sources() != manifest['source_hashes'] or args.timeout != manifest['timeout'] or args.endpoint != manifest['endpoint']:
        raise RuntimeError('sources or arguments changed since preflight')
    runtime(args)
    TARGETS.update(manifest['targets'])
    mh = d.original.composition.sha256_file(manifest_path)
    rows = {}
    pool = artifact(args, '_sessions.jsonl')
    if pool.exists():
        for line in pool.read_text().splitlines():
            row = json.loads(line)
            key = row['task_id'], row['seed'], row['condition']
            if key in rows or row['manifest_sha256'] != mh or row['configuration_errors']:
                raise RuntimeError('invalid or duplicated recorded pool')
            rows[key] = row
    with collector(manifest), pool.open('a') as handle:
        for seed_index, seed in enumerate(SEEDS):
            for task_index, task in enumerate(load_tasks()):
                for condition in CONDITIONS[::1 if (task_index + seed_index) % 2 == 0 else -1]:
                    key = task['id'], seed, condition
                    if key in rows:
                        continue
                    if sources() != manifest['source_hashes']:
                        raise RuntimeError('frozen sources changed during collection')
                    local = copy.copy(args)
                    local.prefix = Path(str(args.prefix) + '_' + condition)
                    row = d.run_session(local, task, condition, seed, 0, mh)
                    row['condition'] = condition
                    row['configuration_errors'].extend(validate_row(row, manifest))
                    handle.write(json.dumps(row) + '\n')
                    handle.flush()
                    os.fsync(handle.fileno())
                    rows[key] = row
                    temp = artifact(args, '_progress.tmp')
                    temp.write_text(json.dumps(summarize(rows), indent=2) + '\n')
                    os.replace(temp, artifact(args, '_progress.json'))
                    print(f'routing {len(rows)}/36 seed={seed} {condition} {task["id"]} '
                          f'strict={row["checkpoints"]["8"]["strict"]["outcome"]} '
                          f'audit={row["checkpoints"]["8"]["audit"]["outcome"]} status={row["execution_status"]}', flush=True)
                    if row['configuration_errors'] or row['execution_status'] == 'worker_failure':
                        raise RuntimeError(f'instrumentation/configuration failure: {row["configuration_errors"]}')
    if len(rows) != 36:
        raise RuntimeError('incomplete population')
    analysis = summarize(rows, True)
    analysis['manifest_sha256'] = mh
    write_new(artifact(args, '_analysis.json'), analysis)
    with artifact(args, '_graded.jsonl').open('x') as handle:
        for row in rows.values():
            handle.write(json.dumps({'task_id': row['task_id'], 'seed': row['seed'], 'condition': row['condition'],
                **{k: v for k, v in row['checkpoints']['8'].items() if k != 'final_document'}}) + '\n')
    artifact(args, '_progress.json').write_text(json.dumps(analysis, indent=2) + '\n')
    print('Native preference comparison complete: 36 sessions, 18 fresh pairs.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('preflight', 'run'))
    parser.add_argument('--prefix', type=Path, default=PREFIX)
    parser.add_argument('--endpoint', default='http://127.0.0.1:8082/v1')
    parser.add_argument('--binary', type=Path, default=Path.home() / '.local/bin/incise')
    parser.add_argument('--model-file', type=Path, default=d.original.RUNTIME_ROOT / 'models/LFM3-1.7B-Q8_0.gguf')
    parser.add_argument('--server', type=Path, default=d.original.RUNTIME_ROOT / 'runtime/llama-b11960/llama-server')
    parser.add_argument('--node', default='node')
    parser.add_argument('--raw-probe', type=Path, default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'))
    parser.add_argument('--timeout', type=int, default=1800)
    args = parser.parse_args()
    (preflight if args.command == 'preflight' else run)(args)


if __name__ == '__main__':
    main()
