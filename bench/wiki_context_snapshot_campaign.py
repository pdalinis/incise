#!/usr/bin/env python3
"""Context-v2: unchanged original tasks, pinned packages, immutable archived source."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess

import wiki_campaign as shared
import wiki_context_campaign as original
import wiki_eof_campaign as paired
import wiki_pilot as intake

PLAN = intake.ROOT / 'bench/LFM3_WIKI_CONTEXT_V2_PLAN.md'
SEEDS = (2313, 2314)


def archive_source(previous, work):
    manifest, pack = intake.load_prepared(previous)
    # load_prepared verifies every sealed byte and rejects added files/links.
    # The mutable upstream is deliberately not the successor's source.
    source = work.with_name(work.name + '-source')
    if source.exists() or source.is_symlink():
        raise RuntimeError('Never replace or reuse a source archive')
    shutil.copytree(previous / 'snapshot', source, symlinks=True)
    expected = {n: e['sha256'] for n, e in manifest['files'].items()}
    if intake.tree_hashes(source) != expected:
        raise RuntimeError('Archived original source bytes changed')
    for path in source.rglob('*'):
        if path.is_file(): path.chmod(0o400)
    for path in sorted(source.rglob('*'), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir(): path.chmod(0o500)
    source.chmod(0o500)
    return source, manifest, pack


def prepare(args):
    closure = args.previous / 'live/2311/administrative-closure.json'
    closed = shared.load(closure)
    if closed.get('efficacy_estimate_eligible') is not False or closed.get('resume_authorized') is not False or closed.get('model_outcomes_reviewed') is not False:
        raise RuntimeError('Close the interrupted predecessor without efficacy review or restart')
    _, pack = intake.load_prepared(args.previous)
    if subprocess.check_output(['date', '+%F'], text=True).strip() != pack['stamp_date']:
        raise RuntimeError('The original dated intake is no longer current')
    source, manifest, pack = archive_source(args.previous, args.work)
    intake.prepare(source, args.previous / 'tasks.json', args.work)
    if intake.commitment(args.work)['snapshot_commitment'] != manifest['snapshot_digest']:
        raise RuntimeError('The successor must retain every original source byte')
    if shared.load(args.work / 'tasks.json') != shared.load(args.previous / 'tasks.json'):
        raise RuntimeError('The original task pack changed')
    scripts = shared.load(args.previous / 'ideal-calls.json')
    shared.new_json(args.work / 'ideal-calls.json', scripts)
    shared.new_json(args.work / 'predecessor.json', {'intake_commitment': intake.commitment(args.previous),
        'closure_sha256': shared.sha(closure), 'previous_campaign_sha256': shared.sha(args.previous / 'campaign-manifest.json'),
        'source_policy': 'Read-only archive of the sealed original snapshot; byte checks before/after every session target this archive, not the changing live wiki.',
        'all_original_source_bytes_retained': True, 'all_original_task_data_retained': True,
        'historical_model_rows_reused': 0})
    print(json.dumps({'prepared': True, 'tasks': len(pack['tasks']), 'documents': len(manifest['files']), 'original_bytes_unchanged': True, 'model_inference': False}))


def study(args):
    spec = original.study(args)
    return replace(spec, seeds=SEEDS, plan=PLAN,
                   additional_sources=(*spec.additional_sources, 'bench/wiki_context_snapshot_campaign.py', str(original.PLAN.relative_to(intake.ROOT))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'cpu', 'freeze', 'run'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--name', default='cpu-v1')
    parser.add_argument('--seed', type=int, default=SEEDS[0])
    for name in ('binary', 'package', 'control-package', 'sdk', 'probe', 'model'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args(); args.work = args.work.resolve()
    for name in ('binary', 'package', 'control_package', 'sdk', 'probe', 'model'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    args.conditions = {name: {'focus': True, 'read_status': 'plain', 'integration': 'package', 'navigation': 'default', 'package': str(package)}
                       for name, package in (('baseline', args.control_package), ('candidate', args.package))}
    args.cache_policy, args.capture_audit = 'within-session', 'terminal-v1'
    os.umask(0o077)
    if Path(args.name).name != args.name or args.name.startswith('.'):
        parser.error('Use a new simple CPU preflight name')
    if args.command == 'prepare' and not args.previous:
        parser.error('prepare requires the closed predecessor')
    try:
        if args.command == 'prepare': prepare(args)
        else: {'cpu': paired.cpu, 'freeze': paired.freeze, 'run': paired.collect}[args.command](args, study(args))
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(2, 'Snapshot context campaign stopped: ' + str(error) + '\n')


if __name__ == '__main__': main()
