#!/usr/bin/env python3
"""Full original-population comparison of packaged LFM3 navigation guidance."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import re
import subprocess

import wiki_campaign as shared
import wiki_eof_campaign as paired
import wiki_pilot as intake

CONDITIONS = {
    'full': {'focus': True, 'read_status': 'plain', 'integration': 'package', 'navigation': 'default'},
    'bounded': {'focus': True, 'read_status': 'plain', 'integration': 'package', 'navigation': 'bounded'}}
SEEDS = (2307, 2308)
PLAN = intake.ROOT / 'bench/LFM3_WIKI_NAVIGATION_V1_PLAN.md'


def guidance(path):
    match = re.search(r'^export const LFM3_NAVIGATION_GUIDANCE = (".*");$', path.read_text(), re.M)
    if not match:
        raise RuntimeError('The package has no pinned bounded-navigation guidance')
    return json.loads(match[1])


def study():
    return paired.Study(CONDITIONS, SEEDS, PLAN, ('bench/wiki_navigation_campaign.py',),
                        guidance(intake.ROOT / 'plugins/pi/extension/lfm3-focus-profile.ts'))


def bounded_teacher(calls, prompt):
    calls = copy.deepcopy(calls)
    if not calls or calls[0] != {'name': 'read', 'arguments': {'path': 'INDEX.md'}}:
        raise RuntimeError('Teachers must begin with the unchanged root-index read')
    calls[0]['arguments']['limit'] = 20
    # CPU ceiling only: query words are taken from the original user request,
    # never from target filenames, rubrics, source metadata or goldens.
    terms = list(dict.fromkeys(word.lower() for word in re.findall(r'[A-Za-z][A-Za-z0-9_-]{3,}', prompt)))[:8]
    if not terms:
        raise RuntimeError('No original-request words for the scripted index query')
    calls.insert(1, {'name': 'search_files', 'arguments': {
        'target': 'content', 'path': 'INDEX.md', 'pattern': '|'.join(terms), 'limit': 20}})
    return calls


def prepare(args):
    previous, pack = intake.load_prepared(args.previous)
    intake.verify_source(args.previous)
    closure = args.previous / 'live/2305/closure.json'
    if not closure.is_file():
        raise RuntimeError('Preserve and close the predecessor before creating a fresh study')
    if subprocess.check_output(['date', '+%F'], text=True).strip() != pack['stamp_date']:
        raise RuntimeError('The unchanged dated intake is no longer current')
    intake.prepare(Path(previous['source_root']), args.previous / 'tasks.json', args.work)
    old = shared.load(args.previous / 'ideal-calls.json')
    scripts = {}
    for task in pack['tasks']:
        variants = old[task['id']]
        if not all(value == variants['plain'] for value in variants.values()):
            raise RuntimeError('The predecessor teachers differ')
        scripts[task['id']] = {'full': variants['plain'], 'bounded': bounded_teacher(variants['plain'], task['prompt'])}
    shared.new_json(args.work / 'ideal-calls.json', scripts)
    shared.new_json(args.work / 'predecessor.json', {
        'intake_commitment': intake.commitment(args.previous), 'closed_stage_sha256': shared.sha(closure),
        'prompt_pack_sha256': shared.sha(args.previous / 'tasks.json'),
        'scope': 'All original prompts, references, source bytes and categories retained; no historical inference outcomes reused.'})
    print(json.dumps({'prepared': True, 'tasks': len(pack['tasks']), 'conditions': list(CONDITIONS), 'model_inference': False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'cpu', 'freeze', 'run'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--name', default='cpu-v1')
    parser.add_argument('--seed', type=int, default=SEEDS[0])
    for name in ('binary', 'package', 'sdk', 'probe', 'model'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.conditions, args.cache_policy = CONDITIONS, 'within-session'
    os.umask(0o077)
    if Path(args.name).name != args.name or args.name.startswith('.'):
        parser.error('Use a new simple CPU preflight name')
    if args.command == 'prepare' and not args.previous:
        parser.error('prepare requires --previous')
    try:
        spec = study()
        if guidance(args.package.parent / 'lfm3-focus-profile.ts') != spec.first_request_suffix:
            raise RuntimeError('The installed package navigation guidance differs from source')
        if args.command == 'prepare':
            prepare(args)
        else:
            {'cpu': paired.cpu, 'freeze': paired.freeze, 'run': paired.collect}[args.command](args, spec)
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(2, 'Navigation campaign stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
