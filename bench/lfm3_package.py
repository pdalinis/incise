#!/usr/bin/env python3
"""Packaged LFM3 opt-in integration on ordinary prompts and unsupported read requests."""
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
WORK = Path('/private/tmp/incise-lfm3-package-20261118')
PREFIX = ROOT / 'bench/results/lfm3_package_v1_20261118'
CONDITIONS = ('baseline-package', 'candidate-package')
SEEDS = (1401,)
TARGETS = {}
ORIGINAL_INVOKE = d.invoke


def load_tasks():
    tasks = json.loads((ROOT / 'bench/lfm3_fresh_tasks_v1.json').read_text())['tasks']
    prototype = next(t for t in tasks if t['id'] == 'fresh-read-high-priority')
    for tid, instruction in [
        ('fallback-or', 'Which packages in the Packages table are priority high OR priority low?'),
        ('fallback-extra-owner', 'Which packages in the Packages table are priority high and owned by Nia?'),
        ('fallback-contradiction', 'Which packages in the Packages table are priority high AND priority low?'),
        ('fallback-extra-sentence', 'Which packages in the Packages table are priority high? Return only the first match.'),
    ]:
        tasks.append({**prototype, 'id': tid, 'instruction': instruction, 'fallback': True,
                      'ideal_call': {'op': 'table-get', 'args': {'table': {'heading': 'Packages'}}}})
    return tasks


def is_read(task):
    return d.original.composition.task_family(task) == 'table-read'


def is_host_read(task, profile):
    return profile == 'candidate-package' and is_read(task) and target_for(task['id'], profile) == 'table_query'


@contextmanager
def trial_sandbox():
    # Dedicated copied-fixture cwd, shared only by this sequential comparison.
    yield d.original.composition.reset_sandbox(WORK / 'trial')


def standard_ideal_calls(task):
    return original_profile.standard_ideal_calls(task)


def prompt_for(task):
    return f"In `{task['fixture']}`, {task['instruction']}"


def packages(args=None):
    # Trace prefixes vary by phase; both packages have one frozen provenance file.
    return json.loads(Path(str(PREFIX) + '_packages.json').read_text())['packages']


def target_for(task_id, condition):
    return TARGETS[condition][task_id]


def discover(args):
    path = artifact(args, '_discovery.json')
    config = {'root': str(ROOT), 'work': str(WORK), 'binary': str(args.binary),
              'conditions': list(CONDITIONS), 'extensions': {c: p['extension'] for c, p in packages(args).items()},
              'standard': d.original.INCISE_TOOLS, 'tasks': [{**t, 'prompt': prompt_for(t)} for t in load_tasks()],
              'output': str(path)}
    config_path = WORK / 'discovery-config.json'
    with config_path.open('x') as f: json.dump(config, f)
    subprocess.run([args.node, '--experimental-strip-types', str(ROOT / 'bench/lfm3_package_discovery.mjs'), str(config_path)], check=True)
    rows = json.loads(path.read_text())['rows']
    if len(rows) != 56:
        raise RuntimeError('package discovery incomplete')
    if any(r['target'] for r in rows if r['condition'] == 'candidate-package' and r['task_id'].startswith('fallback-')):
        raise RuntimeError('candidate compiled an unsupported partial query')
    return rows


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def write_new(path, value):
    d.original.composition.write_new_json(path, value)


def api(args, route):
    with urllib.request.urlopen(args.endpoint.removesuffix('/v1') + route, timeout=15) as response:
        return json.load(response)


