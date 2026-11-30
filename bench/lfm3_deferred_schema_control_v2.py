"""Prospective cache control on retained actual-SDK public focus histories."""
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

import lfm3_deferred_schema as transform
import lfm3_deferred_schema_control as prior
import lfm3_deferred_schema_probe as cpu
import wiki_campaign as shared

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'bench/LFM3_DEFERRED_SCHEMA_CONTROL_V2_PLAN.json'
PUBLIC = ROOT / 'bench/results/lfm3_deferred_schema_control_v2_20261121_manifest.json'
ORIGIN = ROOT / 'bench/results/lfm3_focus_instruction_context_v1_20261121.json'
RUNTIME_ORIGIN = ROOT / 'bench/results/lfm3_cache_control_v1_20261121_analysis.json'
SEEDS = (2319, 2320)


def sources():
    return {str(p.relative_to(ROOT)): shared.sha(p) for p in (
        Path(__file__), Path(transform.__file__), Path(prior.__file__), Path(cpu.__file__),
        Path(shared.__file__), PLAN, ORIGIN, RUNTIME_ORIGIN)}


def variants(originals):
    if len(originals) != 4:
        raise ValueError('Require exactly four consecutive public contexts')
    history = transform.DeferredSchemaHistory()
    return {'control': copy.deepcopy(originals), 'deferred': [history.append(r) for r in originals]}


def payloads(originals):
    groups, rows = variants(originals), []
    for seed, order in zip(SEEDS, (('control', 'deferred'), ('deferred', 'control'))):
        for condition in order:
            for index, request in enumerate(groups[condition], 1):
                value = copy.deepcopy(request)
                value.update(seed=seed, max_tokens=128, stream=False, cache_prompt=index > 1)
                value.pop('stream_options', None)
                rows.append({'seed': seed, 'condition': condition, 'index': index, 'payload': value})
    return rows


def render(request):
    value = copy.deepcopy(request)
    for message in value['messages']:
        for call in message.get('tool_calls', []):
            args = call['function'].get('arguments')
            if isinstance(args, str): call['function']['arguments'] = json.loads(args)
    result = cpu.api('apply-template', value)
    if not isinstance(result.get('prompt'), str) or not result['prompt']:
        raise RuntimeError('Native CPU template did not return a prompt')
    return result


