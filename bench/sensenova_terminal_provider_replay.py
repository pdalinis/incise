"""Provider-boundary replay screen. No model tool calls are ever executed."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from sensenova_terminal_hint_replay import prepare as prepare_pairs

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'bench/sensenova_loop_9b_q8_terminal_provider_replay_v1_20261130_plan.json'
SUMMARY_FORMAT = {'type': 'json_schema', 'json_schema': {'name': 'incise_completed_change', 'strict': True,
    'schema': {'type': 'object', 'properties': {'summary': {'type': 'string', 'minLength': 1, 'maxLength': 240,
        'pattern': '^[^<>]{1,240}$'}}, 'required': ['summary'], 'additionalProperties': False}}}


def prepare(plan):
    originals = [r for r in prepare_pairs(plan) if r['arm'] == 'control']
    jobs = []
    arms = ['lowtemp', 'no_tools', 'summary']
    for index, original in enumerate(originals):
        for arm in arms[index % 3:] + arms[:index % 3]:
            job = copy.deepcopy(original)
            job['arm'] = arm
            payload = job['payload']
            restored = copy.deepcopy(payload)
            if arm == 'lowtemp':
                payload['temperature'] = 0.2
                restored = copy.deepcopy(payload); restored['temperature'] = original['payload']['temperature']
            elif arm == 'no_tools':
                assert 'tool_choice' not in payload
                payload['tool_choice'] = 'none'
                restored = copy.deepcopy(payload); del restored['tool_choice']
            else:
                assert 'response_format' not in payload
                payload['response_format'] = copy.deepcopy(SUMMARY_FORMAT)
                restored = copy.deepcopy(payload); del restored['response_format']
            assert restored == original['payload']
            jobs.append(job)
    return jobs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['cpu', 'run'])
    parser.add_argument('--plan', type=Path, default=DEFAULT)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text()); jobs = prepare(plan)
    output = ROOT / (plan['cpu_evidence'] if args.mode == 'cpu' else plan['results_dir'])
    assert not output.exists(), 'Never overwrite replay evidence'
    if args.mode == 'cpu':
        output.write_text(json.dumps({'model_requests': 0, 'cases': 7, 'payloads': len(jobs), 'jobs': jobs}, indent=2)+'\n')
        print('CPU preparation passed:', len(jobs), 'payloads; zero model requests')
        return
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).strip()
    for path, expected in plan['source_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == expected, path
    output.mkdir(); (output/'plan.json').write_bytes(args.plan.read_bytes())
    (output/'executor_commit.txt').write_text(subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True))
    disabled = set()
    for index, job in enumerate(jobs):
        if job['arm'] in disabled: continue
        props = json.load(urllib.request.urlopen(plan['endpoint']+'/props',timeout=8))
        assert all(props.get(k)==v for k,v in plan['runtime_signature'].items()), 'Runtime changed'
        assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint']+'/slots',timeout=8)))
        started = datetime.now(timezone.utc).isoformat(); before = time.monotonic()
        lines, content, calls, finishes = [], [], [], []
        error = status = usage = None
        request = urllib.request.Request(plan['endpoint']+'/v1/chat/completions',data=json.dumps(job['payload']).encode(),
                                         headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(request,timeout=180) as response:
                for line in response:
                    text=line.decode().rstrip('\r\n'); lines.append(text)
                    if not text.startswith('data: ') or text=='data: [DONE]':continue
                    event=json.loads(text[6:])
                    if event.get('usage'):usage=event['usage']
                    for choice in event.get('choices',[]):
                        if choice.get('finish_reason'):finishes.append(choice['finish_reason'])
                        delta=choice.get('delta',{})
                        if delta.get('content'):content.append(delta['content'])
                        if delta.get('tool_calls'):calls.extend(delta['tool_calls'])
        except urllib.error.HTTPError as failure:
            status=failure.code; error=failure.read().decode(errors='replace')
        except Exception as failure:
            error=f'{type(failure).__name__}: {failure}'
        raw=''.join(content); final=raw; valid_envelope=True
        if job['arm']=='summary':
            try:
                envelope=json.loads(raw)
                assert isinstance(envelope,dict) and set(envelope)=={'summary'}
                final=envelope['summary']
                assert isinstance(final,str) and 1<=len(final)<=240 and '<' not in final and '>' not in final
            except (ValueError,AssertionError,TypeError):
                valid_envelope=False; final=''
        natural=not error and valid_envelope and finishes==['stop'] and bool(final.strip()) and not calls and not any(t in final for t in ('<tool_call','<function='))
        row={'index':index,**job,'started_at_utc':started,'elapsed_s':round(time.monotonic()-before,3),'raw_content':raw,
             'content':final,'valid_envelope':valid_envelope,'tool_calls_not_executed':calls,'finish_reasons':finishes,
             'usage':usage,'sse_lines':lines,'error':error,'http_error_status':status,'natural_surface':natural}
        with (output/'raw.jsonl').open('a') as file:file.write(json.dumps(row)+'\n')
        print(index,job['case']['task'],job['arm'],'natural',natural,repr(final),'error',error,flush=True)
        if error:
            if status and 400<=status<500:disabled.add(job['arm'])
            else:break
    print('Replay screen finished; manual factual review required; no tool call executed')


if __name__=='__main__':main()
