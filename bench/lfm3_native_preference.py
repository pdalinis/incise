#!/usr/bin/env python3
"""Matched routed LFM3 comparison isolating native write-tool exposure."""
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

import lfm3_sampling_control as sampling

d = sampling.diagnostic
ROOT = d.ROOT
WORK = Path('/private/tmp/incise-lfm3-native-20261116')
PREFIX = ROOT / 'bench/results/lfm3_native_preference_v1_20261116'
CONDITIONS = ('routed-native', 'routed-no-native-writes')
SEEDS = (708, 709)
TARGETS = dict(zip(d.TASK_IDS, ('table_add_row_target', 'list_append_target', 'list_append_target',
    'section_insert_target', 'section_insert_target', 'section_insert_target', 'frontmatter_clear',
    'frontmatter_release_target'), strict=True))
ORIGINAL_INVOKE = d.invoke


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def write_new(path, value):
    d.original.composition.write_new_json(path, value)


def api(args, route):
    with urllib.request.urlopen(args.endpoint.removesuffix('/v1') + route, timeout=15) as response:
        return json.load(response)


def sources():
    result = sampling.source_hashes()
    for name in ('bench/LFM3_NATIVE_PREFERENCE_V1_PLAN.md', 'bench/lfm3_native_preference.py',
                 'bench/lfm3_profile_trial.mjs', 'bench/lfm3_native_gate.ts', 'bench/test_lfm3_native_gate.mjs', 'bench/lfm3_profile_capture.mjs',
                 'bench/test_lfm3_profile_capture.mjs', 'bench/test_lfm3_native_preference.py',
                 'bench/lfm3_native_finalize.py', 'bench/lfm3_raw_parser_probe.cpp'):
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
    request = {**request, 'extension': str(ROOT / 'bench/lfm3_native_gate.ts')}
    if getattr(args, 'simulate', False) and 'mockCalls' not in request:
        calls = [{'name': TARGETS[task['id']], 'arguments': {}}]
        if profile == 'routed-no-native-writes':
            before = (sandbox / task['fixture']).read_text()
            calls = [
                {'name': 'edit', 'arguments': {'path': task['fixture'], 'edits': [{'oldText': before, 'newText': 'FORBIDDEN'}]}},
                {'name': 'write', 'arguments': {'path': task['fixture'], 'content': 'FORBIDDEN'}},
            ] + calls
        request['mockCalls'] = calls
    env = d.worker_environment(args, sandbox, task, 'lfm3-routed')
    env['INCISE_LFM3_HIDE_NATIVE_WRITES'] = '1' if profile == 'routed-no-native-writes' else '0'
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
    native = d.original.BASE_TOOLS if profile == 'routed-native' else ['read']
    initial_names = set(native + [TARGETS[task['id']]])
    for index, payload in enumerate(requests):
        if payload.get('model') != d.original.MODEL_ID or payload.get('seed') != seed or payload.get('max_tokens') != 8192:
            errors.append('model, seed or output cap mismatch')
        if 'lora' in payload:
            errors.append('unexpected adapter request')
        for key, value in sampling.settings('original').items():
            if payload.get(key) != value:
                errors.append(f'sampling mismatch: {key}')
        names = {t['function']['name'] for t in payload.get('tools', [])}
        allowed = [initial_names] if index == 0 else [initial_names, set(native)]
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
    saved = d.original.SAMPLING, d.invoke, d.tools_for, d.verify_requests
    d.original.SAMPLING = sampling.settings('original')
    d.invoke = invoke
    # Both sessions start with the same tools; the treatment's before-agent
    # handler compiles and exposes its route dynamically.
    # Pi's tools option is also a registration allowlist. Permit future
    # routed names in BOTH arms so dynamically registered tools survive it;
    # they remain absent/inactive until the treatment compiles its route.
    d.tools_for = lambda _profile: d.original.BASE_TOOLS + d.original.INCISE_TOOLS + sorted(set(TARGETS.values()))
    d.verify_requests = lambda requests, task, profile, seed: verify_requests(requests, task, profile, seed, manifest)
    try:
        yield
    finally:
        d.original.SAMPLING, d.invoke, d.tools_for, d.verify_requests = saved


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
    if row['condition'] in CONDITIONS:
        expected = manifest['capsules'][capsule_key(row['task_id'], row['condition'])]['resolved_arguments']
        target = TARGETS[row['task_id']]
        turns = sorted(trace.glob('turn-*.json'))
        messages = json.loads(turns[-1].read_text())['messages'] if turns else []
        audit = message_audit(messages, target)
        successes = audit['successful_routed_mutations']
        for message in messages:
            if message['role'] == 'toolResult' and message['toolName'] == target and not message.get('isError'):
                details = message.get('details') or {}
                if not details.get('validated') or details.get('resolvedArguments') != expected:
                    errors.append('successful route arguments differ from host preflight')
        if successes > 1:
            errors.append('more than one successful routed mutation')
        row['route_audit'] = audit
        if row['condition'] == 'routed-no-native-writes' and audit['successful_native_writes']:
            errors.append('hidden native write unexpectedly executed')
        if requests and len(requests) > 1 and any(len(p.get('tools', [])) == (3 if row['condition'] == 'routed-native' else 1) for p in requests[1:]) and not successes:
            errors.append('routed tools disappeared before a recorded success')
    return errors


