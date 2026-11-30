#!/usr/bin/env python3
"""Fresh archived-package comparison for the complete LFM3 workflow candidate."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import wiki_campaign as shared
import wiki_capture_audit
import wiki_eof_campaign as paired
import wiki_pilot as intake

PLAN = intake.ROOT / 'bench/LFM3_WIKI_CONTEXT_V1_PLAN.md'
SEEDS = (2311, 2312)


def literal(path, pattern):
    match = re.search(pattern, path.read_text())
    if not match:
        raise RuntimeError('Missing exact archived interface literal')
    return json.loads(match[1])


def compare_requests(a, b, control, candidate):
    """Only the two known initial framing changes are admitted, never arbitrary fields."""
    before, after = json.loads(a), json.loads(b)
    profiles = [p.parent / 'lfm3-focus-profile.ts' for p in (control, candidate)]
    old, new = [literal(p, r'const GUIDANCE = (".*");') for p in profiles]
    hits = 0
    for message in after['messages']:
        if message['role'] == 'system' and isinstance(message['content'], str) and message['content'].endswith('\n\n' + new):
            message['content'] = message['content'][:-len(new)] + old
            hits += 1
    old_description, new_description = [literal(p.parent / 'lfm3-focus.ts', r'return \{ name: "md_focus", description: (".*"),\s*\n') for p in (control, candidate)]
    targets = [t['function'] for t in after['tools'] if t['function']['name'] == 'md_focus']
    if hits != 1 or len(targets) != 1 or targets[0]['description'] != new_description:
        raise RuntimeError('Initial candidate framing differs from its exact archive literals')
    targets[0]['description'] = old_description
    if before != after:
        raise RuntimeError('First requests differ beyond the two preregistered package literals')


def extend_parser(args, config):
    # Read-only archive engine on a public copy. No private reference, rubric or
    # teacher argument is used to construct the new required-choice schema.
    with tempfile.TemporaryDirectory(prefix='incise-context-parser-') as folder:
        cwd = Path(folder).resolve()
        shutil.copyfile(intake.ROOT / 'bench/synthetic/lfm3-fresh-v1/cedar-operations.md', cwd / 'handbook.md')
        program = '''import {execFile} from 'node:child_process'; import {promisify} from 'node:util';
import {pathToFileURL} from 'node:url';
const [entry,binary,cwd]=process.argv.slice(1);
const {Lfm3Focus}=await import(pathToFileURL(entry.replace(/index.ts$/, 'lfm3-focus.ts')).href);
const run=promisify(execFile); const exec=async(c,a)=>{try{return {...await run(c,a),code:0,killed:false}}catch(e){return {stdout:e.stdout??'',stderr:e.stderr??'',code:e.code??1,killed:false}}};
const engine=new Lfm3Focus(exec,binary); await engine.focusTool(cwd).execute({path:'handbook.md',kind:'list'});
const tool=engine.tools()[0]; if(tool.name!=='focus_select')throw Error('No required choice');
process.stdout.write(JSON.stringify({name:tool.name,description:tool.description,parameters:tool.parameters}));'''
        schema = json.loads(subprocess.check_output(['node', '--experimental-strip-types', '--input-type=module', '-e', program, str(args.package), str(args.binary), str(cwd)], text=True))
    payload = copy.deepcopy(config['cases'][0]['payload'])
    payload['tools'] = [{'type': 'function', 'function': schema}]
    candidate = schema['parameters']['properties']['candidate']['enum'][-1]
    call = {'name': 'focus_select', 'arguments': {'candidate': candidate}}
    config['cases'].append({'id': 'public-required-choice', 'payload': payload,
        'raw': '<think>Ready.</think><tool_call>\n<function=focus_select>\n<parameter=candidate>\n' + candidate + '\n</parameter>\n</function>\n</tool_call>\n', 'delivered_calls': [call]})
    return config


def study(args):
    return paired.Study(args.conditions, SEEDS, PLAN,
        ('bench/wiki_context_campaign.py', 'bench/wiki_capture_audit.py', 'bench/wiki_capture_audit.mjs', 'bench/wiki_review.py'),
        compare_requests=lambda a, b: compare_requests(a, b, args.control_package, args.package),
        extend_parser=extend_parser, replay=wiki_capture_audit.replay_stage)


def prepare(args):
    previous, pack = intake.load_prepared(args.previous)
    intake.verify_source(args.previous)
    progress = shared.load(args.previous / 'progress.json')
    if progress.get('phase') != 'awaiting_blinded_review' or progress.get('completed') != 40:
        raise RuntimeError('The previous full stage must be terminal and reviewed')
    review = args.previous / 'reviews/2307/review-v1'
    if not all((review / name).is_file() for name in ('facts-sealed.json', 'policy-sealed.json')):
        raise RuntimeError('Seal the previous factual and policy review before a new study')
    if subprocess.check_output(['date', '+%F'], text=True).strip() != pack['stamp_date']:
        raise RuntimeError('Original dated intake is no longer current; preserve it and review a newly dated intake')
    intake.prepare(Path(previous['source_root']), args.previous / 'tasks.json', args.work)
    old = shared.load(args.previous / 'ideal-calls.json')
    shared.new_json(args.work / 'ideal-calls.json', {t['id']: {c: old[t['id']]['full'] for c in args.conditions} for t in pack['tasks']})
    shared.new_json(args.work / 'predecessor.json', {'intake_commitment': intake.commitment(args.previous),
        'facts_sealed_sha256': shared.sha(review / 'facts-sealed.json'), 'policy_sealed_sha256': shared.sha(review / 'policy-sealed.json'),
        'prompt_pack_sha256': shared.sha(args.previous / 'tasks.json'),
        'scope': 'All original prompts, references, requirements, categories and source bytes retained. Both package arms are collected anew.'})
    print(json.dumps({'prepared': True, 'tasks': len(pack['tasks']), 'model_inference': False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'cpu', 'freeze', 'run'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--name', default='cpu-v1')
    parser.add_argument('--seed', type=int, default=SEEDS[0])
    for name in ('binary', 'package', 'control-package', 'sdk', 'probe', 'model'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    args.work = args.work.resolve()
    for name in ('binary', 'package', 'control_package', 'sdk', 'probe', 'model'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    args.conditions = {name: {'focus': True, 'read_status': 'plain', 'integration': 'package', 'navigation': 'default', 'package': str(package)}
                       for name, package in (('baseline', args.control_package), ('candidate', args.package))}
    args.cache_policy, args.capture_audit = 'within-session', 'terminal-v1'
    os.umask(0o077)
    if Path(args.name).name != args.name or args.name.startswith('.'):
        parser.error('Use a new simple CPU preflight name')
    if args.command == 'prepare' and not args.previous:
        parser.error('prepare requires the completed predecessor')
    try:
        if args.command == 'prepare': prepare(args)
        else: {'cpu': paired.cpu, 'freeze': paired.freeze, 'run': paired.collect}[args.command](args, study(args))
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(2, 'Context campaign stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
