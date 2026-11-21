#!/usr/bin/env python3
"""Compare the wrapper and extracted package on the full sealed wiki teacher panel.

Scripted SDK exchanges only; no live provider or private content is published.
The destination is exclusive and failed attempts must be retained.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

import wiki_campaign as shared
import wiki_pilot as intake


def provider_requests(trace):
    return [path.read_bytes() for path in sorted(trace.glob('request-*.json'))]


def tool_results(result):
    return [{key: row[key] for key in ('name', 'is_error', 'content', 'details') if key in row}
            for row in result['tool_results']]


def run(args):
    previous, pack = intake.load_prepared(args.previous)
    intake.verify_source(args.previous)
    if subprocess.check_output(['date', '+%F'], text=True).strip() != pack['stamp_date']:
        raise RuntimeError('The unchanged dated intake is no longer current')
    intake.prepare(Path(previous['source_root']), args.previous / 'tasks.json', args.work)
    scripts = shared.load(args.previous / 'ideal-calls.json')
    # EOF studies use plain/eof labels; their teachers are identical. Never
    # sample or copy inference outcomes from a historical stage.
    def calls(task):
        variants = scripts[task['id']]
        if 'focus' in variants:
            return variants['focus']
        if not all(value == variants['plain'] for value in variants.values()):
            raise RuntimeError('The historical teacher variants differ')
        return variants['plain']

    directory = args.work / 'cpu-v1'
    directory.mkdir(mode=0o700)
    sources = {**shared.sources(), 'bench/wiki_package_equivalence.py': shared.sha(Path(__file__))}
    packages = {name: shared.package_files(path) for name, path in
                [('wrapper', args.wrapper_package), ('package', args.installed_package)]}
    baseline = {name: entry['sha256'] for name, entry in previous['files'].items()}
    args.conditions = {
        'wrapper': {'focus': True, 'read_status': 'plain', 'integration': 'wrapper'},
        'package': {'focus': True, 'read_status': 'plain', 'integration': 'package'}}
    args.cache_policy = 'within-session'
    rows = []
    with shared.lock(args.work):
        for task in pack['tasks']:
            pair = {}
            for condition, package in [('wrapper', args.wrapper_package), ('package', args.installed_package)]:
                args.package = package
                trace = directory / 'traces' / task['id'] / condition
                row, result = shared.invoke(args, task, condition, trace, 2307, True, calls(task))
                if (result.get('error') or result['timed_out'] or result['capped'] or
                        any(turn.get('error') for turn in result['turns']) or
                        any(tool['is_error'] for tool in result['tool_results']) or
                        row['files'] != {**baseline, **task['expected_files']}):
                    raise RuntimeError('A full SDK teacher workflow failed; preserve this attempt')
                pair[condition] = (trace, result)
                rows.append(row)
                shared.progress(args.work, phase='package_equivalence_cpu', completed=len(rows), total=40)
            a, b = pair['wrapper'], pair['package']
            if provider_requests(a[0]) != provider_requests(b[0]):
                raise RuntimeError('Wrapper/package provider payloads differ; preserve both traces')
            if tool_results(a[1]) != tool_results(b[1]):
                raise RuntimeError('Wrapper/package tool results differ; preserve both traces')
            if a[1]['final_files'] != b[1]['final_files']:
                raise RuntimeError('Wrapper/package final documents differ')
            print(json.dumps({'equivalent_pairs': len(rows) // 2, 'total_pairs': 20, 'model_inference': False}), flush=True)
        if shared.sources() != {key: value for key, value in sources.items() if key != 'bench/wiki_package_equivalence.py'}:
            raise RuntimeError('Shared sources changed during the preflight')
        if shared.sha(Path(__file__)) != sources['bench/wiki_package_equivalence.py']:
            raise RuntimeError('The equivalence driver changed during the preflight')
        for name, path in [('wrapper', args.wrapper_package), ('package', args.installed_package)]:
            if shared.package_files(path) != packages[name]:
                raise RuntimeError('A package changed during the preflight')
        shared.new_json(directory / 'manifest.json', {
            'schema_version': 1, 'completed_at': shared.now(), 'model_inference': False,
            'sessions': 40, 'equivalent_pairs': 20, 'rows': rows, 'source_hashes': sources,
            'packages': packages, 'binary_sha256': shared.sha(args.binary), 'sdk_sha256': shared.sha(args.sdk),
            'intake_commitment': intake.commitment(args.work),
            'equivalence': ['all provider request bytes', 'tool names/errors/content/details', 'complete final file maps'],
            'limitation': 'Scripted calls establish installed-package equivalence on the frozen teacher workflows, not model efficacy or untested lifecycle branches.'})
        shared.progress(args.work, phase='package_equivalence_complete', completed=40, total=40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('previous', 'work', 'binary', 'sdk', 'wrapper-package', 'installed-package'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        setattr(args, name, value.resolve())
    os.umask(0o077)
    try:
        run(args)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, 'Package equivalence stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
