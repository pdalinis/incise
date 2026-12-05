"""Unmodified installed Hermes invocation with an explicit recorded turn budget."""
from pathlib import Path
import subprocess
import time

import hermes_full as host


def invoke_hermes(args, prompt, condition, seed, trace, *, turn_cap):
    assert isinstance(turn_cap, int) and 1 <= turn_cap <= 16
    command = [args.hermes, 'chat', '--query-file', '-', '--oneshot', '--format', 'stream-json',
        '--reasoning', 'none', '--model', args.model_alias, '--provider', args.provider,
        '--toolsets', 'incise', '--max-turns', str(turn_cap), '--run-budget', str(args.run_budget),
        '--in', str(Path(args.sandbox).resolve()), '--ignore-rules', '--source', 'tool']
    started = time.monotonic()
    process = subprocess.run(command, input=prompt, text=True, capture_output=True, timeout=args.timeout,
        env=host.request_environment(args, condition=condition, seed=seed, trace=trace))
    elapsed = time.monotonic() - started
    events = host.parse_json_lines(process.stdout)
    calls, results, terminal = host.normalized_events(events)
    traces = host.parse_json_lines(trace.read_text() if trace.exists() else '')
    error = terminal.get('error')
    if process.returncode and not error:
        error = ('ordinary empty response after Hermes retries' if "didn't produce a reply" in str(terminal.get('text') or '')
                 else process.stderr.strip() or f'hermes exited {process.returncode}')
    return {'elapsed_s': round(elapsed, 3), 'events': events, 'tool_calls': calls, 'tool_results': results,
        'final_content': terminal.get('text', ''), 'completion_tokens': (terminal.get('tokens') or {}).get('output', 0),
        'input_tokens': (terminal.get('tokens') or {}).get('input', 0),
        'n_turns': sum(row.get('event') == 'request' for row in traces),
        'provider_requests': [row for row in traces if row.get('event') == 'request'],
        'route_plans': [row for row in traces if row.get('event') == 'plan'],
        'stderr': process.stderr, 'exit_code': process.returncode, 'error': str(error) if error else None,
        'invocation': {'argv': command, 'turn_cap': turn_cap, 'unmodified_installed_cli': True}}