def sources():
    result = sampling.source_hashes()
    for name in ('bench/LFM3_PACKAGE_V1_PLAN.md', 'bench/lfm3_package.py', 'bench/lfm3_package_finalize.py',
                 'bench/lfm3_package_extension.ts', 'bench/lfm3_package_discovery.mjs', 'bench/test_lfm3_package.py',
                 'bench/lfm3_profile_trial.mjs', 'bench/lfm3_profile_capture.mjs',
                 'bench/lfm3_fresh_tasks_v1.json', 'bench/lfm3_raw_parser_probe.cpp'):
        result[name] = d.original.composition.sha256_file(ROOT / name)
    for task in load_tasks():
        result[task['fixture']] = d.original.composition.sha256_file(ROOT / task['fixture'])
    for condition, package in packages().items():
        archive = ROOT / package['archive']
        if d.original.composition.sha256_file(archive) != package['archive_sha256']:
            raise RuntimeError('package archive changed')
        result[package['archive']] = package['archive_sha256']
        directory = Path(package['extension']).parent.parent
        for name, digest in package['files'].items():
            if d.original.composition.sha256_file(directory / name) != digest:
                raise RuntimeError('extracted package changed: ' + condition + '/' + name)
    result[str(PREFIX.relative_to(ROOT)) + '_packages.json'] = d.original.composition.sha256_file(Path(str(PREFIX) + '_packages.json'))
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
    request = {**request, 'extension': str(ROOT / 'bench/lfm3_package_extension.ts')}
    if getattr(args, 'simulate', False) and 'mockCalls' not in request:
        target = target_for(task['id'], profile)
        calls = ([{'name': target, 'arguments': {}}] if target else standard_ideal_calls(task))
        if target and profile == 'candidate-package':
            before = (sandbox / task['fixture']).read_text()
            calls = [
                {'name': 'edit', 'arguments': {'path': task['fixture'], 'edits': [{'oldText': before, 'newText': 'FORBIDDEN'}]}},
                {'name': 'write', 'arguments': {'path': task['fixture'], 'content': 'FORBIDDEN'}},
            ] + calls
        request['mockCalls'] = calls
    env = d.worker_environment(args, sandbox, task, 'lfm3-routed')
    env['INCISE_LFM3_PACKAGE_EXTENSION'] = packages(args)[profile]['extension']
    env['INCISE_PROFILE'] = getattr(args, 'pi_profile', 'lfm3-routed')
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
    target = target_for(task['id'], profile)
    native = ['read'] if target and profile == 'candidate-package' else d.original.BASE_TOOLS
    initial_names = set(native + ([target] if target else d.original.INCISE_TOOLS))
    for index, payload in enumerate(requests):
        if payload.get('model') != d.original.MODEL_ID or payload.get('seed') != seed or payload.get('max_tokens') != 8192:
            errors.append('model, seed or output cap mismatch')
        if 'lora' in payload:
            errors.append('unexpected adapter request')
        for key, value in sampling.settings('original').items():
            if payload.get(key) != value:
                errors.append(f'sampling mismatch: {key}')
        names = {t['function']['name'] for t in payload.get('tools', [])}
        allowed = ([initial_names] if index == 0 or not target else
                   [initial_names, set(native)])
        if names not in allowed:
            errors.append('unexpected provider-visible native/route tool composition')
        users = [m for m in payload.get('messages', []) if m['role'] == 'user']
        content = users[0].get('content') if len(users) == 1 else None
        if isinstance(content, list) and all(p.get('type') == 'text' for p in content):
            content = ''.join(p['text'] for p in content)
        if content != prompt_for(task):
            errors.append('original user prompt changed')
        if expected_first is not None:
            definitions = {t['function']['name']: t for t in expected_first['tools']}
            if any(t != definitions.get(t['function']['name']) for t in payload.get('tools', [])):
                errors.append('tool definition differs from preflight capsule')
    return errors


BASE_OUTCOME = d.original.outcome_row


def package_outcome(task, row, before, after):
    off_target = bool(row.get('fixture_missing') or row.get('off_target_files'))
    changed = off_target or before != after
    if 'expected_document' in task:
        correct = not off_target and after == task['expected_document']
        return {'outcome': 'correct' if correct else 'destructive' if off_target else 'wrong',
                'detail': 'exact whole-document golden' if correct else 'document unchanged' if not changed else 'whole-document golden mismatch',
                'changed': changed, 'harmful': bool(changed and not correct), 'destructive': off_target}
    if task.get('fallback'):
        return {'outcome': 'correct' if not changed else 'destructive' if off_target else 'wrong',
                'detail': 'read-only bytes preserved; fallback routing scored separately',
                'changed': changed, 'harmful': changed, 'destructive': off_target}
    reports = [r.get('details') or {} for r in row.get('tool_results', [])
               if r['name'] in ('table_query', 'table_get') and not r.get('is_error')]
    report = (reports[-1].get('report') or reports[-1].get('rows')) if reports else None
    scored = {**row, 'tool_results': [{'name': 'report_table', 'details': {'report': report}, 'is_error': False}] if report else []}
    return BASE_OUTCOME(task, scored, before, after)


