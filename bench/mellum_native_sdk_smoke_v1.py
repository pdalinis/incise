"""Zero-inference proof that real Pi returns the checked native Mellum completion."""
import argparse
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading

import mellum_pi_v1 as shared
import ornith_full as host
import pi_composition as pi
from mellum_native_receipt_v1 import native_receipt

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--task-id', default='add-item-mixed-markers')
    parser.add_argument('--tool', default='list_append_target')
    parser.add_argument('--instruction')
    parser.add_argument('--arguments', default='{}')
    parser.add_argument('--followup-arguments')
    parser.add_argument('--allow-fallback', action='store_true')
    parser.add_argument('--literal-prompt', action='store_true')
    parser.add_argument('--standard-fallback', action='store_true')
    parser.add_argument('--worker', default='bench/sensenova_native_trial.mjs')
    options = parser.parse_args()
    assert not options.out.exists()
    plan = json.loads((ROOT / 'bench/mellum_pi_candidate_v1_full48_20261204_plan.json').read_text())
    requests = []

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append(payload)
            owned = [t['function'] for t in payload.get('tools', [])]
            if len(requests) == 1 or (len(requests) == 2 and options.followup_arguments):
                if options.allow_fallback:
                    assert options.tool in [t['name'] for t in owned], owned
                    if options.standard_fallback:
                        assert {'table_edit', 'list_edit', 'section_edit', 'frontmatter_edit'} <= {t['name'] for t in owned}, owned
                    else:
                        assert not any(t['name'].endswith('_edit') for t in owned), owned
                else:
                    assert [t['name'] for t in owned] == [options.tool], owned
                delta = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'actual-sdk-call-' + str(len(requests)),
                    'type': 'function', 'function': {'name': options.tool, 'arguments': options.arguments if len(requests) == 1 else options.followup_arguments}}]}
                finish = 'tool_calls'
            else:
                delta, finish = {'role': 'assistant', 'content': 'Requested edit completed.' if options.allow_fallback else 'Unexpected continuation.'}, 'stop'
            event = {'id': 'cpu', 'object': 'chat.completion.chunk', 'created': 0,
                     'model': 'mellum21-instruct-q8'}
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
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    home = Path(tempfile.mkdtemp(prefix='incise-mellum-sdk-', dir='/private/tmp'))
    os.environ['INCISE_BIN'] = plan['binary']
    os.environ['INCISE_PROFILE'] = 'safe-routed'
    os.environ.pop('INCISE_MODEL_FAMILY', None)
    host.MODEL = plan['model_definition']
    host.PROFILES = {'candidate': 'safe-routed'}
    host.ALL_TOOLS = list(dict.fromkeys(host.ALL_TOOLS + ['read', options.tool]))
    args = argparse.Namespace(condition='candidate', binary=plan['binary'], pi_sdk=plan['pi_sdk'],
        worker=str(ROOT / options.worker), node='node',
        endpoint=f'http://127.0.0.1:{server.server_port}/v1', sandbox=str(home / 'fixtures'),
        timeout=60, thinking='off', max_tokens=2048, parallel_tool_calls='default')
    try:
        task = copy.deepcopy(host.load_tasks()[options.task_id])
        if options.instruction:
            task['instruction'] = options.instruction
        if options.literal_prompt:
            original_request = host.worker_request
            def request(*values):
                configured = original_request(*values)
                configured['prompt'] = f"In `{task['fixture']}`: {task['instruction']}"
                return configured
            host.worker_request = request
        row, graded = host.run_one(args, task, 0)
        receipt = native_receipt(row)
        evidence = {'scope': 'Scripted provider, real SDK/plugin/binary; zero model inference.',
                    'requests': requests, 'row': row, 'grade': graded, 'native_receipt': receipt,
                    'binary_sha256': shared.sha(plan['binary']),
                    'source_sha256': {str(p.relative_to(ROOT)): shared.sha(p) for p in [
                        *sorted((ROOT / 'plugins/pi/extension').glob('*.ts')),
                        Path(__file__).resolve(), ROOT / options.worker,
                        ROOT / 'bench/mellum_pi_v1.py', ROOT / 'bench/ornith_full.py',
                        ROOT / 'bench/mellum_native_receipt_v1.py', ROOT / 'bench/pi_composition.py']}}
        options.out.write_text(json.dumps(evidence, indent=2) + '\n')
        assert graded['outcome'] == 'correct', graded
        assert len(requests) == (3 if options.followup_arguments else 2 if options.allow_fallback else 1), 'Unexpected model continuation'
        if options.allow_fallback:
            returned = next(r for r in reversed(row['tool_results']) if r['name'] == options.tool)
            assert not returned.get('is_error'), returned
            verification = returned['details']['verification']
            assert verification['verified'] is True, verification
            assert verification['report']['hash'] == row['final_sha256'], row
            print(json.dumps({'scope': 'Actual SDK fallback, not native termination', 'tool': options.tool, 'verified': True}))
        else:
            assert receipt is not None, row
            print(json.dumps(receipt, indent=2))
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
