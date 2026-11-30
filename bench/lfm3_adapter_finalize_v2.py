#!/usr/bin/env python3
"""Finalize saved adapter sessions and replay their raw generations; no inference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import lfm3_adapter_control_v2 as control


def write_new(path, value):
    with path.open('x') as handle:
        json.dump(value, handle, indent=2)
        handle.write('\n')


def raw_cases(rows):
    cases = []
    for row in rows:
        trace = control.ROOT / row['trace_dir']
        for raw_path in sorted(trace.glob('raw-*.json')):
            turn_path = raw_path.with_name(raw_path.name.replace('raw-', 'turn-'))
            if not turn_path.exists():
                continue  # interrupted requests retain raw evidence but have no delivered turn
            snapshot = json.loads(turn_path.read_text())
            message = [m for m in snapshot['messages'] if m['role'] == 'assistant'][-1]
            delivered = [{'name': p['name'], 'arguments': p.get('arguments', {})}
                         for p in message.get('content', []) if p['type'] == 'toolCall']
            raw = json.loads(raw_path.read_text())
            payload = json.loads(raw_path.with_name(raw_path.name.replace('raw-', 'request-')).read_text())
            cases.append({'id': str(raw_path.relative_to(control.ROOT)), 'payload': payload,
                          'raw': raw['slots'][0]['generated'], 'delivered_calls': delivered})
    return cases


def corrected_analysis(analysis, rows):
    # The frozen collector reused a summary whose pair lookup hardcodes the
    # earlier experiment's original/recommended names. Preserve that output;
    # recompute only this reporting field from the unchanged session grades.
    result = json.loads(json.dumps(analysis))
    result['paired'] = {}
    for scoring in ('strict', 'audit'):
        scores = {condition: {r['task_id']: r['checkpoints']['8'][scoring]['outcome'] == 'correct'
                  for r in rows if r['condition'] == condition} for condition in control.CONDITIONS}
        result['paired'][scoring] = control.d.comparison(scores['base'], scores['hermes'])
    result['collector_pair_summary_limitation'] = (
        'Collector paired lookup used original/recommended labels and reported zero pairs. '
        'Cells and session grades were unaffected. This named final analysis recomputes pairs from base/hermes records.')
    return result


def finalize(args):
    prefix = args.prefix
    manifest = json.loads(Path(str(prefix) + '_manifest.json').read_text())
    if control.sources() != manifest['source_hashes']:
        raise RuntimeError('collector source hashes changed; preserve evidence and review before finalization')
    analysis = json.loads(Path(str(prefix) + '_analysis.json').read_text())
    rows = [json.loads(line) for line in Path(str(prefix) + '_sessions.jsonl').read_text().splitlines()]
    if analysis['status'] != 'complete' or len(rows) != 16 or len({(r['task_id'], r['condition']) for r in rows}) != 16:
        raise RuntimeError('incomplete or duplicated population')
    mh = control.d.original.composition.sha256_file(Path(str(prefix) + '_manifest.json'))
    for row in rows:
        if row['manifest_sha256'] != mh or row['configuration_errors'] or control.validate_traces(row):
            raise RuntimeError('invalid recorded session')
    recomputed = corrected_analysis(analysis, rows)
    if analysis['paired'] != recomputed['paired']:
        raise RuntimeError('unexpected paired-summary mismatch in v2')
    final_analysis_path = Path(str(prefix) + '_final_analysis.json')
    write_new(final_analysis_path, analysis)
    cases = raw_cases(rows)
    config = {k: manifest['server_props'][k] for k in ('chat_template', 'bos_token', 'eos_token')}
    config['cases'] = cases
    with tempfile.TemporaryDirectory(prefix='adapter-raw-replay-') as root:
        path = Path(root) / 'config.json'
        path.write_text(json.dumps(config))
        result = subprocess.run([str(args.probe), str(path)], capture_output=True, text=True, check=True)
    records = json.loads(result.stdout)
    if len(records) != len(cases):
        raise RuntimeError('raw parser replay population mismatch')
    evidence = {'scope': 'Actual saved pre-parser output replayed with the pinned template/parser and request messages/tools.',
        'generations': len(records), 'same_calls_as_delivered': sum(r.get('same_calls_as_delivered', False) for r in records),
        'parse_errors': sum('error' in r for r in records),
        'marker_without_parsed_call': [r['id'] for r in records if r.get('raw_has_tool_marker') and not r.get('tool_calls')],
        'records': records, 'manifest_sha256': mh,
        'config_sha256': hashlib.sha256(json.dumps(config).encode()).hexdigest(),
        'probe_sha256': control.d.original.composition.sha256_file(args.probe),
        'probe_source_sha256': control.d.original.composition.sha256_file(control.ROOT / 'bench/lfm3_raw_parser_probe.cpp')}
    raw_artifact = Path(str(prefix) + '_raw_parser_replay.json')
    write_new(raw_artifact, evidence)
    strict, audit = analysis['cells']['strict'], analysis['cells']['audit']
    table = '| Measure | Base | Hermes adapter |\n| --- | --- | --- |\n'
    table += f"| Strict correct | {strict['base']['correct']}/8 | {strict['hermes']['correct']}/8 |\n"
    table += f"| Supplemental audit correct | {audit['base']['correct']}/8 | {audit['hermes']['correct']}/8 |\n"
    table += f"| Strict harmful changes | {strict['base']['harmful']}/8 | {strict['hermes']['harmful']}/8 |\n"
    table += f"| Audit harmful changes | {audit['base']['harmful']}/8 | {audit['hermes']['harmful']}/8 |\n"
    for label, key in [('Mean seconds', 'mean_elapsed_s'), ('Mean generated tokens', 'mean_output_tokens'),
                       ('Mean model requests', 'mean_requests')]:
        table += f"| {label} | {strict['base'][key]:.2f} | {strict['hermes'][key]:.2f} |\n"
    pair = analysis['paired']['strict']
    task_lines = '\n'.join(f"- {task}: base {next(r for r in rows if r['task_id'] == task and r['condition'] == 'base')['checkpoints']['8']['strict']['outcome']}; "
                          f"Hermes {next(r for r in rows if r['task_id'] == task and r['condition'] == 'hermes')['checkpoints']['8']['strict']['outcome']}."
                          for task in control.d.TASK_IDS)
    executions = {s: sum(r['execution_status'] == s for r in rows) for s in {r['execution_status'] for r in rows}}
    report = control.ROOT / 'bench/LFM3_ADAPTER_CONTROL_V2_REPORT.md'
    title = 'LFM3 adapter control v2 report'
    with report.open('x') as handle:
        handle.write(f'# {title}\n')
    subprocess.run(['incise', 'outline', str(report), '--json'], check=True)
    sections = [('Results', f"Completed saved-run analysis. Execution outcomes: {json.dumps(executions, sort_keys=True)}.\n\n{table}\n"
        f"Strict paired outcomes: base-only correct {pair['left_only_correct']}, adapter-only correct {pair['right_only_correct']}; "
        f"descriptive exact McNemar p = {pair['mcnemar_exact_p_descriptive']}. Monetary costs were not measured.\n\n{task_lines}"),
        ('Parser observation', f"Replayed {len(records)} actual raw generations on the pinned CPU parser; "
         f"{evidence['same_calls_as_delivered']} matched the delivered calls, with {evidence['parse_errors']} replay errors. "
         f"{len(evidence['marker_without_parsed_call'])} raw generations contained a tool-call marker but no parsed call. "
         'Marker presence alone does not establish that a valid call was dropped. Inspect raw replay records and source traces before attributing any task failure to parsing. '
         'This prospective observation does not reconstruct unavailable raw output from older runs.'),
        ('Conditions and limits', 'Version 1 stopped after six sessions because its capture wrapper delayed fetch completion and triggered a client timeout. '
         'That interrupted pool is preserved and is not pooled with this fresh version 2 run. Version 2 returns headers immediately, captures the cloned response concurrently and waits at the next-request/final barrier.\n\n'
         'Benchmark impact: targeted live remeasurement required; this is the new named measurement. '
         'Eight failure-selected tasks, fresh seed 505, standard Pi/Incise tools, original decoding and eight-turn cap. '
         'The only paired provider-input difference is LoRA scale 0 versus 1. Both use identical resident adapter, Q8 base and pinned runtime. '
         'The manifest pins source hashes, model/runtime/binary/adapter hashes, tool definitions, prompts and server settings. '
         'Raw capture observes a cloned response concurrently in both conditions and verifies effective adapter scale and seed.\n\n'
         'The supplemental intent audit remains separate from strict grading. A single seed on eight selected tasks does not establish overall accuracy, '
         'reproduce the authors\' Hermes/data-analysis results or support automatic adapter promotion. Confirm promising transfer on fresh documents and multiple seeds. '
         'A failure to transfer does not disprove Incise-specific training. Historical smoke, diagnostic and sampling claims retain their original scopes.'),
        ('Evidence', f'Run prefix: {prefix.relative_to(control.ROOT)}. Retained manifest, raw sessions, graded checkpoints, final analysis, '
         'raw parser replay, and base/hermes trace directories. Progress JSON is explicitly mutable telemetry. '
         'All final analysis uses saved records; no reporting-stage model inference.')]
    for heading, body in sections:
        subprocess.run(['incise', 'section-insert', str(report), '--args', json.dumps(
            {'section': title, 'position': 'last-child', 'heading': heading, 'body': body}), '--quiet'], check=True)
    subprocess.run(['incise', 'check', str(report), '--json'], check=True)
    if args.commit:
        if subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=control.ROOT).strip():
            print('Results finalized; existing staged work prevents automatic commit.', flush=True)
            return
        paths = [report, raw_artifact, final_analysis_path] + [Path(str(prefix) + suffix) for suffix in
                    ('_sessions.jsonl', '_graded.jsonl', '_analysis.json', '_progress.json')]
        for condition in control.CONDITIONS:
            paths += sorted(Path(str(prefix) + '_' + condition + '_traces').rglob('*.json'))
        subprocess.run(['git', 'add', '--', *map(str, paths)], cwd=control.ROOT, check=True)
        subprocess.run(['git', 'commit', '-q', '-m', 'Record completed LFM3 Hermes adapter comparison'], cwd=control.ROOT, check=True)
    print(json.dumps({'status': 'finalized', 'strict': strict, 'audit': audit, 'report': str(report)}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, default=control.PREFIX)
    parser.add_argument('--probe', type=Path, required=True)
    parser.add_argument('--wait-for-pid', type=int)
    parser.add_argument('--commit', action='store_true')
    args = parser.parse_args()
    if args.wait_for_pid:
        deadline = time.monotonic() + 9 * 3600
        while not Path(str(args.prefix) + '_analysis.json').exists():
            os.kill(args.wait_for_pid, 0)
            if time.monotonic() > deadline:
                raise RuntimeError('finalizer wait deadline reached')
            time.sleep(15)
    # The repository prohibits edits during mutation testing.
    commands = subprocess.check_output(['ps', '-axo', 'command'], text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ', 'grep ')) for line in commands.splitlines()):
        raise RuntimeError('mutation testing active; leave saved evidence untouched')
    finalize(args)


if __name__ == '__main__':
    main()