def prepare(work, source, model):
    manifest_path = source / 'manifest.json'
    manifest = shared.load(manifest_path)
    if (shared.sha(manifest_path) != shared.load(ORIGIN)['public_ceiling']['manifest_sha256'] or
            manifest.get('model_inference') is not False or len(manifest['rows']) != 40 or
            not all(row['exact_documents'] is True for row in manifest['rows'])):
        raise RuntimeError('Require the publicly committed completed CPU ceiling')
    rows = [r for r in manifest['rows'] if r['task_id'] == 'public-005' and r['condition'] == 'focus']
    if len(rows) != 1:
        raise RuntimeError('Require the exact preregistered public list-edit row')
    trace = Path(rows[0]['trace_dir'])
    if shared.sha(trace / 'request-0001.json') != rows[0]['first_request_sha256']:
        raise RuntimeError('Original first-request capsule changed')
    originals = [shared.load(trace / f'request-{i:04d}.json') for i in (4, 5, 6, 7)]
    if any(r.get(key) != expected for r in originals for key, expected in shared.SAMPLING.items() if key != 'cache_prompt'):
        raise RuntimeError('Source sampling differs from the frozen runtime')
    groups = variants(originals)
    if shared.sha(model) != prior.MODEL_SHA:
        raise RuntimeError('Original model checkpoint bytes changed')
    work.mkdir(mode=0o700)
    props = cpu.api('props')
    shared.new_json(work / 'server-props.json', props)
    if shared.sha(work / 'server-props.json') != shared.load(RUNTIME_ORIGIN)['server_props_sha256']:
        raise RuntimeError('Dedicated runtime differs from the qualified original cache control')
    for i, request in enumerate(originals, 4):
        shared.new_json(work / f'source-{i:04d}.json', request)
    headers, prompts = {}, {}
    for arm, requests in groups.items():
        prompts[arm] = []
        for i, request in enumerate(requests, 1):
            result = render(request)
            shared.new_json(work / f'cpu-{arm}-{i}.json', result)
            prompts[arm].append(result['prompt'])
        headers[arm] = [p.split('<|im_end|>', 1)[0] for p in prompts[arm]]
    checks = {
        'first_two_native_prompts_equal': prompts['control'][:2] == prompts['deferred'][:2],
        'control_header_unchanged_before_activation': headers['control'][0] == headers['control'][1],
        'control_header_changes_on_activation_and_consumption': headers['control'][1] != headers['control'][2] and headers['control'][2] != headers['control'][3],
        'deferred_header_constant': len(set(headers['deferred'])) == 1,
        'deferred_definitions_delivered_then_retained': all('<additional_tools>\n{"name": "focus_list_append"' in prompts['deferred'][i] for i in (2, 3)),
        'deferred_retirement_delivered': '<additional_tools>\n\n</additional_tools>' in prompts['deferred'][3],
        'rendered_initial_prompt_over_6000_characters': len(prompts['control'][0]) > 6000,
    }
    if cpu.api('props') != props or not all(checks.values()):
        raise RuntimeError('Native CPU qualification failed; preserve without inference')
    requests = []
    for number, row in enumerate(payloads(originals), 1):
        name = f'request-{number:04d}.json'
        shared.new_json(work / name, row['payload'])
        requests.append({k: row[k] for k in ('seed', 'condition', 'index')} | {'file': name, 'sha256': shared.sha(work / name)})
    shared.new_json(work / 'cpu-summary.json', {'cpu_only': True, 'native_render_requests': 8,
                    'generation_requests': 0, 'checks': checks, 'all_checks_passed': True})
    shared.new_json(work / 'manifest.json', {
        'schema_version': 2, 'study': 'lfm3-deferred-schema-cache-control-v2',
        'prepared_at': shared.now(), 'source_hashes': sources(), 'requests': requests,
        'source_cpu_manifest_path': str(manifest_path), 'source_cpu_manifest_sha256': shared.sha(manifest_path),
        'source_payloads': {str(trace / f'request-{i:04d}.json'): shared.sha(trace / f'request-{i:04d}.json') for i in (4, 5, 6, 7)},
        'checkpoint_path': str(model.resolve()), 'checkpoint_sha256': prior.MODEL_SHA,
        'server_props_sha256': shared.sha(work / 'server-props.json'),
        'frozen_files': {p.name: shared.sha(p) for p in work.iterdir() if p.is_file()},
        'executor_commit_at_prepare': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()})


def frozen(work):
    manifest = shared.load(work / 'manifest.json')
    if manifest['source_hashes'] != sources():
        raise RuntimeError('Frozen diagnostic sources changed')
    if shared.load(PUBLIC)['manifest_sha256'] != shared.sha(work / 'manifest.json'):
        raise RuntimeError('Public preregistration commitment differs')
    for name, digest in manifest['frozen_files'].items():
        if shared.sha(work / name) != digest: raise RuntimeError('Frozen payload or CPU evidence changed')
    for name, digest in manifest['source_payloads'].items():
        if shared.sha(Path(name)) != digest: raise RuntimeError('Original public source context changed')
    if shared.sha(Path(manifest['source_cpu_manifest_path'])) != manifest['source_cpu_manifest_sha256']:
        raise RuntimeError('Original public CPU manifest changed')
    expected = payloads([shared.load(work / f'source-{i:04d}.json') for i in (4, 5, 6, 7)])
    if len(manifest['requests']) != len(expected): raise RuntimeError('Request population differs')
    for row, value in zip(manifest['requests'], expected):
        if (any(row[key] != value[key] for key in ('seed', 'condition', 'index')) or
                shared.load(work / row['file']) != value['payload']):
            raise RuntimeError('Frozen request order, identity or payload differs')
    return manifest


