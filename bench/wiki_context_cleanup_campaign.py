#!/usr/bin/env python3
"""Context-v3: unchanged workflow comparison with accounted bounded cleanup."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import stat
import subprocess

import wiki_campaign as shared
import wiki_context_snapshot_campaign as original
import wiki_eof_campaign as paired
import wiki_pilot as intake

PLAN = intake.ROOT / 'bench/LFM3_WIKI_CONTEXT_V3_PLAN.md'
SEEDS = (2315, 2316)


def archive_guard(work):
    manifest = intake.verify_source(work)
    root = Path(manifest['source_root'])
    if root.resolve(strict=True) != root or root.is_symlink() or not root.is_dir():
        raise RuntimeError('Source archive root changed')
    actual = {}
    for path in (root, *root.rglob('*')):
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise RuntimeError('Source archive contains a link or special file')
        if mode & 0o222:
            raise RuntimeError('Source archive became writable')
        if stat.S_ISREG(mode):
            actual[path.relative_to(root).as_posix()] = shared.sha(path)
    if actual != {n: e['sha256'] for n, e in manifest['files'].items()}:
        raise RuntimeError('Source archive contains changed or extra files')


def prepare(args):
    closure = args.previous / 'live/2313/administrative-closure.json'
    closed = shared.load(closure)
    if (closed.get('status') != 'administratively_stopped' or closed.get('resume_authorized') is not False or
            closed.get('model_outcomes_reviewed') is not False or closed.get('efficacy_estimate_eligible') is not False):
        raise RuntimeError('Require the closed, unreviewed context-v2 predecessor')
    manifest, pack = intake.load_prepared(args.previous)
    if shared.sha(args.previous / 'campaign-manifest.json') != closed['campaign_sha256']:
        raise RuntimeError('Closed predecessor identity changed')
    if subprocess.check_output(['date', '+%F'], text=True).strip() != pack['stamp_date']:
        raise RuntimeError('The original dated intake is no longer current')
    source, _, _ = original.archive_source(args.previous, args.work)
    intake.prepare(source, args.previous / 'tasks.json', args.work)
    if intake.commitment(args.work)['snapshot_commitment'] != manifest['snapshot_digest'] or shared.load(args.work / 'tasks.json') != pack:
        raise RuntimeError('Original source bytes or task pack changed')
    shared.new_json(args.work / 'ideal-calls.json', shared.load(args.previous / 'ideal-calls.json'))
    shared.new_json(args.work / 'predecessor.json', {
        'intake_commitment': intake.commitment(args.previous), 'closure_sha256': shared.sha(closure),
        'previous_campaign_sha256': closed['campaign_sha256'], 'historical_model_rows_reused': 0,
        'all_original_source_bytes_retained': True, 'all_original_task_data_retained': True,
        'cancellation_probe_sha256': shared.sha(intake.ROOT / 'bench/results/lfm3_cancellation_probe_v2_20261121.json'),
        'source_policy': 'Fresh read-only archive of the exact sealed original snapshot, with complete file-map and mode guards.'})
    archive_guard(args.work)
    print(json.dumps({'prepared': True, 'tasks': len(pack['tasks']), 'documents': len(manifest['files']),
                      'original_bytes_unchanged': True, 'model_inference': False}))


def study(args):
    spec = original.study(args)
    return replace(spec, seeds=SEEDS, plan=PLAN, slot_cleanup_seconds=60, record_slot_cleanup=True, source_guard=archive_guard,
                   additional_sources=(*spec.additional_sources, 'bench/wiki_context_cleanup_campaign.py',
                       'bench/test_wiki_context_cleanup_campaign.py', str(original.PLAN.relative_to(intake.ROOT)),
                       'bench/LFM3_CANCELLATION_PROBE_V1_PLAN.json', 'bench/LFM3_CANCELLATION_PROBE_V2_PLAN.json',
                       'bench/results/lfm3_cancellation_probe_v2_20261121.json'))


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
        parser.exit(2, 'Cleanup context campaign stopped: ' + str(error) + '\n')


if __name__ == '__main__': main()
