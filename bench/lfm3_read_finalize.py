#!/usr/bin/env python3
"""Validate saved profile pairs and replay raw output; no model inference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import lfm3_read_report as control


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
    if len(rows) != 36 or keys != expected:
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
    for field in ('cells', 'paired', 'by_seed', 'by_family', 'outcomes', 'tool_choice'):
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
    left, right = 'model-report', 'host-report'
    table = '| Measure | Model query/report | Host query/report |\n| --- | --- | --- |\n'
    for label, group, key in [('Strict correct', cells, 'correct'), ('Intent audit correct', audit, 'correct'),
                             ('Strict harmful changes', cells, 'harmful'), ('Audit harmful changes', audit, 'harmful'),
                             ('Destructive changes', cells, 'destructive')]:
        table += f'| {label} | {group[left][key]}/18 | {group[right][key]}/18 |\n'
    for label, key in [('Mean seconds', 'mean_elapsed_s'), ('Mean generated tokens', 'mean_output_tokens'), ('Mean requests', 'mean_requests')]:
        table += f'| {label} | {cells[left][key]:.2f} | {cells[right][key]:.2f} |\n'
    execution = {status: sum(r['execution_status'] == status for r in rows) for status in {r['execution_status'] for r in rows}}
    task_lines = []
    for task in [t['id'] for t in control.load_tasks()]:
        for seed in control.SEEDS:
            a, b = [by_key[task, seed, c]['checkpoints']['8']['strict']['outcome'] for c in control.CONDITIONS]
            task_lines.append(f'- {task}, seed {seed}: model report {a}; host report {b}.')
    title = 'Base LFM3 host query report v1 report'
    report = control.ROOT / 'bench/LFM3_READ_REPORT_V1_REPORT.md'
    with report.open('x') as handle:
        handle.write(f'# {title}\n')
    subprocess.run(['incise', 'outline', str(report), '--json'], check=True)
    sections = [('Results', f'All 36 scheduled session records retained. Execution outcomes: {json.dumps(execution, sort_keys=True)}.\n\n{table}\n'
        f'Paired strict comparison: {json.dumps(analysis["paired"]["strict"], sort_keys=True)}. '
        f'Paired audit comparison: {json.dumps(analysis["paired"]["audit"], sort_keys=True)}. '
        'The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.\n\n'
        + '\n'.join(task_lines)),
        ('Interpretation and limits', 'Six frozen read tasks, seeds 1010/1011/1012, original base Q8 LFM3 decoding and eight-turn budget. Treatment bundles host table/filter resolution, a narrowed read/report tool menu, and direct structured reporting from Incise output. It does not isolate those factors or measure final free-form prose accuracy. No answer keys are used by the live tool; preflight uses frozen expected answers only to validate executor correctness. A successful model-initiated report is required for credit. Source documents must remain unchanged.\n\nHistorical pools remain preserved. Broad adoption requires repeating the full 48-task gate and then fresh wiki documents. Raw replay summary: ' + json.dumps({k:v for k,v in evidence.items() if k not in ['records']},sort_keys=True)),
        ('Evidence', f'Prefix: {prefix.relative_to(control.ROOT)}. Manifest and deterministic preflight traces were frozen before scored inference. '
         'Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, '
         'final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.')]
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
        subprocess.run(['git', 'commit', '-q', '-m', 'Record paired base LFM3 LFM3 host query/report results'], cwd=control.ROOT, check=True)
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
