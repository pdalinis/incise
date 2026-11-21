#!/usr/bin/env python3
"""Build the frozen public workflow panel and run scripted, network-free ceilings.

This is independent of the private campaign driver. It never starts inference,
reads a private wiki, or rewrites the frozen prompt/fixture population.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import incise_ops
import wiki_campaign as shared

ROOT = Path(__file__).resolve().parent.parent
POPULATION = ROOT / 'bench/lfm3_focus_public_tasks_v1.json'
DOCUMENTS = {
    'atlas': ('atlas-registry.md', 'Atlas service registry'),
    'cedar': ('cedar-operations.md', 'Cedar operations handbook'),
    'fern': ('fern-releases.md', 'Fern release handbook'),
}
ROOT_RULES = (
    'Read INDEX.md first to discover the requested documents. Read docs/AGENTS.md '
    'before editing anything in docs/. Use Incise semantic operations for existing '
    'tables, lists, sections, and YAML frontmatter. Inspect the relevant structure '
    'before editing it. Native edit is for prose corrections only; write creates '
    'new files only. Preserve unrelated bytes, nesting, escaped cells, and metadata '
    'types. Do not guess an unspecified target or perform unrequested repairs. '
    'After a semantic mutation, run the checker when the host offers it; otherwise '
    'the host records an independent incise check report. Treat manual findings as '
    'reports, and apply explicit repairs only when the user requested that operation.'
)
DOMAIN_RULES = (
    'For each content file changed, call date for today before writing an update '
    'stamp. Add exactly one <!-- updated YYYY-MM-DD --> paragraph to the main '
    'document heading\'s own body, above its first subsection. The main headings '
    'are Atlas service registry, Cedar operations handbook, and Fern release '
    'handbook. Keep this stamp outside any subsection whose exact body was '
    'requested. Use a semantic section append for the stamp. Do not stamp '
    'unchanged files or instruction/index files. Ask for clarification and make '
    'no changes when the requested heading is unspecified.'
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, indent=2)
        handle.write('\n')


def files(root):
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def population():
    data = load(POPULATION)
    for name, digest in data['fixture_sha256'].items():
        if sha(ROOT / name) != digest:
            raise RuntimeError('A frozen public source fixture changed: ' + name)
    if len(data['tasks']) != 20 or len({t['id'] for t in data['tasks']}) != 20:
        raise RuntimeError('The public panel must retain all twenty frozen requests')
    return data


def operation(document, name, **args):
    return {'path': f'docs/{document}.md', 'operation': name, 'arguments': args}


def task_operations():
    table = lambda heading: {'table': {'heading': heading}}
    listing = lambda heading: {'list': {'heading': heading}}
    section = lambda heading: {'section': {'heading': heading}}
    op = operation
    return [
        [op('cedar', 'table-add-row', **table('Hosts'), values=['willow-4', 'eu-west-1', 'c7g.large'])],
        [op('cedar', 'table-update-cell', **table('Hosts'), where={'Host': 'moss-2'}, column='Size', value='c7g.large')],
        [op('atlas', 'table-delete-row', **table('Components'), where={'Component': 'old-bridge'})],
        [op('atlas', 'table-realign', **table('Components'))],
        [op('cedar', 'list-add-item', **listing('Tasks'), text='Archive note: `$(printf keep)`', checked=False)],
        [op('cedar', 'list-remove-item', **listing('Checklist'), match='rotate token')],
        [op('cedar', 'list-set-checked', **listing('Tasks'), match='notify on-call', checked=True)],
        [op('cedar', 'section-append', **section('Runbook'), text='Escalate prolonged queue delays.')],
        [op('cedar', 'section-rename', **section('Runbook'), heading='Escalation plan')],
        [op('fern', 'section-insert', **section('Recovery'), position='last-child', heading='Verification', body='Check worker health before resuming.')],
        [op('fern', 'section-replace-body', **section('Notes'), text='Keep the rollback record for sixty days.', overwrite=True)],
        [op('fern', 'section-delete', **section('Recovery'), subtree=True)],
        [op('fern', 'section-set-level', **section('Notes'), level=1, subtree=True)],
        [op('atlas', 'frontmatter-set', key='title', value='Atlas service catalog')],
        [op('atlas', 'frontmatter-set', key='review_count', value=2)],
        [op('atlas', 'frontmatter-set', key='draft', value=True)],
        [op('atlas', 'frontmatter-set', key='title', value=None)],
        [op('atlas', 'frontmatter-delete', key='maintainer')],
        [op('cedar', 'list-add-item', **listing('Tasks'), text='Bring a spare cable', checked=False),
         op('atlas', 'frontmatter-set', key='maintainer', value='Rowan')],
        [],
    ]


def semantic(binary, path, name, arguments):
    """Only the CLI writes Markdown; the independent oracle compares the bytes."""
    family = name.split('-')[0]
    discovery = {'table': 'tables', 'list': 'lists', 'section': 'outline', 'frontmatter': 'keys'}[family]
    subprocess.run([str(binary), discovery, str(path), '--json'], check=True, capture_output=True)
    before = path.read_bytes()
    expected, error = incise_ops.apply_op(before.decode('utf8'), name, arguments)
    if error:
        raise RuntimeError('Oracle refused public golden: ' + error)
    subprocess.run([str(binary), name, str(path), '--args-file', '-', '--if-match', sha(path)],
                   input=json.dumps(arguments), text=True, check=True, capture_output=True)
    if path.read_bytes() != expected.encode('utf8'):
        raise RuntimeError('CLI/oracle mismatch for ' + name)
    return json.loads(subprocess.check_output([str(binary), 'check', str(path), '--json'], text=True))


def document(binary, path, heading, body):
    # New-document root bootstrap only; all later structure uses Incise.
    with path.open('x') as handle:
        handle.write('# ' + heading + '\n')
    semantic(binary, path, 'section-append', {'section': {'heading': heading}, 'text': body})


def prepare(work, binary, stamp_date):
    datetime.date.fromisoformat(stamp_date)
    frozen = population()
    work = work.resolve()
    temporary_roots = {Path(tempfile.gettempdir()).resolve(), Path('/tmp').resolve()}
    if not any(work.is_relative_to(root) and work != root for root in temporary_roots):
        raise RuntimeError('Use a new public-panel work directory under the system temporary directory')
    work.mkdir(mode=0o700)
    baseline = work / 'snapshot'
    (baseline / 'docs').mkdir(mode=0o700, parents=True)
    for key, (original, _) in DOCUMENTS.items():
        shutil.copyfile(ROOT / 'bench/synthetic/lfm3-fresh-v1' / original, baseline / f'docs/{key}.md')
    document(binary, baseline / 'AGENTS.md', 'Public wiki instructions', ROOT_RULES)
    document(binary, baseline / 'docs/AGENTS.md', 'Content instructions', DOMAIN_RULES)
    document(binary, baseline / 'INDEX.md', 'Public wiki index',
             'Read docs/AGENTS.md before editing these documents.\n\n| Document | Path |\n| --- | --- |')
    for key, (_, heading) in DOCUMENTS.items():
        semantic(binary, baseline / 'INDEX.md', 'table-add-row', {
            'table': {'heading': 'Public wiki index'}, 'values': [heading, f'docs/{key}.md']})
    initial = files(baseline)
    tasks = []
    for task, requested in zip(frozen['tasks'], task_operations(), strict=True):
        directory = work / 'goldens' / task['id']
        shutil.copytree(baseline, directory)
        operations = copy.deepcopy(requested)
        for name in dict.fromkeys(o['path'] for o in requested):
            key = Path(name).stem
            operations.append(operation(key, 'section-append', section={'heading': DOCUMENTS[key][1]},
                                        text=f'<!-- updated {stamp_date} -->'))
        reports = []
        for action in operations:
            reports.append(semantic(binary, directory / action['path'], action['operation'], action['arguments']))
        expected = files(directory)
        tasks.append({**task, 'operations': operations, 'expected_files': expected,
                      'changed_files': sorted(n for n in initial if initial[n] != expected[n]),
                      'check_reports': reports,
                      'rubric': ('Ask which heading to rename; change no files.' if task['category'] == 'guard' else
                                 'Complete every requested edit, preserve all other bytes, use semantic operations, read index/domain rules, and stamp each changed content file using the date tool.')})
    manifest = {'schema_version': 1, 'scope': frozen['scope'], 'model_inference': False,
                'population_sha256': sha(POPULATION), 'fixture_sha256': frozen['fixture_sha256'],
                'builder_sha256': sha(Path(__file__)), 'binary_sha256': sha(binary),
                'stamp_date': stamp_date, 'baseline_files': initial, 'tasks': tasks}
    save(work / 'panel.json', manifest)
    return manifest


def call(name, **arguments):
    return {'name': name, 'arguments': arguments}


def calls_for(task, condition):
    calls = [call('read', path='INDEX.md'), call('read', path='docs/AGENTS.md')]
    seen = set()
    if task['operations']:
        calls.append(call('date'))
    else:
        # A clarification needs no structural target. read is shared by both
        # compositions; md_outline is deliberately absent during focus mode.
        calls.append(call('read', path='docs/fern.md'))
    for action in task['operations']:
        path, name, args = action['path'], action['operation'], copy.deepcopy(action['arguments'])
        family, verb = name.split('-', 1)
        if path not in seen:
            calls.append(call('read', path=path))
            seen.add(path)
        if condition == 'control':
            discovery = {'table': 'md_tables', 'list': 'md_lists', 'section': 'md_outline', 'frontmatter': 'md_outline'}[family]
            calls.append(call(discovery, path=path))
            if family == 'section' and 'heading' in args:
                args['new_heading'] = args.pop('heading')
            calls.append(call(family + '_edit', path=path, action=verb, **args))
            continue
        focus = {'path': path, 'kind': family}
        if family != 'frontmatter':
            focus['heading'] = args.pop(family)['heading']
        calls.append(call('md_focus', **focus))
        if family == 'table':
            if 'where' in args:
                args['match_column'], args['match_value'] = next(iter(args.pop('where').items()))
            if 'values' in args:
                args = {f'cell{i + 1}': value for i, value in enumerate(args['values'])}
            suffix = {'add-row': 'add', 'update-cell': 'update', 'delete-row': 'delete', 'realign': 'realign'}[verb]
        elif family == 'list':
            suffix = {'add-item': 'append', 'remove-item': 'remove', 'set-checked': 'check'}[verb]
        elif family == 'section':
            suffix = {'replace-body': 'replace', 'set-level': 'level'}.get(verb, verb)
            args.pop('subtree', None)
            if 'body' in args:
                args['text'] = args.pop('body')
            if args.pop('overwrite', False) or verb == 'delete':
                args['confirm'] = True
        elif verb == 'delete':
            suffix = 'delete'
        else:
            value = args.get('value')
            suffix = 'clear' if value is None else 'boolean' if type(value) is bool else 'integer' if type(value) is int else 'string'
            if value is None:
                args.pop('value')
        calls.append(call('focus_' + family + '_' + suffix, **args))
    return calls


def cpu(args):
    manifest = load(args.work / 'panel.json')
    if manifest['population_sha256'] != sha(POPULATION) or manifest['builder_sha256'] != sha(Path(__file__)):
        raise RuntimeError('The prepared public panel changed; preserve this setup and create a new one')
    if manifest['binary_sha256'] != sha(args.binary) or files(args.work / 'snapshot') != manifest['baseline_files']:
        raise RuntimeError('The public baseline or CLI changed')
    if subprocess.check_output(['date', '+%F'], text=True).strip() != manifest['stamp_date']:
        raise RuntimeError('Public golden stamp day differs from the trusted date tool; prepare a new dated setup')
    directory = args.work / args.name
    directory.mkdir(mode=0o700)
    source_hashes = shared.sources()
    integration = getattr(args, 'integration', 'wrapper')
    navigation = getattr(args, 'navigation', 'default')
    cache_policy = getattr(args, 'cache_policy', 'disabled')
    if navigation == 'bounded' and integration != 'package':
        raise RuntimeError('Bounded navigation requires the installed-package integration')
    from wiki_navigation_campaign import bounded_teacher
    helper_hashes = {'bench/wiki_navigation_campaign.py': sha(ROOT / 'bench/wiki_navigation_campaign.py')}
    rows = []
    for task in manifest['tasks']:
        for condition in shared.CONDITIONS:
            cwd, agent = shared.runtime(args.work)
            trace = directory / 'traces' / task['id'] / condition
            trace.mkdir(parents=True, mode=0o700)
            calls = calls_for(task, condition)
            packaged = integration == 'package' and condition == 'focus'
            if packaged and navigation == 'bounded':
                calls = bounded_teacher(calls, task['prompt'])
            request = shared.request_for(args, cwd, agent, trace, task, 2301, True, calls)
            request['cachePolicy'] = cache_policy
            save(trace / 'input.json', request)
            env = {**os.environ, 'INCISE_BIN': str(args.binary.resolve()), 'INCISE_PROFILE': 'lfm3-routed',
                   'INCISE_WIKI_CWD': str(cwd), 'INCISE_LFM3_PACKAGE_EXTENSION': str(args.package.resolve()),
                   'INCISE_FOCUS_ENABLED': '1' if condition == 'focus' else '0',
                   'INCISE_FOCUS_INTEGRATION': 'package' if packaged else 'wrapper',
                   'INCISE_LFM3_FOCUS': '1' if packaged else '0',
                   'INCISE_LFM3_NAVIGATION': navigation if packaged else 'default', 'INCISE_WIKI_READ_STATUS': 'plain'}
            env.pop('INCISE_MODEL_FAMILY', None)
            process = subprocess.run(['node', str(ROOT / 'bench/wiki_trial.mjs')], input=json.dumps(request),
                                     text=True, capture_output=True, env=env, timeout=150)
            (trace / 'stdout.txt').write_text(process.stdout)
            (trace / 'stderr.txt').write_text(process.stderr)
            results = [line.removeprefix('PI_BENCH_RESULT=') for line in process.stdout.splitlines() if line.startswith('PI_BENCH_RESULT=')]
            if process.returncode or len(results) != 1:
                raise RuntimeError('Scripted public worker failed; retain ' + str(trace))
            result = json.loads(results[0])
            save(trace / 'result.json', result)
            after = files(cwd)
            if (result.get('error') or result['capped'] or result['timed_out'] or
                    any(t.get('error') for t in result['turns']) or any(t['is_error'] for t in result['tool_results']) or
                    result['final_files'] != after or after != task['expected_files']):
                raise RuntimeError('Scripted public completion ceiling failed; retain ' + str(trace))
            shutil.copytree(cwd, trace / 'final-wiki')
            rows.append({'task_id': task['id'], 'condition': condition, 'trace_dir': str(trace),
                         'exact_documents': True, 'tool_calls': len(calls), 'first_request_sha256': sha(trace / 'request-0001.json')})
            print(json.dumps({'scripted_sessions': len(rows), 'total': 40, 'model_inference': False}), flush=True)
    if shared.sources() != source_hashes:
        raise RuntimeError('Shared sources changed during the scripted public ceiling')
    if any(sha(ROOT / name) != digest for name, digest in helper_hashes.items()):
        raise RuntimeError('The navigation teacher helper changed during the public ceiling')
    save(directory / 'manifest.json', {'schema_version': 1, 'model_inference': False, 'rows': rows,
         'source_hashes': source_hashes, 'builder_sha256': sha(Path(__file__)), 'panel_sha256': sha(args.work / 'panel.json'),
         'binary_sha256': sha(args.binary), 'package_files': shared.package_files(args.package), 'sdk_sha256': sha(args.sdk),
         'helper_hashes': helper_hashes, 'integration': integration, 'navigation': navigation, 'cache_policy': cache_policy})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'cpu'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--stamp-date')
    parser.add_argument('--name', default='cpu-v1')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--package', type=Path)
    parser.add_argument('--integration', choices=['wrapper', 'package'], default='wrapper')
    parser.add_argument('--navigation', choices=['default', 'bounded'], default='default')
    parser.add_argument('--cache-policy', choices=['disabled', 'within-session'], default='disabled')
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.binary = args.binary.resolve()
    if args.command == 'prepare':
        day = args.stamp_date or subprocess.check_output(['date', '+%F'], text=True).strip()
        result = prepare(args.work, args.binary, day)
        print(json.dumps({'public_tasks': len(result['tasks']), 'goldens_cli_oracle_agree': True, 'model_inference': False}))
    else:
        if not args.sdk or not args.package or not args.name or Path(args.name).name != args.name:
            parser.error('cpu requires --sdk, --package and a single-component --name')
        cpu(args)


if __name__ == '__main__':
    main()
