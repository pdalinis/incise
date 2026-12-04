"""Prove the terminal-turn observer fix with the actual SDK and a scripted provider."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists()
    plan = json.loads((ROOT / 'bench/mellum_pi_kb_regression_v3_20261204_plan.json').read_text())
    private = Path(tempfile.mkdtemp(prefix='incise-mellum-turn-limit-', dir='/private/tmp'))
    extension = private / 'extension'
    extension.mkdir()
    (extension / 'index.ts').write_text('export default function() {}\n')
    (private / 'package.json').write_text('{"type":"module","version":"0.0.0"}\n')
    shutil.copyfile(ROOT / 'corpus/sections/deep-nesting.md', private / 'note.md')
    requests = []

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append(payload)
            if len(requests) == 1:
                delta = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'read-proof',
                    'type': 'function', 'function': {'name': 'read', 'arguments': '{"path":"note.md"}'}}]}
                finish = 'tool_calls'
            else:
                delta, finish = {'role': 'assistant', 'content': 'Read completed.'}, 'stop'
            base = {'id': 'cpu', 'object': 'chat.completion.chunk', 'created': 0, 'model': plan['model_definition']['id']}
            chunks = [{**base, 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]},
                      {**base, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': finish}],
                       'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}]
            body = (''.join('data: ' + json.dumps(c) + '\n\n' for c in chunks) + 'data: [DONE]\n\n').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    evidence = {'scope': 'Scripted provider, actual installed Pi SDK; zero model inference.', 'workers': {}}
    try:
        for worker in ('bench/sensenova_native_trial.mjs', 'bench/mellum_native_trial_v2.mjs'):
            requests.clear()
            request = {'mode': 'run', 'cwd': str(private), 'agentDir': str(private / (Path(worker).stem + '-agent')),
                       'extension': str(extension / 'index.ts'), 'piSdk': plan['pi_sdk'],
                       'endpoint': f'http://127.0.0.1:{server.server_port}/v1', 'tools': ['read'],
                       'model': plan['model_definition'], 'maxTurns': 2, 'prompt': 'Read note.md and report completion.',
                       'recordProviderRequests': True, 'recordProviderPayloads': True}
            process = subprocess.run(['node', str(ROOT / worker)], input=json.dumps(request), text=True,
                                     capture_output=True, timeout=90, check=True)
            values = [s[len('PI_BENCH_RESULT='):] for s in process.stdout.splitlines() if s.startswith('PI_BENCH_RESULT=')]
            assert len(values) == 1, process.stdout
            row = json.loads(values[0])
            assert len(requests) == row['n_turns'] == 2, row
            assert row['final_content'] == 'Read completed.' and not row.get('error'), row
            assert not any(r.get('is_error') for r in row['tool_results']), row
            assert row['capped'] == (worker == 'bench/sensenova_native_trial.mjs'), row
            evidence['workers'][worker] = {'row': row, 'requests': list(requests)}
        with args.out.open('x') as stream:
            stream.write(json.dumps(evidence, indent=2) + '\n')
        print('Actual SDK reproduced false cap in old observer and complete final turn in revised observer.')
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