def summarize(rows, complete=False):
    result = {'status': 'complete' if complete else 'provisional', 'sessions': len(rows), 'expected_sessions': 32,
              'updated_at': d.original.utcnow(), 'cells': {}, 'paired': {}, 'by_seed': {},
              'interpretation': 'Eight failure-selected tasks repeated at two fresh seeds; descriptive clustered pilot, not overall accuracy.'}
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
        result['paired'][scoring] = d.comparison(scores['routed-native'], scores['routed-no-native-writes'])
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
    return result


def preflight(args):
    old, props = runtime(args)
    capsules, ceilings = {}, []
    local = copy.copy(args)
    local.simulate = True
    local.prefix = Path(str(args.prefix) + '_preflight')
    with collector():
        for task in d.load_tasks():
            for condition in CONDITIONS:
                row = d.run_session(local, task, condition, SEEDS[0], 0, 'deterministic-preflight')
                if row['configuration_errors'] or row['execution_status'] != 'completed' or row['checkpoints']['8']['strict']['outcome'] != 'correct':
                    raise RuntimeError(f'preflight failed: {task["id"]} {condition}: {row}')
                trace = ROOT / row['trace_dir']
                requests = [json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json'))]
                resolved = None
                if condition in CONDITIONS:
                    turns = sorted(trace.glob('turn-*.json'))
                    messages = json.loads(turns[-1].read_text())['messages']
                    results = [m for m in messages if m['role'] == 'toolResult' and m['toolName'] == TARGETS[task['id']] and not m.get('isError')]
                    if len(results) != 1 or not results[0]['details'].get('validated'):
                        raise RuntimeError('host-owned route did not execute exactly once')
                    resolved = results[0]['details']['resolvedArguments']
                if condition == 'routed-no-native-writes':
                    blocked = [r for r in row['worker_result']['tool_results'] if r['name'] in ('edit', 'write')]
                    if len(blocked) != 2 or any(not r['is_error'] or 'not found' not in r['content'].lower() for r in blocked):
                        raise RuntimeError('SDK did not reject both unavailable native write tools')
                capsules[capsule_key(task['id'], condition)] = {'first_request': requests[0], 'resolved_arguments': resolved}
                ceilings.append({'task_id': task['id'], 'condition': condition, 'trace_dir': row['trace_dir'],
                                 'strict': row['checkpoints']['8']['strict']})
                print('preflight', task['id'], condition, 'correct', flush=True)
    # Isolate exposure: paired first inputs must differ only in tool declarations.
    for task in d.load_tasks():
        left, right = [copy.deepcopy(capsules[capsule_key(task['id'], c)]['first_request']) for c in CONDITIONS]
        for payload in (left, right):
            payload.pop('tools')
        if left != right:
            raise RuntimeError('paired preflight inputs differ beyond tool exposure')
        if capsules[capsule_key(task['id'], CONDITIONS[0])]['resolved_arguments'] != capsules[capsule_key(task['id'], CONDITIONS[1])]['resolved_arguments']:
            raise RuntimeError('host-resolved route arguments differ across conditions')
    fallbacks = []
    for condition in CONDITIONS:
        task = d.load_tasks()[0]
        with collector(), d.original.trial_sandbox() as sandbox:
            destination = d.original.copy_fixture(sandbox, task)
            before = destination.read_text()
            trace = Path(str(args.prefix) + '_fallback_preflight_traces') / condition
            trace.mkdir(parents=True, exist_ok=False)
            request = d.worker_request(args, sandbox, task, condition, SEEDS[0], fixture=str(destination), traceDir=str(trace.resolve()))
            request['prompt'] += '\n\nAdditional unsupported constraint.'
            request['mockCalls'] = [{'name': 'write', 'arguments': {'path': task['fixture'], 'content': before}}]
            result = invoke(local, sandbox, task, condition, request, diagnostic=True)
            payload = json.loads((trace / 'request-0001.json').read_text())
            names = {t['function']['name'] for t in payload['tools']}
            if result.get('error') or names != set(d.original.BASE_TOOLS + d.original.INCISE_TOOLS):
                raise RuntimeError('unsupported request did not retain the standard fallback surface')
            writes = [r for r in result['tool_results'] if r['name'] == 'write']
            if len(writes) != 1 or writes[0]['is_error'] or destination.read_text() != before:
                raise RuntimeError('idempotent native fallback write failed')
            fallbacks.append({'condition': condition, 'trace_dir': str(trace.relative_to(ROOT)), 'native_write_available': True})
    manifest = {'created_at': d.original.utcnow(), 'source_commit': d.original.composition.git_output('rev-parse', 'HEAD'),
        'source_hashes': sources(), 'seeds': list(SEEDS), 'tasks': list(d.TASK_IDS), 'sessions': 32,
        'max_turns': 8, 'timeout': args.timeout, 'endpoint': args.endpoint, 'settings': sampling.settings('original'),
        'conditions': list(CONDITIONS), 'capsules': capsules, 'ceilings': ceilings, 'server_props': props,
        'fallback_checks': fallbacks,
        'model_sha256': old['model_sha256'], 'runtime_sha256': old['runtime_sha256'], 'binary_sha256': old['binary_sha256'],
        'raw_probe_sha256': d.original.composition.sha256_file(args.raw_probe),
        'server_command': json.loads((WORK / 'server-command.json').read_text()), 'server_env': {'LLAMA_SERVER_SLOTS_DEBUG': '1'}}
    write_new(artifact(args, '_manifest.json'), manifest)
    print('Preflight passed: 16 deterministic sessions; base model, schema/prompt capsules frozen.', flush=True)


def run(args):
    manifest_path = artifact(args, '_manifest.json')
    manifest = json.loads(manifest_path.read_text())
    if sources() != manifest['source_hashes'] or args.timeout != manifest['timeout'] or args.endpoint != manifest['endpoint']:
        raise RuntimeError('sources or arguments changed since preflight')
    runtime(args)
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
            for task_index, task in enumerate(d.load_tasks()):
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
                    print(f'routing {len(rows)}/32 seed={seed} {condition} {task["id"]} '
                          f'strict={row["checkpoints"]["8"]["strict"]["outcome"]} '
                          f'audit={row["checkpoints"]["8"]["audit"]["outcome"]} status={row["execution_status"]}', flush=True)
                    if row['configuration_errors'] or row['execution_status'] == 'worker_failure':
                        raise RuntimeError(f'instrumentation/configuration failure: {row["configuration_errors"]}')
    if len(rows) != 32:
        raise RuntimeError('incomplete population')
    analysis = summarize(rows, True)
    analysis['manifest_sha256'] = mh
    write_new(artifact(args, '_analysis.json'), analysis)
    with artifact(args, '_graded.jsonl').open('x') as handle:
        for row in rows.values():
            handle.write(json.dumps({'task_id': row['task_id'], 'seed': row['seed'], 'condition': row['condition'],
                **{k: v for k, v in row['checkpoints']['8'].items() if k != 'final_document'}}) + '\n')
    artifact(args, '_progress.json').write_text(json.dumps(analysis, indent=2) + '\n')
    print('Native preference comparison complete: 32 sessions, 16 fresh pairs.', flush=True)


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
