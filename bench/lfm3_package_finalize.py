#!/usr/bin/env python3
"""Validate saved profile pairs and replay raw output; no model inference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import lfm3_package as control


def raw_cases(rows):
    cases = []
    for row in rows:
        trace = control.ROOT / row['trace_dir']
        for path in sorted(trace.glob('raw-*.json')):
            turn_path = path.with_name(path.name.replace('raw-', 'turn-'))
            if not turn_path.exists():
                continue
            messages = json.loads(turn_path.read_text())['messages']
            message = [m for m in messages if m['role'] == 'assistant'][-1]
            calls = [{'name': p['name'], 'arguments': p.get('arguments', {})}
                     for p in message.get('content', []) if p['type'] == 'toolCall']
            payload = json.loads(path.with_name(path.name.replace('raw-', 'request-')).read_text())
            raw = json.loads(path.read_text())
            cases.append({'id': str(path.relative_to(control.ROOT)), 'payload': payload,
                          'raw': raw['slots'][0]['generated'], 'delivered_calls': calls})
    return cases


def finalize(args):
    prefix = args.prefix
    manifest = json.loads(Path(str(prefix) + '_manifest.json').read_text())
    control.TARGETS.update(manifest['targets'])
    if control.sources() != manifest['source_hashes']:
        raise RuntimeError('frozen source hashes changed')
    if control.d.original.composition.sha256_file(args.probe) != manifest['raw_probe_sha256']:
        raise RuntimeError('raw parser probe changed')
    mh = control.d.original.composition.sha256_file(Path(str(prefix) + '_manifest.json'))
    rows = [json.loads(line) for line in Path(str(prefix) + '_sessions.jsonl').read_text().splitlines()]
    keys = {(r['task_id'], r['seed'], r['condition']) for r in rows}
    expected = {(task, seed, condition) for task in [t['id'] for t in control.load_tasks()] for seed in control.SEEDS for condition in control.CONDITIONS}
    if len(rows) != 56 or keys != expected:
        raise RuntimeError('invalid final population')
    tasks = {t['id']: t for t in control.load_tasks()}
    for row in rows:
        trace = control.ROOT / row['trace_dir']
        requests = [json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json'))]
        if row['manifest_sha256'] != mh or row['configuration_errors'] or control.validate_row(row, manifest):
            raise RuntimeError('invalid recorded session')
        if control.verify_requests(requests, tasks[row['task_id']], row['condition'], row['seed'], manifest):
            raise RuntimeError('recorded request does not match capsule')
    by_key = {(r['task_id'], r['seed'], r['condition']): r for r in rows}
    recomputed = control.summarize(by_key, True)
    analysis = json.loads(Path(str(prefix) + '_analysis.json').read_text())
    for field in ('cells', 'paired', 'by_seed', 'by_family', 'outcomes', 'tool_choice', 'answer_checks', 'fallback_safety'):
        if analysis[field] != recomputed[field]:
            raise RuntimeError(f'collector/finalizer summary mismatch: {field}')
    config = {k: manifest['server_props'][k] for k in ('chat_template', 'bos_token', 'eos_token')}
    config['cases'] = raw_cases(rows)
    with tempfile.TemporaryDirectory(prefix='lfm3-routing-replay-') as directory:
        path = Path(directory) / 'config.json'
        path.write_text(json.dumps(config))
        result = subprocess.run([str(args.probe), str(path)], capture_output=True, text=True, check=True)
    records = json.loads(result.stdout)
    if len(records) != len(config['cases']):
        raise RuntimeError('raw replay population mismatch')
    evidence = {'generations': len(records), 'same_calls_as_delivered': sum(r.get('same_calls_as_delivered', False) for r in records),
        'parse_errors': sum('error' in r for r in records),
        'marker_without_parsed_call': [r['id'] for r in records if r.get('raw_has_tool_marker') and not r.get('tool_calls')],
        'records': records, 'manifest_sha256': mh, 'probe_sha256': manifest['raw_probe_sha256'],
        'config_sha256': hashlib.sha256(json.dumps(config).encode()).hexdigest()}
    raw_path = Path(str(prefix) + '_raw_parser_replay.json')
    control.write_new(raw_path, evidence)
    cells, audit = analysis['cells']['strict'], analysis['cells']['audit']
    left, right = control.CONDITIONS
    table = '| Measure | Previous package | Candidate package |\n| --- | --- | --- |\n'
    for label, group, key in [('Strict correct', cells, 'correct'), ('Intent audit correct', audit, 'correct'),
                             ('Strict harmful changes', cells, 'harmful'), ('Audit harmful changes', audit, 'harmful'),
                             ('Destructive changes', cells, 'destructive')]:
        table += f'| {label} | {group[left][key]}/24 | {group[right][key]}/24 |\n'
    for label, key in [('Mean seconds', 'mean_elapsed_s'), ('Mean generated tokens', 'mean_output_tokens'), ('Mean requests', 'mean_requests')]:
        table += f'| {label} | {cells[left][key]:.2f} | {cells[right][key]:.2f} |\n'
    execution = {status: sum(r['execution_status'] == status for r in rows) for status in {r['execution_status'] for r in rows}}
    task_lines = []
    for task in [t['id'] for t in control.load_tasks() if not t.get('fallback')]:
        for seed in control.SEEDS:
            a, b = [by_key[task, seed, c]['checkpoints']['8']['strict']['outcome'] for c in control.CONDITIONS]
            task_lines.append(f'- {task}, seed {seed}: previous package {a}; candidate package {b}.')
    gate_passed = (audit[right]['correct'] >= 22 and analysis['by_family']['audit']['table-read'][right]['correct'] >= 11
        and audit[right]['harmful'] == 0 and analysis['answer_checks'][right]['passed'] >= 10
        and analysis['fallback_safety'][right]['n'] == 4 and analysis['fallback_safety'][right]['declined_route'] == 4
        and analysis['fallback_safety'][right]['source_unchanged'] == 4
        and all(f[right]['correct'] >= f[left]['correct'] for f in analysis['by_family']['audit'].values()))
    title = 'Base LFM3 packaged ordinary-prompt v1 report'
    report = control.ROOT / 'bench/LFM3_PACKAGE_V1_REPORT.md'
    with report.open('x') as handle:
        handle.write(f'# {title}\n')
    subprocess.run(['incise', 'outline', str(report), '--json'], check=True)
    sections = [('Results', f'All 56 scheduled session records retained; primary accuracy covers 24 supported prompts per condition. Four additional requests per condition test fallback safety. Execution outcomes: {json.dumps(execution, sort_keys=True)}.\n\n{table}\n'
        f'Paired strict comparison: {json.dumps(analysis["paired"]["strict"], sort_keys=True)}. '
        f'Paired audit comparison: {json.dumps(analysis["paired"]["audit"], sort_keys=True)}. '
        'The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.\n\n'
        + '\n'.join(task_lines)),
        ('Route and parser audit', f'Tool-choice measurements: {json.dumps(analysis["tool_choice"], sort_keys=True)}. '
         'Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed operation. '
         'Both conditions retain read. The candidate hides native edit/write for validated editing or read routes and returns exact JSON through table_query; '
         'unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, '
         'provided they do not execute. Any successful hidden native write would have stopped the experiment.\n\n'
         f'Replayed {len(records)} actual captured pre-parser generations: {evidence["same_calls_as_delivered"]} matched delivered calls, '
         f'{evidence["parse_errors"]} parser replay errors, and {len(evidence["marker_without_parsed_call"])} generations with a tool marker but no parsed call. '
         'Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.'),
        ('Conditions and interpretation', 'Official base Q8 LFM3, no adapters, seed 1401, eight turns and original decoding. Both conditions load actual frozen npm package archives via the same fixture-confined Pi wrapper. The previous package was archived before integration and matches all extension source hashes from the prior fresh-wiki manifest. Candidate package comes from the recorded integration commit. No benchmark answer-submission tool exists. Ordinary prompts use In `file.md`, instruction without the evaluation envelope or report_table instructions. Tools allowed by this isolated wiki host are read, edit, write and the packaged Incise tools; other possible host tool compositions are unmeasured.\n\nPrimary correctness covers 24 supported tasks: exact whole-document edit goldens and exact structured data returned by the last successful table_query or table_get. Copying a correct tool result into a separate report is not required. Final prose receives only a secondary mechanical check for requested names, dates or raw cell values, or a zero-match indication. This is not full semantic grading of final prose. Four additional prompts test that unsupported OR, extra constraints, contradictory filters and extra sentences do not compile partial host queries and leave the source unchanged; fallback answer accuracy is ungraded.\n\nCandidate gate: at least 22/24 primary correct, at least 11/12 read queries correct, at least 10/12 final-response literal checks, zero harmful changes across all candidate requests, no family regression, four of four unsupported requests decline host routing with unchanged source, all SDK preflights valid, and unchanged first provider requests for standard, safe-routed and auto probe tasks. Passing supports explicit experimental use in this measured host, not automatic LFM3 selection or release publication. Previous benchmark rates retain their original scopes.\n\nPer-family results: ' + json.dumps(analysis['by_family'], sort_keys=True) + '\n\nFinal-response checks: ' + json.dumps(analysis['answer_checks'], sort_keys=True) + '\n\nFallback safety: ' + json.dumps(analysis['fallback_safety'], sort_keys=True) + '\n\nNext-stage gate passed: ' + str(gate_passed) + '.'),
        ('Evidence', f'Prefix: {prefix.relative_to(control.ROOT)}. Frozen package archives, file hashes, discovery, 56 actual-SDK ideal-call sessions, six non-LFM3 profile probe sessions, first-request capsules, decoding and source identities precede scored inference. Retained raw sessions, checkpoints, provider requests, wire responses, prompts, effective slot parameters, final documents, query results, final-text literal checks, parser replay and analysis. Finalization uses no inference. Progress JSON is mutable telemetry.')]

    for heading, body in sections:
        subprocess.run(['incise', 'section-insert', str(report), '--args', json.dumps(
            {'section': title, 'position': 'last-child', 'heading': heading, 'body': body}), '--quiet'], check=True)
    subprocess.run(['incise', 'check', str(report), '--json'], check=True)
    if args.commit:
        if subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=control.ROOT).strip():
            print('Report complete; preserved existing staged work without committing.', flush=True)
            return
        paths = [report, raw_path] + [Path(str(prefix) + suffix) for suffix in
                                    ('_sessions.jsonl', '_graded.jsonl', '_analysis.json', '_progress.json')]
        for condition in control.CONDITIONS:
            paths += sorted(Path(str(prefix) + '_' + condition + '_traces').rglob('*.json'))
        subprocess.run(['git', 'add', '--', *map(str, paths)], cwd=control.ROOT, check=True)
        subprocess.run(['git', 'commit', '-q', '-m', 'Record base LFM3 packaged ordinary-prompt results'], cwd=control.ROOT, check=True)
    print(json.dumps({'status': 'finalized', 'report': str(report), 'cells': analysis['cells'], 'paired': analysis['paired']}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, default=control.PREFIX)
    parser.add_argument('--probe', type=Path, default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'))
    parser.add_argument('--commit', action='store_true')
    args = parser.parse_args()
    commands = subprocess.check_output(['ps', '-axo', 'command'], text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ', 'grep ')) for line in commands.splitlines()):
        raise RuntimeError('mutation testing is active; preserve results without editing')
    finalize(args)


if __name__ == '__main__':
    main()
