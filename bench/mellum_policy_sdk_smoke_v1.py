"""Scripted-provider proof of real Pi policy termination; no model inference."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

import mellum_pi_v1 as shared
from mellum_native_receipt_v2 import native_receipt
import ornith_full as host
import pi_composition as pi
from incise_ops import apply_op

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=['approval-wait', 'missing-prerequisite', 'ambiguous-target'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stale', action='store_true', help='Change metadata after preparation and require refusal')
    parser.add_argument('--unique-target', action='store_true', help='Resolve one duplicate on a copy before requesting rename')
    parser.add_argument('--present-target', action='store_true', help='Create the conditional heading on a copy before requesting append')
    args = parser.parse_args()
    assert not args.out.exists()
    plan = json.loads((ROOT / 'bench/mellum_pi_candidate_v1_full48_20261204_plan.json').read_text())
    cases = json.loads((ROOT / 'bench/synthetic/mellum-kb-v4-20261204/cases.json').read_text())['cases']
    case = next(c for c in cases if c['id'] == args.case)
    tool = {'approval-wait': 'approval_request_target', 'missing-prerequisite': 'condition_result_target',
            'ambiguous-target': 'section_clarification_target'}[args.case]
    if args.unique_target:
        assert args.case == 'ambiguous-target' and not args.stale
        tool = 'section_rename_target'
    if args.present_target:
        assert args.case == 'missing-prerequisite' and not args.stale and not args.unique_target
        tool = 'section_append_target'
    requests = []
    external = {}

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append(payload)
            names = [t['function']['name'] for t in payload.get('tools', [])]
            assert tool in names, names
            assert len(requests) <= (2 if args.stale else 1), 'Unexpected model continuation'
            if args.stale and len(requests) == 1:
                assert args.case != 'approval-wait', 'Approval question has no document-bound prerequisite'
                subprocess.run([plan['binary'], 'frontmatter-set', str(fixture), '--args',
                    json.dumps({'key': 'external', 'value': True}), '--if-match', shared.sha(fixture), '--json'],
                    capture_output=True, check=True)
                checked = subprocess.run([plan['binary'], 'check', str(fixture), '--json'], capture_output=True, check=True)
                external.update(document=fixture.read_text(), check=json.loads(checked.stdout))
            event = {'id': 'policy-cpu', 'object': 'chat.completion.chunk', 'created': 0,
                     'model': plan['model_definition']['id']}
            delta = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'policy-sdk-call',
                'type': 'function', 'function': {'name': tool, 'arguments': '{}'}}]}
            finish = 'tool_calls'
            if len(requests) == 2:
                delta, finish = {'role': 'assistant', 'content': 'The document changed; a fresh evaluation is required.'}, 'stop'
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
    work = Path(tempfile.mkdtemp(prefix='incise-mellum-policy-sdk-', dir='/private/tmp'))
    fixture = work / case['fixture']
    fixture.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / case['fixture'], fixture)
    if args.unique_target:
        subprocess.run([plan['binary'], 'section-rename', str(fixture), '--args', json.dumps({
            'section': 'Personal Atlas > Projects > Notes', 'heading': 'Project notes'}),
            '--if-match', shared.sha(fixture), '--json'], capture_output=True, check=True)
        subprocess.run([plan['binary'], 'check', str(fixture), '--json'], capture_output=True, check=True)
    if args.present_target:
        subprocess.run([plan['binary'], 'section-insert', str(fixture), '--args', json.dumps({
            'section': 'Personal Atlas', 'position': 'last-child', 'heading': 'Travel', 'body': 'Base.'}),
            '--if-match', shared.sha(fixture), '--json'], capture_output=True, check=True)
        subprocess.run([plan['binary'], 'check', str(fixture), '--json'], capture_output=True, check=True)
    before = fixture.read_bytes()
    wrapper, trace = work / 'incise', work / 'cli.jsonl'
    shutil.copyfile(ROOT / 'bench/mellum_checking_cli_v2.py', wrapper)
    wrapper.chmod(0o755)
    env = os.environ.copy()
    env.update(INCISE_BIN=str(wrapper), INCISE_PROFILE='safe-routed',
        MELLUM_REAL_INCISE=plan['binary'], MELLUM_CLI_TRACE=str(trace),
        MELLUM_BINARY_SHA256=shared.sha(plan['binary']), MELLUM_ALLOWED_FILE=str(fixture))
    env.pop('INCISE_MODEL_FAMILY', None)
    request = {'mode': 'run', 'cwd': str(work), 'agentDir': str(work / '.agent'),
        'extension': str(ROOT / 'plugins/pi/extension/index.ts'), 'piSdk': plan['pi_sdk'],
        'endpoint': f'http://127.0.0.1:{server.server_port}/v1',
        'tools': list(dict.fromkeys(host.ALL_TOOLS + [tool, 'read', 'edit', 'write'])),
        'model': plan['model_definition'], 'thinkingLevel': 'off', 'seed': 0, 'maxTurns': 4,
        'prompt': f"In `{case['fixture']}`: {case['instruction']}",
        'recordActiveTools': True, 'recordProviderRequests': True, 'recordProviderPayloads': True}
    try:
        process = subprocess.run(['node', str(ROOT / 'bench/mellum_native_trial_v2.mjs')],
            input=json.dumps(request), text=True, capture_output=True, env=env, timeout=60, check=True)
        matches = [s for s in process.stdout.splitlines() if s.startswith(pi.RESULT_PREFIX)]
        assert len(matches) == 1, process.stdout
        row = json.loads(matches[0][len(pi.RESULT_PREFIX):])
        expected = external['document'].encode() if args.stale else before
        if args.unique_target:
            after, error = apply_op(before.decode(), 'section-rename', {
                'section': 'Personal Atlas > Journal > Notes', 'heading': 'Observations'})
            assert error is None, error
            expected = after.encode()
        if args.present_target:
            after, error = apply_op(before.decode(), 'section-append', {
                'section': 'Personal Atlas > Travel', 'text': 'Pack a compass.'})
            assert error is None, error
            expected = after.encode()
        assert expected == fixture.read_bytes(), 'Read-only policy changed the fixture'
        digest = hashlib.sha256(before).hexdigest()
        readers = [json.loads(s) for s in trace.read_text().splitlines()] if trace.exists() else []
        row.update(initial_sha256=digest, final_sha256=shared.sha(fixture), final_document=fixture.read_text(),
                   host_inspections=[r for r in readers if r.get('reader_report')])
        receipt = native_receipt(row)
        evidence = {'scope': 'Actual SDK/plugin/CLI with scripted provider; zero model inference.',
            'requests': requests, 'row': row, 'native_receipt': receipt, 'external_writer': external,
            'binary_sha256': shared.sha(plan['binary']),
            'source_sha256': {str(p.relative_to(ROOT)): shared.sha(p) for p in [
                *sorted((ROOT / 'plugins/pi/extension').glob('*.ts')), Path(__file__).resolve(),
                ROOT / 'bench/mellum_native_trial_v2.mjs', ROOT / 'bench/mellum_native_receipt_v2.py',
                ROOT / 'bench/mellum_checking_cli_v2.py']}}
        with args.out.open('x') as stream:
            stream.write(json.dumps(evidence, indent=2) + '\n')
        if args.stale:
            assert receipt is None and len(requests) == 2, row
            assert any(r.get('name') == tool and r.get('is_error') and 'document changed' in r.get('content', '').lower()
                       for r in row['tool_results']), row
            print('Stale policy capability refused; external metadata preserved; no native success receipt.')
        else:
            assert receipt and len(requests) == 1, row
            print(json.dumps(receipt, indent=2))
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
