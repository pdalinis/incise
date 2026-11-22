"""Fixed public-history reasoning diagnostic; never executes generated calls."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import statistics
import subprocess
import time
import urllib.request

import lfm3_deferred_schema_control as prior
import lfm3_deferred_schema_control_v2 as source
import lfm3_deferred_schema_probe as cpu
import wiki_campaign as shared

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'bench/LFM3_CONTINUATION_CONTROL_V1_PLAN.json'
PUBLIC = ROOT / 'bench/results/lfm3_continuation_control_v1_20261122_preflight.json'
SEEDS = (2323, 2324)
LIMIT = 180


def sources():
    return {str(p.relative_to(ROOT)): shared.sha(p) for p in (
        Path(__file__), PLAN, source.PUBLIC, Path(source.__file__),
        Path(prior.__file__), Path(cpu.__file__), Path(shared.__file__),
        ROOT / 'bench/test_lfm3_continuation_control.py')}


def payloads(originals):
    if len(originals) != 2:
        raise ValueError('Require exactly two public teacher contexts')
    rows = []
    for seed, order in zip(SEEDS, (('on', 'off'), ('off', 'on')), strict=True):
        for index, original in enumerate(originals, 1):
            for condition in order:
                value = copy.deepcopy(original)
                options = value.get('chat_template_kwargs')
                if options != {'enable_thinking': True, 'preserve_thinking': True}:
                    raise ValueError('Require the exact original reasoning settings')
                value.update(seed=seed, max_tokens=2048, cache_prompt=False, stream=False)
                value.pop('stream_options', None)
                value['chat_template_kwargs']['enable_thinking'] = condition == 'on'
                rows.append({'seed': seed, 'condition': condition, 'index': index, 'payload': value})
    return rows


def suffix_only(on, off):
    return on.endswith('<think>') and off == on + '</think>'


def exact_append(data):
    choices = data.get('choices', [])
    if len(choices) != 1 or choices[0].get('finish_reason') != 'tool_calls':
        return False
    calls = choices[0].get('message', {}).get('tool_calls', [])
    if len(calls) != 1 or calls[0].get('function', {}).get('name') != 'focus_list_append':
        return False
    try:
        args = calls[0]['function']['arguments']
        args = json.loads(args) if isinstance(args, str) else args
    except (TypeError, ValueError):
        return False
    return (isinstance(args, dict) and set(args) <= {'text', 'checked'} and
            args.get('text') == 'Archive note: `$(printf keep)`' and
            ('checked' not in args or args['checked'] is False))


def prepare(work, origin, model):
    if work.is_relative_to(ROOT):
        raise RuntimeError('Keep diagnostic artifacts outside the repository')
    original = shared.load(origin / 'manifest.json')
    if shared.sha(origin / 'manifest.json') != shared.load(source.PUBLIC)['manifest_sha256']:
        raise RuntimeError('Original public control commitment differs')
    selected = [r for r in original['requests'] if r['seed'] == 2319 and
                r['condition'] == 'deferred' and r['index'] in (3, 4)]
    if [r['index'] for r in selected] != [3, 4]:
        raise RuntimeError('Require exact public contexts in original order')
    for row in selected:
        if shared.sha(origin / row['file']) != row['sha256']:
            raise RuntimeError('Original public context changed')
    if shared.sha(model) != prior.MODEL_SHA:
        raise RuntimeError('Model bytes differ')
    props = cpu.api('props')
    if props != shared.load(origin / 'server-props.json'):
        raise RuntimeError('Original dedicated runtime differs')
    work.mkdir(mode=0o700)
    originals = [shared.load(origin / r['file']) for r in selected]
    shared.new_json(work / 'server-props.json', props)
    for index, value in enumerate(originals, 1):
        shared.new_json(work / f'original-{index}.json', value)
    variants = payloads(originals)
    checks = []
    for index in (1, 2):
        pair = {r['condition']: r['payload'] for r in variants if r['seed'] == SEEDS[0] and r['index'] == index}
        rendered = {arm: source.render(value) for arm, value in pair.items()}
        for arm, value in rendered.items():
            shared.new_json(work / f'cpu-{index}-{arm}.json', value)
        checks.append(suffix_only(rendered['on']['prompt'], rendered['off']['prompt']))
    if not all(checks) or cpu.api('props') != props:
        raise RuntimeError('Native rendered suffix-only intervention failed; no inference')
    rows = []
    for number, row in enumerate(variants, 1):
        path = work / f'request-{number:04d}.json'
        shared.new_json(path, row['payload'])
        rows.append({k: row[k] for k in ('seed', 'condition', 'index')} |
                    {'file': path.name, 'sha256': shared.sha(path)})
    shared.new_json(work / 'manifest.json', {
        'study': 'lfm3-continuation-control-v1', 'source_hashes': sources(),
        'prepared_at': shared.now(), 'requests': rows, 'native_suffix_only_checks': checks,
        'origin_manifest_path': str(origin / 'manifest.json'),
        'origin_manifest_sha256': shared.sha(origin / 'manifest.json'),
        'source_payloads': {str(origin / r['file']): r['sha256'] for r in selected},
        'model_path': str(model), 'model_sha256': prior.MODEL_SHA,
        'frozen_files': {p.name: shared.sha(p) for p in work.iterdir() if p.is_file()}})


def frozen(work, public=True):
    m = shared.load(work / 'manifest.json')
    if m['source_hashes'] != sources():
        raise RuntimeError('Frozen diagnostic sources changed')
    if public and shared.load(PUBLIC)['manifest_sha256'] != shared.sha(work / 'manifest.json'):
        raise RuntimeError('Public preflight differs')
    for name, digest in (m['source_payloads'] | {m['origin_manifest_path']: m['origin_manifest_sha256']}).items():
        if shared.sha(Path(name)) != digest:
            raise RuntimeError('Original source context changed')
    for name, digest in m['frozen_files'].items():
        if shared.sha(work / name) != digest:
            raise RuntimeError('Frozen payload or CPU evidence changed')
    expected = payloads([shared.load(work / f'original-{i}.json') for i in (1, 2)])
    if len(m['requests']) != len(expected):
        raise RuntimeError('Require all eight declared requests')
    for row, want in zip(m['requests'], expected, strict=True):
        if (any(row[k] != want[k] for k in ('seed', 'condition', 'index')) or
                shared.load(work / row['file']) != want['payload']):
            raise RuntimeError('Frozen order or request bytes differ')
    return m


def cleanup():
    started = time.monotonic()
    while True:
        remaining = 60 - (time.monotonic() - started)
        if remaining <= 0:
            return False, 'Bounded idle cleanup expired'
        try:
            if prior.idle(min(5, remaining)):
                return True, None
        except Exception as exc:
            return False, type(exc).__name__ + ': ' + str(exc)
        time.sleep(min(.1, max(0, 60 - (time.monotonic() - started))))


def collect(work):
    m = frozen(work)
    if shared.sha(Path(m['model_path'])) != m['model_sha256']:
        raise RuntimeError('Checkpoint changed')
    if subprocess.check_output(['git', 'status', '--porcelain', '--', *sources(), str(PUBLIC.relative_to(ROOT))], cwd=ROOT, text=True):
        raise RuntimeError('Commit sources and public preflight before inference')
    live = work / 'live';live.mkdir(mode=0o700)
    progress = {'phase': 'running', 'completed': 0, 'total': 8}
    def status(): (work / 'progress.json').write_text(json.dumps(progress) + '\n')
    status()
    records = []
    try:
        for number, row in enumerate(m['requests'], 1):
            frozen(work)
            if cpu.api('props') != shared.load(work / 'server-props.json') or not prior.idle():
                raise RuntimeError('Runtime drift or slot occupied; no reset/retry')
            identity = {k: row[k] for k in ('seed', 'condition', 'index')}
            shared.new_json(live / f'attempt-{number:04d}.json', identity)
            started = time.monotonic();error = None
            def deadline(_signum, _frame): raise TimeoutError('Full HTTP deadline exceeded')
            old_handler = signal.signal(signal.SIGALRM, deadline)
            signal.setitimer(signal.ITIMER_REAL, LIMIT)
            raw_path = live / f'response-{number:04d}.json'
            try:
                request = urllib.request.Request('http://127.0.0.1:8082/v1/chat/completions',
                    data=(work / row['file']).read_bytes(), headers={'Content-Type': 'application/json'})
                with raw_path.open('xb') as handle:
                    try:
                        with urllib.request.urlopen(request, timeout=LIMIT) as response:
                            while chunk := response.read1(65536): handle.write(chunk);handle.flush()
                    finally:
                        handle.flush();os.fsync(handle.fileno())
            except Exception as exc:
                error = type(exc).__name__ + ': ' + str(exc)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0);signal.signal(signal.SIGALRM, old_handler)
            request_s = time.monotonic() - started
            cleanup_start = time.monotonic();idle, cleanup_error = cleanup()
            record = identity | {'request_elapsed_s': request_s,
                'cleanup_elapsed_s': time.monotonic() - cleanup_start,
                'attempt_elapsed_including_cleanup_s': time.monotonic() - started,
                'cleanup_idle': idle, 'cleanup_error': cleanup_error, 'error': error,
                'response_sha256': shared.sha(raw_path) if raw_path.exists() else None,
                'response_bytes': raw_path.stat().st_size if raw_path.exists() else 0}
            shared.new_json(live / f'record-{number:04d}.json', record)
            records.append(record);progress['completed'] = len(records);status()
            if error or not idle: raise RuntimeError('Retained interrupted attempt or cleanup failure; stop without retry')
        frozen(work)
        if cpu.api('props') != shared.load(work / 'server-props.json'):
            raise RuntimeError('Final runtime drift')
        shared.new_json(live / 'complete.json', {'requests': 8, 'records_sha256': hashlib.sha256(
            json.dumps(records, sort_keys=True).encode()).hexdigest()})
        progress['phase'] = 'complete';status()
    except BaseException:
        progress['phase'] = 'stopped-preserve';status();raise


def analyze(work):
    m = frozen(work)
    if shared.load(work / 'progress.json') != {'phase': 'complete', 'completed': 8, 'total': 8}:
        raise RuntimeError('Require all eight terminal requests before analysis')
    records = [];observations = []
    for number, row in enumerate(m['requests'], 1):
        record = shared.load(work / 'live' / f'record-{number:04d}.json')
        raw = work / 'live' / f'response-{number:04d}.json'
        if record['response_sha256'] != shared.sha(raw) or not record['cleanup_idle'] or record['error']:
            raise RuntimeError('Retained response/cleanup evidence differs')
        records.append(record);data = shared.load(raw)
        choice = data['choices'][0];message = choice['message']
        observations.append({k: row[k] for k in ('seed', 'condition', 'index')} |
            {'exact_append': exact_append(data) if row['index'] == 1 else None,
             'finish_reason': choice.get('finish_reason'),
             'tool_names': [c.get('function', {}).get('name') for c in message.get('tool_calls', [])],
             'reasoning_characters': len(message['reasoning_content']) if isinstance(message.get('reasoning_content'), str) else None,
             'usage': data.get('usage'), 'timings': prior.validate_timings(data),
             'inclusive_elapsed_s': record['attempt_elapsed_including_cleanup_s']})
    complete = shared.load(work / 'live/complete.json')
    if complete != {'requests': 8, 'records_sha256': hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()}:
        raise RuntimeError('Terminal record commitment changed')
    summary = {}
    for arm in ('on', 'off'):
        rows = [r for r in observations if r['condition'] == arm]
        summary[arm] = {'requests': len(rows), 'exact_list_actions': sum(r['exact_append'] is True for r in rows),
            'list_action_denominator': 2,
            'inclusive_median_s': statistics.median(r['inclusive_elapsed_s'] for r in rows),
            'observed_generation_s': sum(r['timings']['predicted_ms'] for r in rows) / 1000,
            'observed_prefill_s': sum(r['timings']['prompt_ms'] for r in rows) / 1000,
            'length_capped': sum(r['finish_reason'] == 'length' for r in rows),
            'after_primary_next_tools': [r['tool_names'] for r in rows if r['index'] == 2]}
    on, off = summary['on'], summary['off']
    prioritize = (off['exact_list_actions'] == 2 and off['exact_list_actions'] >= on['exact_list_actions'] and
                  off['inclusive_median_s'] < on['inclusive_median_s'] and
                  off['observed_generation_s'] < on['observed_generation_s'] and off['length_capped'] == 0)
    return {'study': 'lfm3-continuation-control-v1', 'observations': observations, 'conditions': summary,
            'priority_gate_passed': prioritize,
            'generated_calls_executed': 0, 'release_qualified': False,
            'limitation': 'Eight fixed public teacher-history requests. Native-server-reported calls only; no independent parser replay, document execution, autonomous workflow or release qualification.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=('prepare', 'run', 'analyze'))
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--origin', type=Path)
    p.add_argument('--model', type=Path)
    args = p.parse_args();os.umask(0o077);work = args.work.resolve()
    if work.is_relative_to(ROOT): p.error('Keep artifacts outside the repository')
    if args.command == 'prepare':
        if not args.origin or not args.model: p.error('prepare requires --origin and --model')
        prepare(work, args.origin.resolve(), args.model.resolve())
    elif args.command == 'run': collect(work)
    else:
        result = analyze(work);shared.new_json(work / 'analysis-v1.json', result)
        print(json.dumps({'complete_requests': 8, 'release_qualified': False}))


if __name__ == '__main__': main()
