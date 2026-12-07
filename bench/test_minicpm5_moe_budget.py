#!/usr/bin/env python3
"""Actual Pi SDK transport-budget check with a malformed-call CPU provider."""
import importlib.util, json, os, subprocess, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('host', ROOT/'bench/minicpm5_moe_rc_full_v1.py')
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)


def main():
    work = Path(tempfile.mkdtemp(prefix='incise-minicpm5-moe-budget-')).resolve()
    (work/'home').mkdir(); (work/'tmp').mkdir(); (work/'project').mkdir()
    checkpoint = work/'project/note.txt'; checkpoint.write_text('unchanged\n')
    counts = []
    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            counts.append(request)
            message = {'role': 'assistant', 'content': '<function name="unavailable"></function>',
                       'tool_calls': [{'index': 0, 'id': '', 'type': 'function', 'function': {'name': '', 'arguments': '{}'}}]}
            base = {'id': 'cpu-budget', 'object': 'chat.completion.chunk', 'created': 0, 'model': host.MODEL}
            body = ('data: '+json.dumps({**base, 'choices': [{'index': 0, 'delta': message, 'finish_reason': None}]})+'\n\n'
                    +'data: '+json.dumps({**base, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}]})+'\n\ndata: [DONE]\n\n').encode()
            self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (work/'sandbox.sb').write_text(host.sandbox(work, server.server_port))
    environment = {k: os.environ[k] for k in ['PATH', 'HOME', 'LANG', 'USER', 'LOGNAME'] if k in os.environ}
    environment.update(INCISE_BIN=str(ROOT/'target/release/incise'), INCISE_PROFILE='auto', TMPDIR=str(work/'tmp'))
    evidence = []
    try:
        for kind in ['trial', 'session']:
            counts.clear()
            request = {'mode': 'run', 'cwd': str(work/'project'), 'agentDir': str(work/'home'),
                       'extension': str(ROOT/'plugins/pi/extension/index.ts'), 'piSdk': str(ROOT/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js'),
                       'endpoint': f'http://127.0.0.1:{server.server_port}/v1', 'model': {'id': host.MODEL}, 'tools': ['read'],
                       'prompt': 'What is two plus two?', 'maxTurns': 3, 'recordProviderRequests': True,
                       'checkpointPath': str(checkpoint), 'prompts': ['What is two plus two?']}
            command = ['/usr/bin/sandbox-exec', '-f', str(work/'sandbox.sb'), host.NODE, '--experimental-strip-types', str(ROOT/f'bench/minicpm5_moe_pi_{kind}_v1.mjs')]
            result = subprocess.run(command, input=json.dumps(request), text=True, capture_output=True, cwd=work/'project', env=environment, timeout=30)
            values = [json.loads(line.removeprefix('PI_BENCH_RESULT=')) for line in result.stdout.splitlines() if line.startswith('PI_BENCH_RESULT=')]
            assert result.returncode == 0 and values and values[-1]['capped'] is True, (kind, result.stdout, result.stderr)
            assert len(counts) == 3 and checkpoint.read_text() == 'unchanged\n', (kind, len(counts))
            evidence.append({'worker': kind, 'provider_requests': len(counts), 'capped': True, 'unchanged': True})
    finally:
        server.shutdown()
    print(json.dumps({'scope': 'Actual Pi SDK with malformed CPU responses; no inference.', 'checks': evidence}))


if __name__ == '__main__':
    main()
