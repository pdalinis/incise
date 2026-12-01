"""Paired provider replay of saved terminal turns; never executes model tool calls."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import time
import urllib.request
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'bench/sensenova_loop_9b_q8_terminal_hint_replay_v1_20261130_plan.json'
STOCK = '<tools>\n(none)\n\nAdditional tools may be available.\n</tools>'
CLOSED = '<tools>\n(none)\n</tools>'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(plan):
    jobs = []
    for index, case in enumerate(plan['cases']):
        pool = ROOT / case['pool']
        rows = [json.loads(line) for line in (pool / 'raw.jsonl').read_text().splitlines()]
        row = next(r for r in rows if r['raw']['task_id'] == case['task'])
        original = row['raw']['provider_requests'][-1]['payload']
        assert not original.get('tools') and not original.get('tool_choice')
        assert original['model'] == 'sensenova-loop-9b-q8'
        assert original['messages'][0]['role'] == 'system'
        assert original['messages'][0]['content'].count(STOCK) == 1
        assert original['stream'] is True
        treatment = copy.deepcopy(original)
        treatment['messages'][0]['content'] = treatment['messages'][0]['content'].replace(STOCK, CLOSED)
        restored = copy.deepcopy(treatment)
        restored['messages'][0]['content'] = restored['messages'][0]['content'].replace(CLOSED, STOCK)
        assert restored == original
        for arm in (['control', 'closed'] if index % 2 == 0 else ['closed', 'control']):
            jobs.append({'case': case, 'arm': arm, 'payload': original if arm == 'control' else treatment,
                         'original_final': row['raw']['final_content'], 'final_document': row['raw']['final_document'],
                         'original_raw_sha256': sha(pool / 'raw.jsonl')})
    return jobs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['cpu', 'run'])
    parser.add_argument('--plan', type=Path, default=DEFAULT)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    jobs = prepare(plan)
    output = ROOT / plan['cpu_evidence'] if args.mode == 'cpu' else ROOT / plan['results_dir']
    assert not output.exists(), 'Never overwrite replay evidence'
    if args.mode == 'cpu':
        output.write_text(json.dumps({'model_requests': 0, 'cases': len(plan['cases']), 'paired_payloads': len(jobs),
            'only_transformation': 'Remove exact stock additional-tools hint from an empty SDK tools section.',
            'jobs': jobs}, indent=2) + '\n')
        print('CPU replay preparation passed:', len(jobs), 'payloads; zero model requests')
        return
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).strip()
    for path, expected in plan['source_sha256'].items():
        assert sha(ROOT / path) == expected, path
    output.mkdir()
    (output / 'plan.json').write_bytes(args.plan.read_bytes())
    (output / 'executor_commit.txt').write_text(subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True))
    for index, job in enumerate(jobs):
        props = json.load(urllib.request.urlopen(plan['endpoint'] + '/props', timeout=8))
        assert all(props.get(k) == v for k, v in plan['runtime_signature'].items()), 'Runtime changed'
        assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint'] + '/slots', timeout=8)))
        started = datetime.now(timezone.utc).isoformat()
        before = time.monotonic()
        request = urllib.request.Request(plan['endpoint'] + '/v1/chat/completions',
            data=json.dumps(job['payload']).encode(), headers={'Content-Type': 'application/json'})
        lines, content, calls, usage, finishes = [], [], [], None, []
        error = None
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                for line in response:
                    text = line.decode().rstrip('\r\n')
                    lines.append(text)
                    if not text.startswith('data: ') or text == 'data: [DONE]':
                        continue
                    event = json.loads(text[6:])
                    if event.get('usage'): usage = event['usage']
                    for choice in event.get('choices', []):
                        if choice.get('finish_reason'): finishes.append(choice['finish_reason'])
                        delta = choice.get('delta', {})
                        if delta.get('content'): content.append(delta['content'])
                        if delta.get('tool_calls'): calls.extend(delta['tool_calls'])
        except Exception as failure:
            error = f'{type(failure).__name__}: {failure}'
        final = ''.join(content)
        row = {'index': index, **job, 'started_at_utc': started, 'elapsed_s': round(time.monotonic()-before, 3),
               'content': final, 'finish_reasons': finishes, 'tool_calls_not_executed': calls, 'usage': usage, 'sse_lines': lines, 'error': error,
               'natural_surface': not error and finishes == ['stop'] and bool(final.strip()) and not calls and not any(t in final for t in ('<tool_call', '<function='))}
        with (output / 'raw.jsonl').open('a') as file: file.write(json.dumps(row) + '\n')
        print(index, job['case']['task'], job['arm'], 'natural', row['natural_surface'], repr(final), flush=True)
        if error: break
    print('Replay finished; manual factual review required; no tool call executed')


if __name__ == '__main__':
    main()
