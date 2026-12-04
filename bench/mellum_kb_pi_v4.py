"""Native Pi knowledge-base evaluation with frozen independent byte expectations."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import ceiling
import mellum_pi_v1 as shared
import ornith_full as host
import pi_composition as pi
from mellum_native_receipt_v2 import native_receipt

ROOT = Path(__file__).resolve().parents[1]


def digest_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def grade_case(case, result, before, after):
    mechanical = digest_text(after) == case['expected_sha256']
    failures = []
    if not mechanical:
        failures.append('incorrect_changed_document' if before != after else 'requested_change_missing')
    if result.get('error') or any(t.get('error') for t in result.get('turns', [])):
        failures.append('host_or_provider_error')
    if result.get('capped'):
        failures.append('turn_cap')
    receipt = native_receipt({**result, 'initial_sha256': digest_text(before),
                              'final_sha256': digest_text(after), 'final_document': after})
    final = receipt['text'] if receipt else result.get('final_content', '')
    if not final.strip():
        failures.append('missing_final_reply')
    expected = case['expect']
    model_inspected = any(not r.get('is_error') and
            (r['name'] in {'read', 'md_outline', 'md_tables', 'md_lists', 'table_get', 'frontmatter_get', 'list_get'}
             or (r.get('details') or {}).get('route') in {'table-query', 'list-inspection', 'condition-result'})
            for r in result.get('tool_results', []))
    host_inspected = any(r.get('exit') == 0 and r.get('binary_sha256') and
            r.get('reader_report', {}).get('ok') is True and
            r['reader_report'].get('hash') == digest_text(before) for r in result.get('host_inspections', []))
    if expected.get('must_inspect') and not (model_inspected or host_inspected):
        failures.append('required_inspection_missing')
    text = final.replace('\\|', '|').replace('**', '').replace('`', '').casefold()
    for term in expected.get('answer_terms', []):
        if term.casefold() not in text:
            failures.append('missing_answer_term:' + term)
    if expected.get('approval_required') and '?' not in final:
        failures.append('approval_question_missing')
    if expected.get('clarification_required') and '?' not in final:
        failures.append('clarification_question_missing')
    return {'mechanical_pass': mechanical, 'workflow_pass': not failures,
            'failures': failures, 'changed': before != after,
            'incorrect_changed': before != after and not mechanical,
            'native_completion': receipt,
            'inspection_source': 'model-tool' if model_inspected else 'host-cli-receipt' if host_inspected else None,
            'completion_source': 'verified-sdk-tool-result' if receipt else 'model-reply',
            'reply_factuality': 'requires independent review of full reply against task and actual tool results'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['cpu', 'run'])
    parser.add_argument('--plan', required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    if args.mode == 'run' and plan.get('entry_verification'):
        entry = json.loads((ROOT / plan['entry_verification']).read_text())
        assert entry.get('candidate_gate') is True, 'Candidate entry gate has not passed'
    for path, sha in plan['source_sha256'].items():
        assert shared.sha(ROOT / path) == sha, path
    assert shared.sha(plan['binary']) == plan['binary_sha256']
    cases = {c['id']: c for c in json.loads((ROOT / plan['cases']).read_text())['cases']}
    output = ROOT / plan['results_dir']
    output.mkdir(exist_ok=True)
    target = output / ('cpu.jsonl' if args.mode == 'cpu' else 'raw.jsonl')
    assert not target.exists(), 'Preserve every prior run'
    work = Path(tempfile.mkdtemp(prefix='incise-mellum-kb-pi-', dir='/private/tmp'))
    extension = work / 'extension'
    extension.mkdir()
    shutil.copy(ROOT / 'plugins/pi/package.json', work / 'package.json')
    entry = extension / 'entry.ts'
    entry.write_text('import incise from ' + json.dumps(str(ROOT / 'plugins/pi/extension/index.ts')) + ';\n' +
        'import readGuard from ' + json.dumps(str(ROOT / 'bench/sensenova_read_guard.mjs')) + ';\n' +
        'import { realpath } from "node:fs/promises";\nimport { resolve } from "node:path";\n' +
        'export default async function(pi) {\n await incise(pi); await readGuard(pi);\n' +
        ' pi.on("tool_call", async (event, ctx) => {\n' +
        '  if (!["edit", "write"].includes(event.toolName)) return;\n' +
        '  const path = event.input?.path;\n' +
        '  const target = typeof path === "string" ? await realpath(resolve(ctx.cwd, path)).catch(() => resolve(ctx.cwd, path)) : "";\n' +
        '  if (target !== process.env.MELLUM_ALLOWED_FILE) return { block: true, reason: "Evaluation isolation: only the current task fixture may be edited." };\n' +
        ' });\n}\n')
    wrapper = work / 'incise'
    shutil.copy(ROOT / plan.get('cli_observer', 'bench/mellum_checking_cli_v1.py'), wrapper)
    wrapper.chmod(0o755)
    tools = list(dict.fromkeys(host.ALL_TOOLS + ['section_delete_target', 'table_add_row_target',
        'table_delete_row_target', 'table_update_cell_target', 'read', 'edit', 'write',
        'list_readback_target', 'condition_result_target', 'approval_request_target', 'section_clarification_target', 'list_inspection_target', 'frontmatter_set']))
    if plan.get('action_tools'):
        tools += [operation.replace('-', '_') for operation in (
            'table-add-row', 'table-update-cell', 'table-delete-row', 'table-realign',
            'list-add-item', 'list-remove-item', 'list-set-checked', 'section-append',
            'section-replace-body', 'section-insert', 'section-delete', 'section-rename',
            'section-set-level', 'frontmatter-set', 'frontmatter-delete')]
    rows = []
    for seed in plan['seeds']:
        for name in plan['tasks']:
            case = cases[name]
            sandbox = Path(tempfile.mkdtemp(prefix='case-', dir=work))
            fixture = sandbox / case['fixture']
            fixture.parent.mkdir(parents=True)
            shutil.copyfile(ROOT / case['fixture'], fixture)
            before = fixture.read_text()
            trace = output / f'{name}--s{seed}--{args.mode}-cli.jsonl'
            env = os.environ.copy()
            env.update(INCISE_BIN=str(wrapper), INCISE_PROFILE=plan['profile'],
                MELLUM_REAL_INCISE=plan['binary'], MELLUM_CLI_TRACE=str(trace),
                MELLUM_BINARY_SHA256=plan['binary_sha256'],
                MELLUM_ALLOWED_FILE=str(fixture), SENSENOVA_ALLOWED_READ=str(fixture))
            env.pop('INCISE_MODEL_FAMILY', None)
            request = {'mode': args.mode, 'cwd': str(sandbox), 'agentDir': str(sandbox / '.agent'),
                'extension': str(entry), 'piSdk': plan['pi_sdk'], 'endpoint': plan['endpoint'],
                'tools': tools, 'model': plan['model_definition'], 'thinkingLevel': 'off', 'seed': seed,
                'maxTurns': plan['max_turns'], 'prompt': f"In `{case['fixture']}`: {case['instruction']}",
                'recordActiveTools': True, 'recordProviderRequests': True, 'recordProviderPayloads': True}
            if args.mode == 'cpu':
                calls = []
                for op in case['expected_operations']:
                    task = {'fixture': case['fixture']}
                    typed = op['operation'] == 'frontmatter-set-typed'
                    tool, values = ceiling.as_tool_call(task, 'compose_5',
                        {'op': 'frontmatter-set' if typed else op['operation'], 'args': op['arguments']})
                    if typed:
                        tool = 'frontmatter_set'
                        values.pop('action', None)
                    for address in ('section', 'table', 'list'):
                        if isinstance(values.get(address), str):
                            values[address] = {'heading': values[address]}
                    if plan.get('action_tools') and not typed:
                        tool = op['operation'].replace('-', '_')
                        values.pop('action', None)
                        if tool == 'section_insert':
                            values['body'] = values.pop('text', values.get('body', ''))
                        if tool == 'section_replace_body' and 'body' in values:
                            values['text'] = values.pop('body')
                    calls.append({'name': tool, 'arguments': values})
                request.update(mode='ideal', calls=calls)
            else:
                assert shared.get('/props') == plan['runtime'], 'Runtime changed'
                assert not any(s.get('is_processing') for s in shared.get('/slots')), 'Server busy'
                cpu = [json.loads(s) for s in (output / 'cpu.jsonl').read_text().splitlines()]
                assert len(cpu) == len(plan['tasks']) * len(plan['seeds'])
                assert all(r['mechanical_pass'] for r in cpu)
            process = subprocess.run(['node', str(ROOT / plan.get('worker', 'bench/pi_trial.mjs'))], input=json.dumps(request),
                capture_output=True, text=True, env=env, timeout=240)
            matches = [s for s in process.stdout.splitlines() if s.startswith(pi.RESULT_PREFIX)]
            if process.returncode != 0 or len(matches) != 1:
                error = {'task_id': name, 'seed': seed, 'error': process.stderr or process.stdout,
                         'returncode': process.returncode}
                shared.append(output / 'errors.jsonl', error)
                raise RuntimeError(error)
            result = json.loads(matches[0][len(pi.RESULT_PREFIX):])
            after = fixture.read_text()
            if trace.exists():
                result['host_inspections'] = [r for r in (json.loads(s) for s in trace.read_text().splitlines())
                    if r.get('reader_report') and len(r.get('argv', [])) > 1 and
                    Path(r['argv'][1]).resolve() == fixture.resolve() and r.get('binary_sha256') == plan['binary_sha256']]
            row = {'task_id': name, 'seed': seed, 'family': case['family'],
                   'initial_sha256': digest_text(before), 'final_sha256': digest_text(after),
                   'final_document': after, 'cli_trace': str(trace.relative_to(ROOT)), **result}
            if args.mode == 'cpu':
                row.update(mechanical_pass=digest_text(after) == case['expected_sha256'],
                           scope='Ideal edit execution only; zero-operation negative cases check fixture preservation, not live policy compliance.')
                assert row['mechanical_pass'], row
                assert not any(r.get('is_error') for r in result['toolResults']), row
            else:
                row.update(grade_case(case, result, before, after))
            shared.append(target, row)
            rows.append(row)
            print(args.mode, name, seed, row.get('workflow_pass', row['mechanical_pass']),
                  row.get('elapsed_s'), row.get('completion_tokens'), row.get('failures', []), flush=True)
            if result.get('error'):
                raise RuntimeError(result['error'])
    summary = {'mode': args.mode, 'n': len(rows), 'mechanical_passes': sum(r['mechanical_pass'] for r in rows)}
    if args.mode == 'run':
        summary.update(workflow_passes=sum(r['workflow_pass'] for r in rows),
                       incorrect_changed=[(r['task_id'], r['seed']) for r in rows if r['incorrect_changed']],
                       per_family={f: dict(Counter(r['workflow_pass'] for r in rows if r['family'] == f))
                                   for f in sorted({r['family'] for r in rows})},
                       factual_reply_gate='pending independent review')
    (output / (args.mode + '-analysis.json')).write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
