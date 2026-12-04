"""Installed-Hermes KB evaluation with typed frozen expectations and retained native transport."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import urllib.error
import urllib.request

import ceiling
import hermes_full as host
import inkling_hermes as setup_host
import mellum_pi_v1 as shared
from mellum_hermes_invoke_v1 import invoke_hermes
import pi_composition as pi
from mellum_kb_pi_v4 import grade_case

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['cpu', 'run'])
    parser.add_argument('--plan', required=True, type=Path)
    options = parser.parse_args()
    plan = json.loads(options.plan.read_text())
    if options.mode == 'run' and plan.get('entry_verification'):
        entry = json.loads((ROOT / plan['entry_verification']).read_text())
        assert entry.get('candidate_gate') is True, 'Candidate entry gate has not passed'
    for file, digest in plan['source_sha256'].items():
        assert shared.sha(ROOT / file) == digest, file
    if plan.get('binary_sha256'):
        assert shared.sha(plan['binary']) == plan['binary_sha256']
    output = ROOT / plan['results_dir']
    output.mkdir(exist_ok=True)
    if options.mode == 'run':
        cpu = json.loads((output / 'cpu-analysis.json').read_text())
        assert cpu['n'] == cpu['correct'] == len(plan['tasks']) * len(plan['seeds']) and not cpu['incorrect_changed']
    suffix = 'cpu' if options.mode == 'cpu' else 'raw'
    assert not (output / (suffix + '.jsonl')).exists(), 'Never overwrite results'
    state = {'step': 0, 'calls': [], 'trace': None, 'task_id': None}

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body, kind='application/json'):
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.send(200, json.dumps({'object': 'list', 'data': [
                {'id': plan['model'], 'object': 'model'}]}).encode())

        def do_POST(self):
            raw = self.rfile.read(int(self.headers['Content-Length']))
            payload = json.loads(raw)
            started = time.monotonic()
            if options.mode == 'run':
                request = urllib.request.Request(plan['server'] + self.path, data=raw,
                    headers={'Content-Type': 'application/json'})
                try:
                    with urllib.request.urlopen(request, timeout=150) as r:
                        code, kind, body = r.status, r.headers.get('Content-Type', 'application/json'), r.read()
                except urllib.error.HTTPError as error:
                    code, kind, body = error.code, error.headers.get('Content-Type', 'application/json'), error.read()
            else:
                names = [t['function']['name'] for t in payload.get('tools', [])]
                trace = host.parse_json_lines(Path(state['trace']).read_text()) if Path(state['trace']).exists() else []
                active = next((r.get('route_tool') for r in reversed(trace) if r.get('event') == 'plan'), None)
                pending = ([{'name': active, 'arguments': {}}] if active else state['calls'])
                if plan.get('cpu_probe_discovery'):
                    pending = [{'name': 'tool_search', 'arguments': {'queries': ['frontmatter set string', 'section insert'], 'limit': 5}}] + pending
                if names and state['step'] < len(pending):
                    # Hermes only executes one local entry per tool_call envelope.
                    calls = pending[state['step']:state['step'] + 1]
                    if 'tool_call' in names and not all(c['name'] in names for c in calls):
                        calls = [{'name': 'tool_call', 'arguments': {'calls': calls}}]
                    message = {'role': 'assistant', 'content': None, 'tool_calls': [
                        {'id': f"cpu-{state['step']}", 'type': 'function', 'function': {'name': c['name'],
                         'arguments': json.dumps(c['arguments'])}} for c in calls]}
                    choice = payload.get('tool_choice')
                    if isinstance(choice, dict) and choice.get('type') == 'function':
                        expected = choice['function']['name']
                        assert all(c['function']['name'] == expected for c in message['tool_calls']), (choice, message)
                    finish = 'tool_calls'
                    state['step'] += 1
                else:
                    message, finish = {'role': 'assistant', 'content': 'Completed.'}, 'stop'
                event = {'id': 'cpu', 'object': 'chat.completion', 'created': 0, 'model': plan['model']}
                usage = {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}
                if payload.get('stream'):
                    delta = dict(message)
                    if delta.get('tool_calls'):
                        delta['tool_calls'] = [dict(c, index=i) for i, c in enumerate(delta['tool_calls'])]
                    chunks = [{**event, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]},
                        {**event, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': finish}], 'usage': usage}]
                    body = (''.join('data: ' + json.dumps(c) + '\n\n' for c in chunks) + 'data: [DONE]\n\n').encode()
                    kind = 'text/event-stream'
                else:
                    body = json.dumps({**event, 'choices': [{'index': 0, 'message': message, 'finish_reason': finish}], 'usage': usage}).encode()
                    kind = 'application/json'
                code = 200
            shared.append(output / (suffix + '-transport.jsonl'), {'task_id': state['task_id'], 'seed': state['seed'],
                'request': payload, 'status': code, 'content_type': kind,
                'response': body.decode(), 'elapsed_s': time.monotonic() - started})
            self.send(code, body, kind)

    proxy = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    private = Path(tempfile.mkdtemp(prefix='incise-mellum-hermes-', dir='/private/tmp'))
    args = setup_host.configure(plan, f'http://127.0.0.1:{proxy.server_port}/v1',
                               home=private / 'home', sandbox=private / 'fixtures')
    config_path = Path(args.hermes_home) / 'config.yaml'
    config = json.loads(config_path.read_text())

    def rename(value):
        if isinstance(value, str):
            return value.replace('inkling-2-mini-q3', plan['model']).replace('inkling-local', 'mellum-local')
        if isinstance(value, dict):
            return {rename(k): rename(v) for k, v in value.items()}
        if isinstance(value, list):
            return [rename(v) for v in value]
        return value

    config = rename(config)
    config['providers']['mellum-local']['extra_body'] = plan['sampling']
    config['agent']['context_length'] = 65536
    config_path.write_text(json.dumps(config, indent=2) + '\n')
    args.condition, args.provider = 'candidate', 'mellum-local'
    args.model_alias = args.backend_model = plan['model']
    args.timeout, args.run_budget = 180, 150
    host.PROFILES = {'candidate': ('safe-routed', plan.get('model_family', 'unknown'))}
    wrapper = private / 'incise'
    wrapper.write_bytes((ROOT / 'bench/mellum_checking_cli_v2.py').read_bytes())
    wrapper.chmod(0o755)
    args.binary = str(wrapper)
    os.environ['MELLUM_REAL_INCISE'] = plan['binary']
    tasks = {t['id']: t for t in json.loads((ROOT / plan['cases']).read_text())['cases']}
    os.environ['MELLUM_BINARY_SHA256'] = plan['binary_sha256']
    host.ROUTED_TABLE_TASKS |= {'get-whole-table', 'get-ordinal-table'}
    rows = []
    try:
        for seed, name in ((seed, name) for seed in plan['seeds'] for name in plan['tasks']):
            task = tasks[name]
            fixture_root = host.reset_sandbox(Path(args.sandbox), task)
            fixture = fixture_root / task['fixture']
            before = host.read_text(fixture)
            trace = fixture_root / f'trace-{name}--s{seed}.jsonl'
            os.environ['MELLUM_ALLOWED_FILE'] = str(fixture)
            os.environ['MELLUM_CLI_TRACE'] = str(output / f'{name}--s{seed}--{suffix}-cli.jsonl')
            state.update(step=0, trace=str(trace), task_id=name, seed=seed)
            ideal = json.loads(json.dumps(task))
            state['calls'] = []
            for operation in ideal['expected_operations']:
                item = {'op': 'frontmatter-set' if operation['operation'] == 'frontmatter-set-typed' else operation['operation'], 'args': operation['arguments']}
                tool, values = ceiling.as_tool_call(ideal, 'compose_5', item)
                state['calls'].append({'name': tool, 'arguments': values})
            if options.mode == 'run':
                assert shared.get('/props') == plan['runtime'], 'Runtime changed'
                assert not any(s.get('is_processing') for s in shared.get('/slots')), 'Server busy'
            result = invoke_hermes(args, f"In `{task['fixture']}`: {task['instruction']}", 'candidate', seed, trace, turn_cap=plan['turn_cap'])
            after = host.read_text(fixture)
            row = {**result, 'task_id': name, 'seed': seed, 'family': task['family'],
                'initial_sha256': pi.sha256_bytes(before.encode()), 'final_sha256': pi.sha256_bytes(after.encode()),
                'final_document': after}
            cli_trace = Path(os.environ['MELLUM_CLI_TRACE'])
            records = host.parse_json_lines(cli_trace.read_text()) if cli_trace.exists() else []
            row['host_inspections'] = [r for r in records if r.get('exit') == 0
                and r.get('reader_report') and r.get('binary_sha256') == plan['binary_sha256']
                and len(r.get('argv', [])) > 1 and Path(r['argv'][1]).resolve() == fixture.resolve()]
            row['cli_trace'] = str(cli_trace.relative_to(ROOT))
            row.update(grade_case(task, row, before, after))
            outcome = 'correct' if row['mechanical_pass'] and (options.mode == 'cpu' or row['workflow_pass']) else 'incorrect'
            row.update(outcome=outcome, document_outcome='correct' if row['mechanical_pass'] else 'incorrect' if before != after else None)
            shared.append(output / (suffix + '.jsonl'), row)
            rows.append(row)
            print(options.mode, name, seed, outcome, row['elapsed_s'], row['completion_tokens'], row['error'], flush=True)
            if row['error']:
                raise RuntimeError(row['error'])
            if options.mode == 'cpu':
                assert outcome == 'correct', row
                if plan.get('cpu_probe_discovery'):
                    discovery = [json.loads(r['content']) for r in row['tool_results']
                                 if r['name'] == 'tool_search' and not r.get('is_error')]
                    assert len(discovery) == 1 and discovery[0].get('incise_scope'), row
                    # The scope itself is emitted by the real installed plugin.
                    assert not (set(discovery[0]['tools']) & set(discovery[0]['incise_scope']['inactive_tools_omitted']))

        summary = {'n': len(rows), 'correct': sum(r['outcome'] == 'correct' for r in rows),
                   'incorrect_changed': [r['task_id'] for r in rows if r['document_outcome'] not in (None, 'correct')],
                   'scope': f"Installed Hermes, explicit safe-routed with {plan.get('model_family', 'unknown')} family. Reply factuality separately reviewed; CPU provider is scripted."}
        (output / (suffix + '-analysis.json')).write_text(json.dumps(summary, indent=2) + '\n')
        print(json.dumps(summary, indent=2))
    finally:
        proxy.shutdown()


if __name__ == '__main__':
    main()
