"""Scripted provider, actual Pi SDK: generic refusal, semantic recovery, final check."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

from incise_ops import apply_op
import mellum_pi_v1 as shared
import pi_composition as pi
from mellum_native_receipt_v2 import native_receipt

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=['section-body', 'checkbox-recovery', 'table-cell', 'prepared-list'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--bound', action='store_true', help='Exercise a complete host-bound literal plan instead of fallback recovery')
    parser.add_argument('--initial-metadata', action='store_true', help='Start with requested metadata already present; checks changed aggregation when final core operation is a no-op')
    parser.add_argument('--initial-checked', action='store_true', help='Start with the checkbox already complete, including the all-no-op case')
    parser.add_argument('--expect-prepared-choice', action='store_true')
    args = parser.parse_args()
    assert not args.out.exists()
    plan = json.loads((ROOT / 'bench/mellum_pi_kb_regression_v6_20261204_plan.json').read_text())
    cases = json.loads((ROOT / plan['cases']).read_text())['cases']
    case_id = {'section-body': 'beacon-replace', 'checkbox-recovery': 'two-family-edit',
               'table-cell': 'reading-update', 'prepared-list': 'routine-between'}[args.case]
    if args.case in {'table-cell', 'prepared-list'}:
        assert args.bound
    case = next(c for c in cases if c['id'] == case_id)
    work = Path(tempfile.mkdtemp(prefix='incise-mellum-recovery-sdk-', dir='/private/tmp'))
    fixture = work / case['fixture']
    fixture.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / case['fixture'], fixture)
    if args.initial_metadata:
        assert args.bound and args.case == 'checkbox-recovery'
        inspected = json.loads(subprocess.check_output([plan['binary'], 'keys', str(fixture), '--json']))
        subprocess.run([plan['binary'], 'frontmatter-set-typed', str(fixture), '--args', '{"key":"visits","value":7}',
                        '--if-match', inspected['hash'], '--json'], capture_output=True, check=True)
        checked = json.loads(subprocess.check_output([plan['binary'], 'check', str(fixture), '--json']))
        assert checked['hash'] == shared.sha(fixture)
    if args.initial_checked:
        assert args.bound and args.case == 'checkbox-recovery'
        operation = next(op for op in case['expected_operations'] if op['operation'] == 'list-set-checked')
        inspected = json.loads(subprocess.check_output([plan['binary'], 'lists', str(fixture), '--json']))
        items = json.loads(subprocess.check_output([plan['binary'], 'items', str(fixture), '--args',
            json.dumps({'list': operation['arguments']['list']}), '--json']))
        assert items['hash'] == inspected['hash']
        subprocess.run([plan['binary'], operation['operation'], str(fixture), '--args', json.dumps(operation['arguments']),
                        '--if-match', inspected['hash'], '--json'], capture_output=True, check=True)
        checked = json.loads(subprocess.check_output([plan['binary'], 'check', str(fixture), '--json']))
        assert checked['hash'] == shared.sha(fixture)
    before = fixture.read_text()
    expected = before
    for op in case['expected_operations']:
        if args.initial_checked and op['operation'] == 'list-set-checked':
            continue  # Core refuses an already-correct checkbox; the binding retains its reader proof.
        expected, error = apply_op(expected, op['operation'], op['arguments'])
        assert error is None, error
    expected_change = before != expected
    binary = work / 'incise'
    shutil.copyfile(ROOT / 'bench/mellum_checking_cli_v2.py', binary)
    binary.chmod(0o755)
    trace = work / 'cli.jsonl'
    path = case['fixture']
    if args.case == 'checkbox-recovery':
        prefix = [{'name': 'frontmatter_edit', 'arguments': {'path': path, 'action': 'set', 'key': 'visits', 'value': 7}}]
        generic = {'name': 'edit', 'arguments': {'path': path, 'edits': [
            {'oldText': '  - [ ] Pay library fee', 'newText': '  - [x] Pay library fee'}]}}
        semantic = {'name': 'list_edit', 'arguments': {'path': path, 'action': 'set-checked',
                    'list': {'heading': 'Personal Atlas > Routines'}, 'match': 'Pay library fee', 'checked': True}}
        partial, error = apply_op(before, 'frontmatter-set-typed', {'key': 'visits', 'value': 7})
        assert error is None
    else:
        prefix = []
        generic = {'name': 'edit', 'arguments': {'path': path, 'edits': [
            {'oldText': 'Budget: 240 credits. Owner: Mina.', 'newText': 'Budget: 300 credits. Owner: Jo.'}]}}
        semantic = {'name': 'section_edit', 'arguments': {'path': path, 'action': 'replace-body',
                    'section': {'heading': 'Personal Atlas > Projects > Beacon'},
                    'text': 'Budget: 300 credits. Owner: Jo.', 'overwrite': True}}
        partial = before
    calls = prefix + [generic, semantic]
    recovery_index = len(calls) - 1
    if args.bound:
        name = {'section-body': 'section_replace_target', 'checkbox-recovery': 'literal_compound_target',
                'table-cell': 'table_update_cell_target', 'prepared-list': 'list_append_target'}[args.case]
        calls = [{'name': name, 'arguments': {}}]
        recovery_index = -1
    requests, observations = [], []

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            index = len(requests)
            requests.append(payload)
            if index == 0 and args.expect_prepared_choice:
                assert payload.get('tool_choice') == {'type': 'function', 'function': {'name': calls[0]['name']}}, payload.get('tool_choice')
            if index == recovery_index:
                assert fixture.read_text() == partial, 'Refused generic edit changed the document'
                assert payload.get('tool_choice') == {'type': 'function', 'function': {'name': semantic['name']}}, payload.get('tool_choice')
                observations.append({'refused_generic_preserved_partial_bytes': True, 'corrective_family_declared': True})
            elif index == len(calls):
                assert fixture.read_text() == expected
                assert payload.get('tool_choice') in (None, 'auto'), 'Recovery selection repeated'
            if index < len(calls):
                call = calls[index]
                names = [t['function']['name'] for t in payload['tools']]
                assert call['name'] in names, names
                delta = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': f'recovery-{index}', 'type': 'function',
                    'function': {'name': call['name'], 'arguments': json.dumps(call['arguments'])}}]}
                finish = 'tool_calls'
            else:
                assert index == len(calls), 'Unexpected continuation'
                delta, finish = {'role': 'assistant', 'content': 'The requested semantic edits are complete.'}, 'stop'
                if not expected_change:
                    delta['content'] = 'The requested values were already present; no edit was needed.'
            event = {'id': 'cpu-recovery', 'object': 'chat.completion.chunk', 'created': 0, 'model': 'mellum21-instruct-q8'}
            chunks = [{**event, 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]},
                      {**event, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': finish}],
                       'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}]
            body = (''.join('data: ' + json.dumps(c) + '\n\n' for c in chunks) + 'data: [DONE]\n\n').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    request = {'mode': 'run', 'cwd': str(work), 'agentDir': str(work / '.agent'),
        'extension': str(ROOT / 'plugins/pi/extension/index.ts'), 'piSdk': plan['pi_sdk'],
        'endpoint': f'http://127.0.0.1:{server.server_port}/v1', 'model': plan['model_definition'],
        'thinkingLevel': 'off', 'seed': 0, 'maxTurns': 8,
        'tools': ['table_edit', 'list_edit', 'section_edit', 'frontmatter_edit', 'md_tables', 'md_lists', 'md_outline',
                  'table_get', 'read', 'edit', 'write', *([calls[0]['name']] if args.bound else [])],
        'prompt': f"In `{path}`: {case['instruction']}", 'recordActiveTools': True, 'recordProviderRequests': True}
    env = os.environ.copy()
    env.update(INCISE_BIN=str(binary), INCISE_PROFILE='safe-routed', MELLUM_REAL_INCISE=plan['binary'],
               MELLUM_CLI_TRACE=str(trace), MELLUM_ALLOWED_FILE=str(fixture), MELLUM_BINARY_SHA256=shared.sha(plan['binary']))
    env.pop('INCISE_MODEL_FAMILY', None)
    try:
        process = subprocess.run(['node', str(ROOT / 'bench/mellum_native_trial_v2.mjs')], input=json.dumps(request),
            capture_output=True, text=True, env=env, timeout=90)
        matches = [s for s in process.stdout.splitlines() if s.startswith(pi.RESULT_PREFIX)]
        assert process.returncode == 0 and len(matches) == 1, process.stderr or process.stdout
        result = json.loads(matches[0][len(pi.RESULT_PREFIX):])
        cli = [json.loads(s) for s in trace.read_text().splitlines()]
        receipt = native_receipt({**result, 'initial_sha256': pi.sha256_bytes(before.encode()),
            'final_sha256': shared.sha(fixture), 'final_document': fixture.read_text()})
        evidence = {'scope': 'Scripted provider, actual Pi SDK/plugin/binary, zero model inference. No live accuracy claim.',
            'case': args.case, 'bound': args.bound, 'initial_metadata': args.initial_metadata, 'initial_checked': args.initial_checked,
            'native_receipt': receipt, 'request': request, 'provider_requests': requests, 'observations': observations,
            'result': result, 'cli_trace': cli, 'initial_sha256': pi.sha256_bytes(before.encode()),
            'final_sha256': shared.sha(fixture), 'expected_sha256': pi.sha256_bytes(expected.encode()),
            'binary_sha256': shared.sha(plan['binary']), 'source_sha256': {str(p.relative_to(ROOT)): shared.sha(p)
                for p in [*sorted((ROOT / 'plugins/pi/extension').glob('*.ts')), Path(__file__).resolve(),
                          ROOT / 'bench/mellum_native_trial_v2.mjs', ROOT / 'bench/mellum_checking_cli_v2.py', ROOT / 'bench/incise_ops.py']}}
        with args.out.open('x') as stream:
            stream.write(json.dumps(evidence, indent=2) + '\n')
        assert fixture.read_text() == expected and (args.bound or observations)
        assert len(requests) == (1 if args.bound and expected_change else len(calls) + 1)
        returned = result['tool_results']
        refused = [r for r in returned if r['name'] == 'edit']
        assert not refused if args.bound else len(refused) == 1 and refused[0]['is_error']
        if args.bound:
            assert (receipt is not None) == expected_change
            operations = [r['argv'][0] for r in cli if r.get('exit') == 0 and r.get('argv')
                          and r['argv'][0].startswith(('table-', 'list-', 'frontmatter-', 'section-'))]
            assert operations == [op['operation'] for op in case['expected_operations']
                                  if not (args.initial_checked and op['operation'] == 'list-set-checked')]
        completed = next(r for r in returned if r['name'] == (calls[0]['name'] if args.bound else semantic['name']))
        assert not completed.get('is_error')
        if expected_change:
            assert completed['details']['verification']['verified'] is True
            assert completed['details']['verification']['report']['hash'] == shared.sha(fixture)
        else:
            assert completed['details']['changed'] is False and not completed['details'].get('verification')
            assert shared.sha(fixture) == pi.sha256_bytes(before.encode())
        assert any(r.get('reader_report') and r.get('binary_sha256') == shared.sha(plan['binary']) for r in cli)
        print(json.dumps({'case': args.case, 'pass': True, 'requests': len(requests), 'zero_model_inference': True}))
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
