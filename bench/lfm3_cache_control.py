#!/usr/bin/env python3
"""Frozen public-context prompt-cache timing control, never a workflow score."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import subprocess
import time
import urllib.request

import wiki_campaign as shared

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'bench/LFM3_CACHE_CONTROL_V1_PLAN.md'
CONDITIONS = ('uncached', 'within_session')


def payload(original, condition, index):
    if condition not in CONDITIONS or index not in range(4):
        raise ValueError('Use the frozen two conditions and four contexts')
    value = copy.deepcopy(original)
    value.update(seed=2303, max_tokens=128, stream=False, cache_prompt=condition == 'within_session' and index > 0)
    value.pop('stream_options', None)
    return value


def prepare(work, cpu, model):
    if not PLAN.is_file():
        raise RuntimeError('Write the measurement plan before preparation')
    manifest = shared.load(cpu / 'manifest.json')
    if len(manifest['rows']) != 40 or not all(r['exact_documents'] for r in manifest['rows']):
        raise RuntimeError('Use the completed public scripted panel')
    trace = next(Path(r['trace_dir']) for r in manifest['rows'] if r['task_id'] == 'public-019' and r['condition'] == 'focus')
    work.mkdir(mode=0o700)
    requests = []
    for condition in CONDITIONS:
        for index in range(4):
            source = trace / f'request-{index + 1:04d}.json'
            target = work / f'{condition}-{index + 1}.json'
            shared.new_json(target, payload(shared.load(source), condition, index))
            requests.append({'condition': condition, 'index': index, 'file': target.name,
                             'sha256': shared.sha(target), 'cpu_request_sha256': shared.sha(source)})
    shared.new_json(work / 'server-props.json', shared.get_json('/props'))
    shared.new_json(work / 'manifest.json', {'schema_version': 1, 'prepared_at': shared.now(),
        'scope': 'Public teacher-history contexts; prompt-cache timing only, no task completion or answer accuracy endpoint.',
        'script_sha256': shared.sha(Path(__file__)), 'plan_sha256': shared.sha(PLAN), 'requests': requests,
        'cpu_manifest_sha256': shared.sha(cpu / 'manifest.json'), 'server_props_sha256': shared.sha(work / 'server-props.json'),
        'source_hashes': shared.sources(), 'checkpoint_sha256': shared.sha(model),
        'checkpoint_path': str(model.resolve()), 'checkpoint_bytes': model.stat().st_size,
        'checkpoint_mtime_ns': model.stat().st_mtime_ns,
        'seed': 2303, 'output_cap': 128, 'request_timeout_s': 120, 'planned_requests': 8})


def idle():
    slots = shared.get_json('/slots')
    if len(slots) != 1:
        raise RuntimeError('The dedicated single slot changed')
    return not slots[0]['is_processing']


def run(work):
    manifest = shared.load(work / 'manifest.json')
    if manifest['script_sha256'] != shared.sha(Path(__file__)) or manifest['plan_sha256'] != shared.sha(PLAN):
        raise RuntimeError('The frozen control changed')
    # Only named sources from the completed CPU preflight may be used.
    if manifest['source_hashes'] != shared.sources():
        raise RuntimeError('The shared source set changed')
    model = Path(manifest['checkpoint_path'])
    if (model.stat().st_size != manifest['checkpoint_bytes'] or model.stat().st_mtime_ns != manifest['checkpoint_mtime_ns'] or
            shared.sha(model) != manifest['checkpoint_sha256']):
        raise RuntimeError('The checkpoint changed')
    props = shared.get_json('/props')
    if props != shared.load(work / 'server-props.json'):
        raise RuntimeError('The dedicated runtime changed')
    for row in manifest['requests']:
        if shared.sha(work / row['file']) != row['sha256']:
            raise RuntimeError('A frozen request changed')
    changed = subprocess.check_output(['git', 'status', '--porcelain', '--',
        str(Path(__file__).relative_to(ROOT)), str(PLAN.relative_to(ROOT))], cwd=ROOT, text=True)
    if changed:
        raise RuntimeError('Commit the plan and control before inference')
    destination = work / 'live'
    destination.mkdir(mode=0o700)
    records = []
    try:
        for row in manifest['requests']:
            if not idle():
                raise RuntimeError('Exclusive slot unavailable; stop without retry')
            request = urllib.request.Request('http://127.0.0.1:8082/v1/chat/completions',
                data=(work / row['file']).read_bytes(), headers={'Content-Type': 'application/json'})
            started = time.monotonic()
            with urllib.request.urlopen(request, timeout=manifest['request_timeout_s']) as response:
                raw = response.read()
            tag = f"{row['condition']}-{row['index'] + 1}"
            with (destination / (tag + '-response.json')).open('xb') as handle:
                handle.write(raw)
            data = json.loads(raw)
            # A bounded completion may leave a very short server cleanup tail.
            deadline = time.monotonic() + 10
            while not idle():
                if time.monotonic() >= deadline:
                    raise RuntimeError('Slot cleanup did not finish; stop without retry')
                time.sleep(.1)
            shared.new_json(destination / (tag + '-slots.json'), shared.get_json('/slots'))
            timing = data.get('timings')
            if not timing or not data.get('choices'):
                raise RuntimeError('Missing complete response/timings; preserve attempt')
            record = {**row, 'elapsed_s': time.monotonic() - started, 'timings': timing,
                      'usage': data.get('usage'), 'finish_reason': data['choices'][0]['finish_reason']}
            records.append(record)
            with (destination / 'records.jsonl').open('a') as handle:
                handle.write(json.dumps(record) + '\n')
            print(json.dumps({'completed_requests': len(records), 'planned': 8}), flush=True)
        shared.new_json(destination / 'complete.json', {'completed_at': shared.now(), 'requests': len(records),
                        'records_sha256': shared.sha(destination / 'records.jsonl')})
    except BaseException as error:
        shared.new_json(destination / 'stopped.json', {'stopped_at': shared.now(), 'completed_requests': len(records), 'reason': str(error)})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'run'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--cpu', type=Path)
    parser.add_argument('--model', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    if args.command == 'prepare':
        if not args.cpu or not args.model:
            parser.error('prepare requires the completed public --cpu directory and --model file')
        prepare(work, args.cpu.resolve(), args.model.resolve())
    else:
        run(work)


if __name__ == '__main__':
    main()
