"""Frozen sixteen-request public schema-placement timing diagnostic."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time
import urllib.request

import wiki_campaign as shared
from lfm3_deferred_schema import DeferredSchemaHistory
import lfm3_deferred_schema
import lfm3_deferred_schema_probe as cpu


ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'bench/LFM3_DEFERRED_SCHEMA_CONTROL_V1_PLAN.json'
MODEL_SHA = '8f6b24182258205e9e01e21f1f24a1f208c1e8115578825d202ce39976af20b6'
FIELDS = ('cache_n', 'prompt_n', 'prompt_ms', 'predicted_n', 'predicted_ms')


def sources():
    paths = (Path(__file__), Path(lfm3_deferred_schema.__file__), Path(cpu.__file__), Path(shared.__file__), PLAN)
    return {str(path.relative_to(ROOT)): shared.sha(path) for path in paths}


def payloads():
    original = cpu.fixture()
    transformer = DeferredSchemaHistory()
    variants = {'control': original, 'deferred': [transformer.append(value) for value in original]}
    records = []
    for block in shared.load(PLAN)['blocks']:
        for condition in block['order']:
            for index, value in enumerate(variants[condition], 1):
                value = copy.deepcopy(value)
                # Chat completions normalizes JSON argument strings before
                # invoking the native template; /apply-template takes mappings.
                for message in value['messages']:
                    for call in message.get('tool_calls', []):
                        call['function']['arguments'] = json.dumps(call['function']['arguments'])
                value.update(copy.deepcopy(shared.SAMPLING))
                value.update(model='lfm3-1.7b-q8', seed=block['seed'], max_tokens=128, stream=False,
                             cache_prompt=index > 1)
                records.append({'condition': condition, 'seed': block['seed'], 'index': index, 'payload': value})
    return records


def prepare(work, model, cpu_report):
    report = shared.load(cpu_report)
    if (report.get('all_checks_passed') is not True or report.get('cpu_only') is not True or
            report.get('generation_requests') != 0 or report.get('source_sha256') != shared.sha(Path(lfm3_deferred_schema.__file__)) or
            report.get('probe_sha256') != shared.sha(Path(cpu.__file__))):
        raise RuntimeError('Require unchanged successful native CPU template qualification')
    if shared.sha(model) != MODEL_SHA:
        raise RuntimeError('Use the frozen original checkpoint bytes')
    props = cpu.api('props')
    work.mkdir(mode=0o700)
    shared.new_json(work / 'server-props.json', props)
    if shared.sha(work / 'server-props.json') != report['server_props_sha256']:
        raise RuntimeError('CPU qualification and dedicated runtime differ')
    requests = []
    for number, row in enumerate(payloads(), 1):
        name = f'request-{number:04d}.json'
        shared.new_json(work / name, row['payload'])
        requests.append({**{key: row[key] for key in ('seed', 'condition', 'index')},
                         'file': name, 'sha256': shared.sha(work / name)})
    manifest = {'schema_version': 1, 'study': 'lfm3-deferred-schema-cache-control-v1',
                'prepared_at': shared.now(), 'source_hashes': sources(), 'requests': requests,
                'checkpoint_sha256': MODEL_SHA, 'checkpoint_path': str(model.resolve()),
                'server_props_sha256': shared.sha(work / 'server-props.json'),
                'cpu_report_sha256': shared.sha(cpu_report), 'cpu_report_path': str(cpu_report.resolve()),
                'executor_commit_at_prepare': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()}
    shared.new_json(work / 'manifest.json', manifest)
    return manifest


def idle(timeout=5):
    with urllib.request.urlopen('http://127.0.0.1:8082/slots', timeout=timeout) as response:
        slots = json.load(response)
    if len(slots) != 1:
        raise RuntimeError('Dedicated single slot changed')
    return slots[0]['is_processing'] is False


def validate_timings(data):
    timings = data.get('timings', {})
    if any(type(timings.get(key)) not in (int, float) or not math.isfinite(timings[key]) or timings[key] < 0 for key in FIELDS):
        raise RuntimeError('Response lacks complete finite provider timings')
    return {key: timings[key] for key in FIELDS}


def run(work):
    manifest = shared.load(work / 'manifest.json')
    if manifest['source_hashes'] != sources() or shared.sha(Path(manifest['checkpoint_path'])) != MODEL_SHA:
        raise RuntimeError('Frozen source or checkpoint changed')
    if shared.sha(Path(manifest['cpu_report_path'])) != manifest['cpu_report_sha256']:
        raise RuntimeError('CPU evidence changed')
    paths = [*sources(), 'bench/results/lfm3_deferred_schema_control_v1_20261121_manifest.json']
    if subprocess.check_output(['git', 'status', '--porcelain', '--', *paths], cwd=ROOT, text=True):
        raise RuntimeError('Commit plan, driver and public manifest before inference')
    public = shared.load(ROOT / paths[-1])
    if public['manifest_sha256'] != shared.sha(work / 'manifest.json'):
        raise RuntimeError('Public preregistration does not match the private manifest')
    if len(manifest['requests']) != 16:
        raise RuntimeError('Frozen request population changed')
    for row, expected in zip(manifest['requests'], payloads()):
        if shared.sha(work / row['file']) != row['sha256'] or shared.load(work / row['file']) != expected['payload']:
            raise RuntimeError('A frozen request changed')
    destination = work / 'live'
    destination.mkdir(mode=0o700)
    status = {'phase': 'running', 'completed': 0, 'total': 16}
    # Progress contains only collection status, never comparative outcomes.
    def progress():
        (work / 'progress.json').write_text(json.dumps(status) + '\n')
    progress()
    records = []
    try:
        for number, row in enumerate(manifest['requests'], 1):
            if manifest['source_hashes'] != sources() or cpu.api('props') != shared.load(work / 'server-props.json'):
                raise RuntimeError('Source/runtime drift before a request')
            if not idle():
                raise RuntimeError('Exclusive slot occupied; no reset or retry')
            started = time.monotonic()
            record = {key: row[key] for key in ('seed', 'condition', 'index')}
            # Preserve attempted request before HTTP so incomplete attempts stay visible.
            shared.new_json(destination / f'attempt-{number:04d}.json', record)
            request = urllib.request.Request('http://127.0.0.1:8082/v1/chat/completions',
                data=(work / row['file']).read_bytes(), headers={'Content-Type': 'application/json'})
            with (destination / f'response-{number:04d}.json').open('xb') as handle:
                with urllib.request.urlopen(request, timeout=120) as response:
                    while True:
                        chunk = response.read1(65536)
                        if not chunk:
                            break
                        handle.write(chunk)
                        handle.flush()
                        if time.monotonic() - started >= 120:
                            raise TimeoutError('Full request exceeded its fixed diagnostic budget')
            raw = (destination / f'response-{number:04d}.json').read_bytes()
            record.update(response_sha256=hashlib.sha256(raw).hexdigest(), response_bytes=len(raw),
                          request_elapsed_s=time.monotonic() - started)
            cleanup_start = time.monotonic()
            while True:
                remaining = 60 - (time.monotonic() - cleanup_start)
                if remaining <= 0:
                    raise RuntimeError('Bounded cleanup failed; no reset or retry')
                if idle(min(5, remaining)):
                    break
                time.sleep(min(.1, max(0, 60 - (time.monotonic() - cleanup_start))))
            record.update(cleanup_elapsed_s=time.monotonic() - cleanup_start,
                          attempt_elapsed_including_cleanup_s=time.monotonic() - started)
            data = json.loads(raw)
            record['timings'] = validate_timings(data)
            record['finish_reason'] = data['choices'][0]['finish_reason']
            record['usage'] = data.get('usage')
            shared.new_json(destination / f'record-{number:04d}.json', record)
            records.append(record)
            status['completed'] = len(records)
            progress()
        if manifest['source_hashes'] != sources() or cpu.api('props') != shared.load(work / 'server-props.json'):
            raise RuntimeError('Source/runtime drift after collection')
        shared.new_json(destination / 'records.json', records)
        status['phase'] = 'complete'
        progress()
    except Exception as error:
        status.update(phase='stopped', error_type=type(error).__name__)
        progress()
        shared.new_json(destination / 'stop.json', {'error': str(error), 'completed': len(records)})
        raise


def evaluate(records):
    expected = {(seed, arm, index) for seed in (2317, 2318) for arm in ('control', 'deferred') for index in range(1, 5)}
    keys = [(row['seed'], row['condition'], row['index']) for row in records]
    if len(keys) != 16 or set(keys) != expected:
        raise ValueError('Require all sixteen unique planned requests')
    for row in records:
        validate_timings(row)
    first_cold = all(row['timings']['cache_n'] == 0 for row in records if row['index'] == 1)
    pairs = []
    for seed in (2317, 2318):
        groups = {arm: [row for row in records if row['seed'] == seed and row['condition'] == arm and row['index'] in (3, 4)] for arm in ('control', 'deferred')}
        sums = {arm: sum(row['timings']['prompt_ms'] for row in rows) for arm, rows in groups.items()}
        reused = all(row['timings']['cache_n'] > 0 for row in groups['deferred'])
        pairs.append({'seed': seed, 'transition_prompt_ms': sums, 'deferred_both_transitions_reuse_cache': reused,
                      'deferred_transition_prompt_ms_lower': sums['deferred'] < sums['control']})
    return {'complete_requests': 16, 'all_episode_starts_cold': first_cold, 'pairs': pairs,
            'mechanism_gate_passed': first_cold and all(p['deferred_both_transitions_reuse_cache'] and p['deferred_transition_prompt_ms_lower'] for p in pairs),
            'workflow_efficacy_established': False, 'release_gate_passed': False}


def analyze(work):
    if shared.load(work / 'progress.json') != {'phase': 'complete', 'completed': 16, 'total': 16}:
        raise RuntimeError('No comparative analysis before complete collection')
    manifest = shared.load(work / 'manifest.json')
    public = shared.load(ROOT / 'bench/results/lfm3_deferred_schema_control_v1_20261121_manifest.json')
    if public['manifest_sha256'] != shared.sha(work / 'manifest.json') or manifest['source_hashes'] != sources():
        raise RuntimeError('Preregistered manifest or analysis sources changed')
    records = shared.load(work / 'live/records.json')
    if len(records) != 16 or len(manifest['requests']) != 16:
        raise RuntimeError('Require complete retained diagnostic population')
    for number, (record, request) in enumerate(zip(records, manifest['requests']), 1):
        retained = shared.load(work / 'live' / f'record-{number:04d}.json')
        attempt = shared.load(work / 'live' / f'attempt-{number:04d}.json')
        raw = (work / 'live' / f'response-{number:04d}.json').read_bytes()
        data = json.loads(raw)
        identity = {key: request[key] for key in ('seed', 'condition', 'index')}
        if (record != retained or attempt != identity or any(record[key] != value for key, value in identity.items()) or
                record['response_sha256'] != hashlib.sha256(raw).hexdigest() or record['response_bytes'] != len(raw) or
                record['timings'] != validate_timings(data) or record['usage'] != data.get('usage') or
                record['finish_reason'] != data['choices'][0]['finish_reason'] or
                shared.sha(work / request['file']) != request['sha256']):
            raise RuntimeError('Retained request/response accounting differs')
        for key in ('request_elapsed_s', 'cleanup_elapsed_s', 'attempt_elapsed_including_cleanup_s'):
            if type(record[key]) not in (int, float) or not math.isfinite(record[key]) or record[key] < 0:
                raise RuntimeError('Unknown or invalid elapsed accounting')
        if record['attempt_elapsed_including_cleanup_s'] < record['request_elapsed_s'] + record['cleanup_elapsed_s']:
            raise RuntimeError('Inclusive attempt excludes recorded request or cleanup cost')
    return evaluate(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run', 'analyze'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--model', type=Path)
    parser.add_argument('--cpu-report', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.work.resolve().is_relative_to(ROOT):
        parser.error('Keep runtime captures outside the repository')
    if args.command == 'prepare':
        if not args.model or not args.cpu_report: parser.error('prepare requires --model and --cpu-report')
        prepare(args.work, args.model, args.cpu_report)
        print(json.dumps({'prepared_requests': 16}))
    elif args.command == 'run':
        run(args.work)
        print(json.dumps({'collection_complete': True, 'requests': 16}))
    else:
        result = analyze(args.work)
        shared.new_json(args.work / 'analysis-v1.json', result)
        print(json.dumps(result))


if __name__ == '__main__': main()
