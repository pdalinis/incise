#!/usr/bin/env python3
"""Private full-workflow EOF comparison with a shared within-session cache policy."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from typing import Callable
import urllib.request

import wiki_campaign as shared
import wiki_pilot as intake

ROOT = intake.ROOT
CONDITIONS = {'plain': {'focus': True, 'read_status': 'plain'},
              'eof': {'focus': True, 'read_status': 'eof'}}
SEEDS = (2305, 2306)
PLAN = ROOT / 'bench/LFM3_WIKI_EOF_V1_PLAN.md'


@dataclass(frozen=True)
class Study:
    conditions: dict
    seeds: tuple[int, int]
    plan: Path
    additional_sources: tuple[str, ...] = ()
    first_request_suffix: str = ''
    compare_requests: Callable | None = None
    extend_parser: Callable | None = None
    replay: Callable | None = None
    slot_cleanup_seconds: int = 10
    record_slot_cleanup: bool = False
    source_guard: Callable | None = None


EOF_STUDY = Study(CONDITIONS, SEEDS, PLAN)


def sources(study=EOF_STUDY):
    paths = ('bench/wiki_eof_campaign.py', 'bench/wiki_read_status.ts', *study.additional_sources)
    return {**shared.sources(), **{name: shared.sha(ROOT / name) for name in paths}}


def compare_first_requests(a, b, study):
    if study.compare_requests:
        study.compare_requests(a, b)
        return
    if not study.first_request_suffix:
        if a != b:
            raise RuntimeError('The read-result intervention changed a first provider request')
        return
    control, treatment = json.loads(a), json.loads(b)
    suffix = '\n\n' + study.first_request_suffix
    hits = 0
    for message in treatment['messages']:
        if message['role'] == 'system' and isinstance(message['content'], str) and message['content'].endswith(suffix):
            message['content'] = message['content'][:-len(suffix)]
            hits += 1
    if hits != 1 or control != treatment:
        raise RuntimeError('First requests differ beyond the exact preregistered navigation guidance')


def condition_packages(args):
    return {name: shared.package_files(Path(config['package'])) for name, config in args.conditions.items() if 'package' in config}


def prepare(args):
    previous, pack = intake.load_prepared(args.previous)
    intake.verify_source(args.previous)
    if subprocess.check_output(['date', '+%F'], text=True).strip() != pack['stamp_date']:
        raise RuntimeError('The unchanged task goldens belong to a different date; freeze a new reviewed dated intake')
    intake.prepare(Path(previous['source_root']), args.previous / 'tasks.json', args.work)
    old_calls = shared.load(args.previous / 'ideal-calls.json')
    shared.new_json(args.work / 'ideal-calls.json', {
        t['id']: {c: old_calls[t['id']]['focus'] for c in CONDITIONS} for t in pack['tasks']})
    shared.new_json(args.work / 'predecessor.json', {
        'intake_commitment': intake.commitment(args.previous),
        'closed_stage_sha256': shared.sha(args.previous / 'live/2301/closure.json'),
        'prompt_pack_sha256': shared.sha(args.previous / 'tasks.json'),
        'scope': 'New named comparison, unchanged original tasks/references/source bytes; no historical inference rows reused.'})
    print(json.dumps({'prepared': True, 'tasks': len(pack['tasks']), 'conditions': list(CONDITIONS), 'model_inference': False}))


def cpu(args, study=EOF_STUDY):
    _, pack = intake.load_prepared(args.work)
    if study.source_guard:
        study.source_guard(args.work)
    scripts = shared.load(args.work / 'ideal-calls.json')
    directory = args.work / args.name
    directory.mkdir(mode=0o700)
    frozen_sources = sources(study)
    rows = []
    baseline = {n: e['sha256'] for n, e in shared.load(args.work / 'snapshot-manifest.json')['files'].items()}
    with shared.lock(args.work):
        for task in pack['tasks']:
            for condition in study.conditions:
                trace = directory / 'traces' / task['id'] / condition
                row, result = shared.invoke(args, task, condition, trace, study.seeds[0], True, scripts[task['id']][condition])
                expected = {**baseline, **task['expected_files']}
                if (result.get('error') or result['timed_out'] or result['capped'] or
                        any(t.get('error') for t in result['turns']) or any(t['is_error'] for t in result['tool_results']) or row['files'] != expected):
                    raise RuntimeError('Full scripted workflow failed; preserve this named CPU attempt')
                row.update(exact_documents=True, first_request_sha256=shared.sha(trace / 'request-0001.json'))
                rows.append(row)
                shared.progress(args.work, phase='cpu', completed=len(rows), total=40)
                print(json.dumps({'scripted_sessions': len(rows), 'total': 40}), flush=True)
        for task in pack['tasks']:
            a, b = [directory / 'traces' / task['id'] / c / 'request-0001.json' for c in study.conditions]
            compare_first_requests(a.read_bytes(), b.read_bytes(), study)
        if sources(study) != frozen_sources:
            raise RuntimeError('Sources changed during the CPU ceiling')
        if study.source_guard:
            study.source_guard(args.work)
        shared.new_json(directory / 'manifest.json', {'schema_version': 1, 'completed_at': shared.now(),
            'source_hashes': frozen_sources, 'rows': rows, 'sessions': 40, 'all_exact_documents': True,
            'binary_sha256': shared.sha(args.binary), 'package_files': shared.package_files(args.package),
            'sdk_sha256': shared.sha(args.sdk), 'ideal_calls_sha256': shared.sha(args.work / 'ideal-calls.json'),
            'conditions': study.conditions, 'cache_policy': args.cache_policy,
            'condition_packages': condition_packages(args), 'capture_audit': getattr(args, 'capture_audit', None)})


def freeze(args, study=EOF_STUDY):
    _, pack = intake.load_prepared(args.work)
    intake.verify_source(args.work)
    if study.source_guard:
        study.source_guard(args.work)
    directory = args.work / args.name
    cpu_result = shared.load(directory / 'manifest.json')
    if cpu_result['source_hashes'] != sources(study) or cpu_result['sessions'] != 40 or not cpu_result['all_exact_documents']:
        raise RuntimeError('The complete successful CPU candidate must match current sources')
    if (cpu_result['binary_sha256'] != shared.sha(args.binary) or cpu_result['sdk_sha256'] != shared.sha(args.sdk) or
            cpu_result['package_files'] != shared.package_files(args.package) or cpu_result['ideal_calls_sha256'] != shared.sha(args.work / 'ideal-calls.json')):
        raise RuntimeError('CPU executable, package or teacher identities changed')
    if cpu_result.get('condition_packages', {}) != condition_packages(args) or cpu_result.get('capture_audit') != getattr(args, 'capture_audit', None):
        raise RuntimeError('CPU condition package or capture audit policy changed')
    props = shared.get_json('/props')
    shared.new_json(args.work / 'server-props.json', props)
    config = shared.parser_config(directory, props)
    if study.extend_parser:
        config = study.extend_parser(args, config)
    for row in cpu_result['rows']:
        for index, path in enumerate(sorted(Path(row['trace_dir']).glob('request-*.json'))):
            if shared.load(path).get('cache_prompt') is not (index > 0):
                raise RuntimeError('A CPU wire request violates first-cold/within-session cache policy')
    shared.new_json(args.work / 'parser-preflight-input.json', config)
    parsed = json.loads(subprocess.check_output([str(args.probe), str(args.work / 'parser-preflight-input.json')], text=True))
    shared.new_json(args.work / 'parser-preflight.json', parsed)
    if len(parsed) != len(config['cases']) or any('error' in r or not r.get('same_calls_as_delivered') for r in parsed):
        raise RuntimeError('Native parser preflight failed; preserve the full attempt')
    manifest = {'schema_version': 1, 'frozen_at': shared.now(), 'source_hashes': sources(study), 'plan_sha256': shared.sha(study.plan),
        'intake_commitment': intake.commitment(args.work), 'predecessor_sha256': shared.sha(args.work / 'predecessor.json'),
        'cpu_directory': str(directory), 'cpu_sha256': shared.sha(directory / 'manifest.json'),
        'parser_input_sha256': shared.sha(args.work / 'parser-preflight-input.json'),
        'parser_preflight_sha256': shared.sha(args.work / 'parser-preflight.json'),
        'server_props_sha256': shared.sha(args.work / 'server-props.json'),
        'binary_sha256': shared.sha(args.binary), 'sdk_sha256': shared.sha(args.sdk),
        'parser_sha256': shared.sha(args.probe), 'model_sha256': shared.sha(args.model),
        'model_stat': {'bytes': args.model.stat().st_size, 'mtime_ns': args.model.stat().st_mtime_ns},
        'package_files': shared.package_files(args.package), 'ideal_calls_sha256': shared.sha(args.work / 'ideal-calls.json'),
        'condition_packages': condition_packages(args), 'capture_audit': getattr(args, 'capture_audit', None),
        'conditions': study.conditions, 'cache_policy': args.cache_policy, 'sampling': shared.SAMPLING,
        'seeds': study.seeds, 'sessions_per_stage': 40, 'max_turns': 24, 'deadline_seconds': 600,
        'slot_cleanup_seconds': study.slot_cleanup_seconds, 'date': pack['stamp_date'], 'node_version': subprocess.check_output(['node', '--version'], text=True).strip()}
    if study.record_slot_cleanup:
        manifest['slot_cleanup_accounting'] = 'separate-ledger-v1'
    shared.new_json(args.work / 'campaign-manifest.json', manifest)
    print(json.dumps({'frozen': True, 'cpu_sessions': 40, 'parser_cases': len(parsed),
                      'manifest_commitment': shared.sha(args.work / 'campaign-manifest.json'), 'model_inference': False}))


def verify(args, manifest, study=EOF_STUDY):
    intake.load_prepared(args.work)
    intake.verify_source(args.work)
    if study.source_guard:
        study.source_guard(args.work)
    if manifest['intake_commitment'] != intake.commitment(args.work):
        raise RuntimeError('The frozen intake commitment changed')
    if manifest['source_hashes'] != sources(study) or manifest['plan_sha256'] != shared.sha(study.plan):
        raise RuntimeError('Frozen code or plan changed')
    if manifest['conditions'] != args.conditions or manifest['cache_policy'] != args.cache_policy:
        raise RuntimeError('Study conditions or cache policy changed')
    if (manifest.get('slot_cleanup_seconds') != study.slot_cleanup_seconds or
            manifest.get('slot_cleanup_accounting') != ('separate-ledger-v1' if study.record_slot_cleanup else None)):
        raise RuntimeError('Frozen slot cleanup or accounting policy changed')
    if manifest.get('condition_packages', {}) != condition_packages(args) or manifest.get('capture_audit') != getattr(args, 'capture_audit', None):
        raise RuntimeError('Condition package or capture audit policy changed')
    if shared.get_json('/props') != shared.load(args.work / 'server-props.json'):
        raise RuntimeError('The local runtime changed')
    if manifest['package_files'] != shared.package_files(args.package):
        raise RuntimeError('The reference package changed')
    for key, path in [('binary_sha256', args.binary), ('sdk_sha256', args.sdk), ('parser_sha256', args.probe),
                      ('ideal_calls_sha256', args.work / 'ideal-calls.json'), ('cpu_sha256', Path(manifest['cpu_directory']) / 'manifest.json'),
                      ('server_props_sha256', args.work / 'server-props.json'), ('predecessor_sha256', args.work / 'predecessor.json'),
                      ('parser_input_sha256', args.work / 'parser-preflight-input.json'), ('parser_preflight_sha256', args.work / 'parser-preflight.json')]:
        if manifest[key] != shared.sha(path):
            raise RuntimeError('A frozen executable or preflight artifact changed')
    if manifest['model_stat'] != {'bytes': args.model.stat().st_size, 'mtime_ns': args.model.stat().st_mtime_ns}:
        raise RuntimeError('The checkpoint changed')
    if subprocess.check_output(['date', '+%F'], text=True).strip() != manifest['date']:
        raise RuntimeError('The frozen date changed')
    for row in shared.load(Path(manifest['cpu_directory']) / 'manifest.json')['rows']:
        if shared.sha(Path(row['trace_dir']) / 'request-0001.json') != row['first_request_sha256']:
            raise RuntimeError('A first-request capsule changed')
    paths = [*manifest['source_hashes'], str(study.plan.relative_to(ROOT))]
    subprocess.run(['git', 'ls-files', '--error-unmatch', *paths], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    if subprocess.check_output(['git', 'status', '--porcelain', '--', *paths], cwd=ROOT, text=True):
        raise RuntimeError('Commit the measured code and plan before inference')


def read_slots(timeout):
    with urllib.request.urlopen('http://127.0.0.1:8082/slots', timeout=timeout) as response:
        return json.load(response)


def wait_idle(seconds=10, *, request_timeout=None):
    deadline = time.monotonic() + seconds
    while True:
        if request_timeout is None:
            slots = shared.get_json('/slots')
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError('Exclusive slot unavailable after bounded cleanup; stop without retry')
            slots = read_slots(min(request_timeout, remaining))
        if len(slots) != 1:
            raise RuntimeError('Dedicated single-slot runtime changed')
        if not slots[0]['is_processing']:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError('Exclusive slot unavailable after bounded cleanup; stop without retry')
        time.sleep(.1 if request_timeout is None else min(.1, remaining))


def accounted_cleanup(destination, row, attempt_started, seconds):
    """Retain cleanup failure and wall cost without rewriting the session row."""
    started = time.monotonic()
    record = {key: row[key] for key in ('task_id', 'condition')}
    record['idle'] = False
    try:
        wait_idle(seconds, request_timeout=5)
        record['idle'] = True
    except BaseException as error:
        record['error'] = str(error)
        raise
    finally:
        ended = time.monotonic()
        record.update(slot_cleanup_elapsed_s=ended - started,
                      attempt_elapsed_including_cleanup_s=ended - attempt_started)
        with (destination / 'slot-cleanup.jsonl').open('a') as handle:
            handle.write(json.dumps(record) + '\n'); handle.flush(); os.fsync(handle.fileno())


def collect(args, study=EOF_STUDY):
    manifest = shared.load(args.work / 'campaign-manifest.json')
    verify(args, manifest, study)
    if args.seed != study.seeds[0]:
        raise RuntimeError('Only the first stage is collectable; second-seed review gate is required before implementing advancement')
    _, pack = intake.load_prepared(args.work)
    destination = args.work / 'live' / str(args.seed)
    with shared.lock(args.work):
        destination.mkdir(mode=0o700, parents=True)
        shared.new_json(destination / 'driver.json', {'pid': os.getpid(), 'started_at': shared.now(),
                                                     'manifest_sha256': shared.sha(args.work / 'campaign-manifest.json')})
        rows = []
        try:
            wait_idle(0)
            for index, task in enumerate(pack['tasks']):
                order = tuple(study.conditions) if index % 2 == 0 else tuple(reversed(study.conditions))
                for condition in order:
                    verify(args, manifest, study)
                    wait_idle(0)
                    shared.progress(args.work, phase='live', seed=args.seed, completed=len(rows), total=40, task_id=task['id'])
                    trace = destination / 'traces' / task['id'] / condition
                    capsule = Path(manifest['cpu_directory']) / 'traces' / task['id'] / condition / 'request-0001.json'
                    attempt_started = time.monotonic() if study.record_slot_cleanup else None
                    row, _ = shared.invoke(args, task, condition, trace, args.seed, False, capsule=capsule)
                    if study.source_guard:
                        study.source_guard(args.work)
                    rows.append(row)
                    with (destination / 'sessions.jsonl').open('a') as handle:
                        handle.write(json.dumps(row) + '\n'); handle.flush(); os.fsync(handle.fileno())
                    # Deadline/cap remains an outcome. Wait only for the server
                    # cancellation tail; no request or inference is retried.
                    if study.record_slot_cleanup:
                        accounted_cleanup(destination, row, attempt_started, manifest['slot_cleanup_seconds'])
                    else:
                        wait_idle(manifest['slot_cleanup_seconds'])
                    print(json.dumps({'completed': len(rows), 'total': 40, 'seed': args.seed}), flush=True)
            (study.replay or shared.replay_stage)(args, destination, rows)
            shared.progress(args.work, phase='awaiting_blinded_review', seed=args.seed, completed=40, total=40)
        except BaseException as error:
            shared.progress(args.work, phase='stopped', seed=args.seed, completed=len(rows), total=40, reason=str(error))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'cpu', 'freeze', 'run'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--name', default='cpu-v1')
    parser.add_argument('--seed', type=int, default=SEEDS[0])
    for name in ['binary', 'package', 'sdk', 'probe', 'model']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.conditions = CONDITIONS
    args.cache_policy = 'within-session'
    os.umask(0o077)
    if Path(args.name).name != args.name or args.name.startswith('.'):
        parser.error('Use a simple new CPU run name')
    if args.command == 'prepare' and not args.previous:
        parser.error('prepare requires the closed previous intake')
    try:
        {'prepare': prepare, 'cpu': cpu, 'freeze': freeze, 'run': collect}[args.command](args)
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(2, 'EOF campaign stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
