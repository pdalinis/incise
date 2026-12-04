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

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=['approval-wait', 'missing-prerequisite'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists()
    plan = json.loads((ROOT / 'bench/mellum_pi_candidate_v1_full48_20261204_plan.json').read_text())
    cases = json.loads((ROOT / 'bench/synthetic/mellum-kb-v4-20261204/cases.json').read_text())['cases']
    case = next(c for c in cases if c['id'] == args.case)
    tool = 'approval_request_target' if args.case == 'approval-wait' else 'condition_result_target'
    requests = []

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append(payload)
            names = [t['function']['name'] for t in payload.get('tools', [])]
            assert tool in names, names
            assert len(requests) == 1, 'Unexpected model continuation after native policy result'
            event = {'id': 'policy-cpu', 'object': 'chat.completion.chunk', 'created': 0,
                     'model': plan['model_definition']['id']}
            delta = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'policy-sdk-call',
                'type': 'function', 'function': {'name': tool, 'arguments': '{}'}}]}
            chunks = [{**event, 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]},
                      {**event, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}],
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
        assert before == fixture.read_bytes(), 'Read-only policy changed the fixture'
        digest = hashlib.sha256(before).hexdigest()
        readers = [json.loads(s) for s in trace.read_text().splitlines()] if trace.exists() else []
        row.update(initial_sha256=digest, final_sha256=digest, final_document=before.decode(),
                   host_inspections=[r for r in readers if r.get('reader_report')])
        receipt = native_receipt(row)
        evidence = {'scope': 'Actual SDK/plugin/CLI with scripted provider; zero model inference.',
            'requests': requests, 'row': row, 'native_receipt': receipt,
            'binary_sha256': shared.sha(plan['binary']),
            'source_sha256': {str(p.relative_to(ROOT)): shared.sha(p) for p in [
                *sorted((ROOT / 'plugins/pi/extension').glob('*.ts')), Path(__file__).resolve(),
                ROOT / 'bench/mellum_native_trial_v2.mjs', ROOT / 'bench/mellum_native_receipt_v2.py',
                ROOT / 'bench/mellum_checking_cli_v2.py']}}
        with args.out.open('x') as stream:
            stream.write(json.dumps(evidence, indent=2) + '\n')
        assert receipt and len(requests) == 1, row
        print(json.dumps(receipt, indent=2))
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
