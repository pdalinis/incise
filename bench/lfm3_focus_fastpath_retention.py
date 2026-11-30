#!/usr/bin/env python3
"""CPU-only retention of the full previously supported LFM3 fast-path population.

Uses saved public response wires and teacher calls. No live provider exists in
the worker. Unsupported fallbacks intentionally have a new focus interface and
are listed as outside equivalence, never silently counted as passing.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys

import lfm3_guidance_equivalence as prior
import wiki_campaign as shared

ROOT = shared.ROOT


def select_cases(manifest):
    selected, outside = [], []
    for case in prior.cases(manifest):
        supported = manifest['targets'][prior.measured.CONDITIONS[1]][case['task']['id']] is not None
        if case['kind'] in ('recorded-wire', 'other-profile') or case['kind'] == 'ideal-calls' and supported:
            selected.append(case)
        else:
            outside.append({'id': case['id'], 'kind': case['kind'],
                            'reason': 'Unsupported fallback interface changes under focus; fresh workflow measurement is required.'})
    if len(selected) + len(outside) != 58:
        raise RuntimeError('The complete historical CPU population changed')
    return selected, outside


def source_hashes():
    paths = {Path(__file__).resolve(), ROOT / 'bench/lfm3_package_extension.ts', ROOT / 'bench/pi_trial.mjs',
             ROOT / 'bench/lfm3_diagnostic_trial.mjs', ROOT / 'bench/lfm3_read_gate_equivalence_trial.mjs'}
    for module in list(sys.modules.values()):
        filename = getattr(module, '__file__', None)
        if filename:
            path = Path(filename).resolve()
            if path.is_relative_to(ROOT / 'bench') and path.suffix == '.py': paths.add(path)
    return {str(path.relative_to(ROOT)): shared.sha(path) for path in sorted(paths)}


def actor(args, case, label, entry, manifest):
    measured = prior.measured
    task = case['task']
    with measured.base.collector(), measured.d.original.trial_sandbox() as sandbox:
        destination = measured.d.original.copy_fixture(sandbox, task)
        trace = args.work / 'traces' / case['id'] / label
        trace.mkdir(parents=True, mode=0o700)
        request = measured.d.worker_request(args, sandbox, task, measured.CONDITIONS[1], case['seed'],
                                            fixture=str(destination), traceDir=str(trace))
        request.update(case['request_extra'])
        request['extension'] = str(ROOT / 'bench/lfm3_package_extension.ts')
        request['tools'] = list(dict.fromkeys([*request['tools'], 'md_focus', 'incise_standard', 'focus_*']))
        env = measured.d.worker_environment(args, sandbox, task, 'lfm3-routed')
        env.update(INCISE_PROFILE=case.get('profile', 'lfm3-routed'), INCISE_LFM3_PACKAGE_EXTENSION=str(entry),
                   INCISE_LFM3_FOCUS='1' if label == 'focus-package' else '0', INCISE_LFM3_NAVIGATION='bounded')
        process = subprocess.run([args.node, str(ROOT / 'bench/lfm3_read_gate_equivalence_trial.mjs')],
            input=json.dumps(request), text=True, capture_output=True, env=env, timeout=180)
        (trace / 'stdout.txt').write_text(process.stdout);(trace / 'stderr.txt').write_text(process.stderr)
        shared.new_json(trace / 'input.json', request)
        records = [line.removeprefix('PI_BENCH_RESULT=') for line in process.stdout.splitlines() if line.startswith('PI_BENCH_RESULT=')]
        if process.returncode or len(records) != 1:
            raise RuntimeError('Retain failed CPU worker traces: ' + str(trace))
        result = json.loads(records[0])
        shared.new_json(trace / 'result.json', result)
        turns = [shared.load(path) for path in sorted(trace.glob('turn-*.json'))]
        if result.get('error') or result.get('capped') or any(turn['off_target_files'] or turn['fixture_missing'] for turn in turns):
            raise RuntimeError('CPU replay failed or left fixture confinement')
        document = destination.read_bytes()
        if case['kind'] == 'recorded-wire':
            if document.decode() != case['original_document'] or prior.normalized_result(result) != case['original_result']:
                raise RuntimeError('Recorded-wire outcome differs from the retained original')
        if case['kind'] == 'ideal-calls':
            target = manifest['targets'][measured.CONDITIONS[1]][task['id']]
            results = result['tool_results']
            blocked = [row for row in results if row['name'] in ('read', 'edit', 'write') and row['is_error']]
            if len(blocked) != 3 or any('not found' not in row['content'].lower() for row in blocked):
                raise RuntimeError('Pending-route native gate changed')
            successes = [row for row in results if row['name'] == target and not row['is_error']]
            capsule = manifest['capsules'][measured.base.capsule_key(task['id'], measured.CONDITIONS[1])]
            if len(successes) != 1 or successes[0]['details']['resolvedArguments'] != capsule['resolved_arguments']:
                raise RuntimeError('Fast-path resolution changed')
            if measured.base.is_read(task) and successes[0]['details'].get('report') != capsule['report']:
                raise RuntimeError('Exact table report changed')
            if results[-1]['name'] != 'read' or results[-1]['is_error']:
                raise RuntimeError('Post-success native read restoration changed')
            if 'expected_document' in task and document.decode() != task['expected_document']:
                raise RuntimeError('Teacher document differs from the original golden')
        subprocess.run([str(args.binary), 'check', str(destination), '--json'], check=True, stdout=subprocess.DEVNULL)
        return {'requests': [path.read_bytes() for path in sorted(trace.glob('request-*.json'))],
                'result': prior.normalized_result(result), 'document': document}


def run(args):
    args.work.mkdir(mode=0o700)
    manifest_path = Path(str(prior.SOURCE) + '_manifest.json')
    manifest = shared.load(manifest_path)
    prior.measured.TARGETS.update(manifest['targets'])
    if shared.sha(args.binary) != manifest['binary_sha256']:
        raise RuntimeError('Use the exact historical CLI for recorded outcome equality')
    selected, outside = select_cases(manifest)
    shared.new_json(args.work / 'population.json', {'selected': [{'id': case['id'], 'kind': case['kind']} for case in selected], 'outside_equivalence': outside})
    sources = source_hashes()
    packages = {name: shared.package_files(entry) for name, entry in [('reference', args.reference), ('focus-package', args.candidate)]}
    rows = []
    with (args.work / 'comparisons.jsonl').open('x') as handle:
        for case in selected:
            before = actor(args, case, 'reference', args.reference, manifest)
            after = actor(args, case, 'focus-package', args.candidate, manifest)
            equal = {'provider_requests_equal': before['requests'] == after['requests'],
                     'tool_model_results_equal': before['result'] == after['result'], 'document_equal': before['document'] == after['document']}
            row = {'id': case['id'], 'kind': case['kind'], **equal, 'provider_request_pairs': len(before['requests'])}
            handle.write(json.dumps(row) + '\n');handle.flush();os.fsync(handle.fileno())
            rows.append(row)
            if not all(equal.values()): raise RuntimeError('Retain wrapper/package mismatch and both traces')
            print(json.dumps({'retained_cases': len(rows), 'total': len(selected), 'model_inference': False}), flush=True)
    if source_hashes() != sources or any(shared.package_files(entry) != packages[name] for name, entry in [('reference', args.reference), ('focus-package', args.candidate)]):
        raise RuntimeError('A CPU source or package changed during replay')
    shared.new_json(args.work / 'summary.json', {'schema_version': 1, 'model_inference': False, 'cases': len(rows),
        'sdk_sessions': 2 * len(rows), 'provider_request_pairs': sum(row['provider_request_pairs'] for row in rows),
        'all_equal': True, 'case_groups': dict(Counter(row['kind'] for row in rows)), 'outside_equivalence': outside,
        'source_hashes': sources, 'package_files': packages, 'cli_sha256': shared.sha(args.binary),
        'historical_manifest_sha256': shared.sha(manifest_path), 'comparisons_sha256': shared.sha(args.work / 'comparisons.jsonl'),
        'limitation': 'Exact CPU replay of previously supported fast paths and other-profile controls. Unsupported/lifecycle fallback interfaces still require their new workflow tests; no model efficacy or latency is inferred.'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--node', default='node')
    parser.add_argument('--endpoint', default='http://127.0.0.1:8082/v1')
    args = parser.parse_args()
    for name in ('work', 'reference', 'candidate', 'binary'): setattr(args, name, getattr(args, name).resolve())
    os.umask(0o077)
    try:
        run(args)
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(2, 'Fast-path retention stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