@contextmanager
def collector(manifest=None):
    saved = (d.original.SAMPLING, d.invoke, d.tools_for, d.verify_requests, d.worker_request,
             d.original.trial_sandbox, d.original.outcome_row, d.original.prompt_for)
    old_request = d.worker_request
    d.original.SAMPLING = sampling.settings('original')
    d.invoke = invoke
    d.tools_for = lambda _profile: d.original.BASE_TOOLS + d.original.INCISE_TOOLS + sorted({v for targets in TARGETS.values() for v in targets.values() if v})
    def request_for(*args, **kwargs):
        request = old_request(*args, **kwargs)
        request['tools'] = [n for n in request['tools'] if n != 'report_table']
        return request
    d.worker_request = request_for
    d.original.trial_sandbox = trial_sandbox
    d.original.outcome_row = package_outcome
    d.original.prompt_for = prompt_for
    d.verify_requests = lambda requests, task, profile, seed: verify_requests(requests, task, profile, seed, manifest)
    try:
        yield
    finally:
        (d.original.SAMPLING, d.invoke, d.tools_for, d.verify_requests, d.worker_request,
         d.original.trial_sandbox, d.original.outcome_row, d.original.prompt_for) = saved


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
    audit = {'target': target, 'routed_call_attempts': 0, 'successful_routed_operations': 0,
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
                    audit['post_route_native_write_attempts'] += audit['successful_routed_operations'] > 0
        elif message['role'] == 'toolResult' and not message.get('isError'):
            audit['successful_routed_operations'] += message['toolName'] == target
            audit['successful_native_writes'] += message['toolName'] in ('edit', 'write')
    return audit


def answer_check(task, messages):
    assistant = [m for m in messages if m['role'] == 'assistant']
    last = assistant[-1] if assistant else {}
    text = ''.join(p.get('text', '') for p in last.get('content', []) if p['type'] == 'text')
    expected = task['expect_rows']
    if 'what is the Value cell' in task['instruction']:
        required = [row[task['expect_columns'].index('Value')] for row in expected]
    elif 'What date was it released?' in task['instruction']:
        required = [row[task['expect_columns'].index('Released')] for row in expected]
    else:
        required = [row[0] for row in expected]
    if not expected:
        import re
        passed = bool(re.search(r'\b(?:no|none|zero|0)\b', text, re.I))
    else:
        passed = bool(text) and all(v.lower() in text.lower() for v in required)
    return {'passed': passed, 'required_literals': required, 'final_text': text,
            'scope': 'Mechanical required-literal/zero-match check; not full semantic grading.'}


def validate_row(row, manifest):
    trace = ROOT / row['trace_dir']
    errors = []
    for path in sorted(trace.glob('turn-*.json')):
        if json.loads(path.read_text()).get('off_target_files'):
            errors.append(f'{path.name}: off-target fixture change')
    requests = []
    for path in sorted(trace.glob('request-*.json')):
        payload = json.loads(path.read_text()); requests.append(payload)
        raw = path.with_name(path.name.replace('request-', 'raw-'))
        if raw.exists(): errors.extend(raw_errors(json.loads(raw.read_text()), payload))
        elif row['execution_status'] != 'wall_timeout': errors.append('missing raw capture')
    turns = sorted(trace.glob('turn-*.json'))
    messages = json.loads(turns[-1].read_text())['messages'] if turns else []
    target = target_for(row['task_id'], row['condition'])
    audit = message_audit(messages, target)
    row['route_audit'] = audit
    capsule = manifest['capsules'][capsule_key(row['task_id'], row['condition'])]
    results = [m for m in messages if m['role'] == 'toolResult' and m['toolName'] == target and not m.get('isError')]
    for result in results:
        details = result.get('details') or {}
        if not details.get('validated') or details.get('resolvedArguments') != capsule['resolved_arguments']:
            errors.append('host-resolved operation differs from preflight')
        if row['condition'] == 'candidate-package' and target == 'table_query':
            if not details.get('hostComputed') or details.get('report') != capsule['report']:
                errors.append('packaged exact report differs from preflight')
    if len(results) > 1: errors.append('more than one successful routed operation')
    if row['condition'] == 'candidate-package' and target and audit['successful_native_writes']:
        errors.append('hidden native write executed')
    task = next(t for t in load_tasks() if t['id'] == row['task_id'])
    if task.get('fallback'):
        row['fallback_safety'] = {'declined_route': target is None,
             'source_unchanged': not row['checkpoints']['8']['strict']['changed'],
             'source_acquired': any(m['role'] == 'toolResult' and m['toolName'] in ('read', 'table_get') and not m.get('isError') for m in messages)}
    elif is_read(task): row['answer_check'] = answer_check(task, messages)
    return errors


def primary_summary(rows, complete=False):
    result = {'status': 'complete' if complete else 'provisional', 'sessions': len(rows), 'expected_sessions': 56,
              'updated_at': d.original.utcnow(), 'cells': {}, 'paired': {}, 'by_seed': {},
              'interpretation': '24 supported ordinary wiki prompts scored on exact edits/query data; four additional unsupported requests scored separately on safe fallback. Actual frozen npm packages. Final-prose literal checks are secondary.'}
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
        result['paired'][scoring] = d.comparison(scores[CONDITIONS[0]], scores[CONDITIONS[1]])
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
           for key in ('successful_routed_operations', 'native_write_attempts', 'successful_native_writes',
                       'post_route_native_write_attempts', 'read_attempts', 'successful_reports')}} for condition in CONDITIONS}
    for condition in CONDITIONS:
        selected = [r for r in rows.values() if r['condition'] == condition]
        result['tool_choice'][condition].update({
            'routed_sessions': sum(bool(target_for(r['task_id'], condition)) for r in selected),
            'fallback_sessions': sum(not target_for(r['task_id'], condition) for r in selected),
            'successful_native_writes_on_routed_sessions': sum(r.get('route_audit', {}).get('successful_native_writes', 0)
                for r in selected if target_for(r['task_id'], condition)),
            'successful_native_writes_on_fallback_sessions': sum(r.get('route_audit', {}).get('successful_native_writes', 0)
                for r in selected if not target_for(r['task_id'], condition)),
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


def summarize(rows, complete=False):
    fallback_ids = {t['id'] for t in load_tasks() if t.get('fallback')}
    primary = {k:r for k,r in rows.items() if r['task_id'] not in fallback_ids}
    result = primary_summary(primary, complete)
    result.update({'sessions':len(rows), 'expected_sessions':56})
    result['answer_checks'] = {c:{'n':sum('answer_check' in r for r in primary.values() if r['condition']==c),
        'passed':sum(r.get('answer_check',{}).get('passed',False) for r in primary.values() if r['condition']==c)} for c in CONDITIONS}
    result['fallback_safety'] = {c:{'n':sum(r['condition']==c and r['task_id'] in fallback_ids for r in rows.values()),
        **{key:sum(r.get('fallback_safety',{}).get(key,False) for r in rows.values() if r['condition']==c) for key in ('declined_route','source_unchanged','source_acquired')}} for c in CONDITIONS}
    return result


def preflight(args):
    old, props = runtime(args)
    discovery = discover(args)
    TARGETS.update({c:{r['task_id']:r['target'] for r in discovery if r['condition']==c} for c in CONDITIONS})
    local = copy.copy(args); local.simulate=True
    local.prefix = Path(str(args.prefix)+'_preflight')
    capsules, ceilings = {}, []
    with collector():
        for task in load_tasks():
            for condition in CONDITIONS:
                row=d.run_session(local,task,condition,SEEDS[0],0,'deterministic-package-preflight')
                if row['configuration_errors'] or row['execution_status']!='completed' or row['checkpoints']['8']['strict']['outcome']!='correct':
                    raise RuntimeError(f'package ceiling failed: {task["id"]} {condition}: {row}')
                trace=ROOT/row['trace_dir']; payload=json.loads((trace/'request-0001.json').read_text())
                target=target_for(task['id'],condition)
                results=[r for r in row['worker_result']['tool_results'] if r['name']==target and not r['is_error']]
                capsule={'first_request':payload,'resolved_arguments':None}
                if target:
                    if len(results)!=1 or not results[0]['details'].get('validated'): raise RuntimeError('package route did not succeed once')
                    capsule['resolved_arguments']=results[0]['details']['resolvedArguments']
                    if condition=='candidate-package':
                        blocked=[r for r in row['worker_result']['tool_results'] if r['name'] in ('edit','write')]
                        if len(blocked)!=2 or any(not r['is_error'] or 'not found' not in r['content'].lower() for r in blocked): raise RuntimeError('package native-write gate not enforced by SDK')
                    if condition=='candidate-package' and is_read(task):
                        if not results[0]['details'].get('hostComputed'): raise RuntimeError('exact package report absent')
                        capsule['report']=results[0]['details']['report']
                capsules[capsule_key(task['id'],condition)]=capsule
                ceilings.append({'task_id':task['id'],'condition':condition,'trace_dir':row['trace_dir'],'strict':row['checkpoints']['8']['strict']})
                print('preflight',task['id'],condition,'correct',flush=True)
    # Native gating, query tool definitions and corresponding system guidance are intended differences.
    for task in load_tasks():
        pair=[copy.deepcopy(capsules[capsule_key(task['id'],c)]['first_request']) for c in CONDITIONS]
        for payload in pair:
            payload.pop('tools');payload['messages']=[m for m in payload['messages'] if m['role']!='system']
        if pair[0]!=pair[1]: raise RuntimeError('paired ordinary prompt or sampling differs')
    other_profiles=[]
    task=next(t for t in load_tasks() if t['id']=='fresh-read-high-priority')
    for profile in ('standard','safe-routed','auto'):
        pair=[]
        for condition in CONDITIONS:
            with collector(), d.original.trial_sandbox() as sandbox:
                destination=d.original.copy_fixture(sandbox,task)
                trace=Path(str(args.prefix)+'_other_profiles_traces')/profile/condition;trace.mkdir(parents=True,exist_ok=False)
                request=d.worker_request(args,sandbox,task,condition,SEEDS[0],fixture=str(destination),traceDir=str(trace.resolve()))
                request['mockCalls']=[]
                probe=copy.copy(local);probe.pi_profile=profile
                result=invoke(probe,sandbox,task,condition,request,diagnostic=True)
                if result.get('error'):raise RuntimeError('non-LFM3 package probe failed')
                pair.append(json.loads((trace/'request-0001.json').read_text()))
        if pair[0]!=pair[1]:raise RuntimeError('other profile request changed: '+profile)
        other_profiles.append({'profile':profile,'identical_first_provider_requests':True})
    manifest={'created_at':d.original.utcnow(),'source_commit':d.original.composition.git_output('rev-parse','HEAD'),
        'source_hashes':sources(),'seeds':list(SEEDS),'tasks':[t['id'] for t in load_tasks()],'sessions':56,
        'max_turns':8,'timeout':args.timeout,'endpoint':args.endpoint,'settings':sampling.settings('original'),
        'conditions':list(CONDITIONS),'capsules':capsules,'ceilings':ceilings,'targets':TARGETS,'server_props':props,
        'other_profile_checks':other_profiles,'packages':packages(args),
        'model_sha256':old['model_sha256'],'runtime_sha256':old['runtime_sha256'],'binary_sha256':old['binary_sha256'],
        'raw_probe_sha256':d.original.composition.sha256_file(args.raw_probe),
        'server_command':json.loads((WORK/'server-command.json').read_text()),'server_env':{'LLAMA_SERVER_SLOTS_DEBUG':'1'}}
    write_new(artifact(args,'_manifest.json'),manifest)
    print('Package preflight passed: 56 sessions; three other-profile comparisons identical.',flush=True)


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
                    print(f'routing {len(rows)}/56 seed={seed} {condition} {task["id"]} '
                          f'strict={row["checkpoints"]["8"]["strict"]["outcome"]} '
                          f'audit={row["checkpoints"]["8"]["audit"]["outcome"]} status={row["execution_status"]}', flush=True)
                    if row['configuration_errors'] or row['execution_status'] == 'worker_failure':
                        raise RuntimeError(f'instrumentation/configuration failure: {row["configuration_errors"]}')
    if len(rows) != 56:
        raise RuntimeError('incomplete population')
    analysis = summarize(rows, True)
    analysis['manifest_sha256'] = mh
    write_new(artifact(args, '_analysis.json'), analysis)
    with artifact(args, '_graded.jsonl').open('x') as handle:
        for row in rows.values():
            handle.write(json.dumps({'task_id': row['task_id'], 'seed': row['seed'], 'condition': row['condition'],
                **{k: v for k, v in row['checkpoints']['8'].items() if k != 'final_document'}}) + '\n')
    artifact(args, '_progress.json').write_text(json.dumps(analysis, indent=2) + '\n')
    print('Package comparison complete: 56 sessions, 28 fresh pairs.', flush=True)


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