def run(work):
    manifest = frozen(work)
    if shared.sha(Path(manifest['checkpoint_path'])) != prior.MODEL_SHA:
        raise RuntimeError('Frozen checkpoint changed')
    paths = [*sources(), str(PUBLIC.relative_to(ROOT))]
    if subprocess.check_output(['git', 'status', '--porcelain', '--', *paths], cwd=ROOT, text=True):
        raise RuntimeError('Commit plan, sources and public manifest before inference')
    destination = work / 'live'
    destination.mkdir(mode=0o700)
    status = {'phase': 'running', 'completed': 0, 'total': 16}
    def progress(): (work / 'progress.json').write_text(json.dumps(status) + '\n')
    progress()
    records = []
    try:
        for number, row in enumerate(manifest['requests'], 1):
            if sources() != manifest['source_hashes'] or cpu.api('props') != shared.load(work / 'server-props.json'):
                raise RuntimeError('Source or runtime drift')
            if shared.sha(work / row['file']) != row['sha256']:
                raise RuntimeError('Frozen provider payload changed')
            if not prior.idle(): raise RuntimeError('Exclusive slot occupied; no retry/reset')
            identity = {key: row[key] for key in ('seed', 'condition', 'index')}
            shared.new_json(destination / f'attempt-{number:04d}.json', identity)
            started = time.monotonic()
            request = urllib.request.Request('http://127.0.0.1:8082/v1/chat/completions',
                data=(work / row['file']).read_bytes(), headers={'Content-Type': 'application/json'})
            raw_path = destination / f'response-{number:04d}.json'
            with raw_path.open('xb') as handle, urllib.request.urlopen(request, timeout=120) as response:
                while True:
                    chunk = response.read1(65536)
                    if not chunk: break
                    handle.write(chunk); handle.flush()
                    if time.monotonic() - started >= 120: raise TimeoutError('Full request exceeded budget')
            request_s = time.monotonic() - started
            cleanup_start = time.monotonic()
            while True:
                remaining = 60 - (time.monotonic() - cleanup_start)
                if remaining <= 0: raise RuntimeError('Bounded idle cleanup failed')
                if prior.idle(min(5, remaining)): break
                time.sleep(min(.1, max(0, 60 - (time.monotonic() - cleanup_start))))
            raw = raw_path.read_bytes(); data = json.loads(raw)
            record = identity | {'response_sha256': hashlib.sha256(raw).hexdigest(), 'response_bytes': len(raw),
                'request_elapsed_s': request_s, 'cleanup_elapsed_s': time.monotonic() - cleanup_start,
                'attempt_elapsed_including_cleanup_s': time.monotonic() - started,
                'timings': prior.validate_timings(data), 'finish_reason': data['choices'][0]['finish_reason'], 'usage': data.get('usage')}
            shared.new_json(destination / f'record-{number:04d}.json', record)
            records.append(record); status['completed'] = len(records); progress()
        frozen(work)
        if cpu.api('props') != shared.load(work / 'server-props.json'):
            raise RuntimeError('Final runtime drift')
        shared.new_json(destination / 'records.json', records)
        shared.new_json(destination / 'complete.json', {'completed_at': shared.now(), 'executor_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'records_sha256': shared.sha(destination / 'records.json')})
        status['phase'] = 'complete'; progress()
    except BaseException as error:
        status.update(phase='stopped', error_type=type(error).__name__); progress()
        shared.new_json(destination / 'stop.json', {'error': str(error), 'completed': len(records)})
        raise


def evaluate(records):
    keys = [(r['seed'], r['condition'], r['index']) for r in records]
    expected = {(s, a, i) for s in SEEDS for a in ('control', 'deferred') for i in range(1, 5)}
    if len(keys) != 16 or set(keys) != expected: raise ValueError('Require all sixteen unique planned requests')
    for row in records: prior.validate_timings(row)
    cold = all(r['timings']['cache_n'] == 0 for r in records if r['index'] == 1)
    positive = all(r['timings']['cache_n'] > 0 for r in records if r['index'] == 2)
    pairs = []
    for seed in SEEDS:
        groups = {a: [r for r in records if r['seed'] == seed and r['condition'] == a and r['index'] in (3, 4)] for a in ('control', 'deferred')}
        sums = {a: sum(r['timings']['prompt_ms'] for r in rows) for a, rows in groups.items()}
        pairs.append({'seed': seed, 'transition_prompt_ms': sums,
                      'deferred_both_transitions_reuse_cache': all(r['timings']['cache_n'] > 0 for r in groups['deferred']),
                      'deferred_transition_prompt_ms_lower': sums['deferred'] < sums['control']})
    return {'complete_requests': 16, 'all_episode_starts_cold': cold,
            'all_unchanged_menu_positive_cache_checks_passed': positive, 'pairs': pairs,
            'mechanism_gate_passed': cold and positive and all(p['deferred_both_transitions_reuse_cache'] and p['deferred_transition_prompt_ms_lower'] for p in pairs),
            'workflow_efficacy_established': False, 'release_gate_passed': False}


def analyze(work):
    if shared.load(work / 'progress.json') != {'phase': 'complete', 'completed': 16, 'total': 16}:
        raise RuntimeError('No comparative analysis before complete collection')
    manifest = frozen(work)
    records = shared.load(work / 'live/records.json')
    if shared.load(work / 'live/complete.json')['records_sha256'] != shared.sha(work / 'live/records.json'):
        raise RuntimeError('Terminal records commitment differs')
    for number, row in enumerate(records, 1):
        request = manifest['requests'][number - 1]
        raw = (work / 'live' / f'response-{number:04d}.json').read_bytes(); data = json.loads(raw)
        identity = {key: request[key] for key in ('seed', 'condition', 'index')}
        if (shared.load(work / 'live' / f'attempt-{number:04d}.json') != identity or any(row[k] != v for k, v in identity.items()) or
                shared.load(work / 'live' / f'record-{number:04d}.json') != row or row['response_sha256'] != hashlib.sha256(raw).hexdigest() or
                row['response_bytes'] != len(raw) or row['timings'] != prior.validate_timings(data) or row['usage'] != data.get('usage') or
                row['finish_reason'] != data['choices'][0]['finish_reason']): raise RuntimeError('Retained response accounting differs')
        for key in ('request_elapsed_s', 'cleanup_elapsed_s', 'attempt_elapsed_including_cleanup_s'):
            if type(row[key]) not in (int, float) or not math.isfinite(row[key]) or row[key] < 0:
                raise RuntimeError('Invalid elapsed accounting')
        if row['attempt_elapsed_including_cleanup_s'] < row['request_elapsed_s'] + row['cleanup_elapsed_s']:
            raise RuntimeError('Inclusive elapsed cost excludes request or cleanup')
    return evaluate(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run', 'analyze'))
    for name in ('work', 'source', 'model'): parser.add_argument('--' + name, type=Path, required=name == 'work')
    args = parser.parse_args(); os.umask(0o077)
    if args.work.resolve().is_relative_to(ROOT): parser.error('Keep captures outside Git')
    if args.command == 'prepare':
        if not args.source or not args.model: parser.error('prepare requires --source and --model')
        prepare(args.work, args.source.resolve(), args.model.resolve())
        print(json.dumps({'prepared_requests': 16, 'native_cpu_renders': 8}))
    elif args.command == 'run':
        run(args.work); print(json.dumps({'collection_complete': True, 'requests': 16}))
    else:
        result = analyze(args.work); shared.new_json(args.work / 'analysis-v1.json', result); print(json.dumps(result))


if __name__ == '__main__': main()
