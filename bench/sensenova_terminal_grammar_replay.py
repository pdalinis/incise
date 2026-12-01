"""Plain-text grammar replay; no response rewriting and no model tool execution."""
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

from sensenova_sse import read_sse
from sensenova_terminal_hint_replay import prepare as prepare_pairs

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'bench/sensenova_loop_9b_q8_terminal_grammar_replay_v1_20261130_plan.json'
GRAMMAR = 'root ::= [^<>]{1,360}'


def prepare(plan):
    jobs = []
    originals = [r for r in prepare_pairs(plan) if r['arm'] == 'control']
    for index, original in enumerate(originals):
        for arm in (['grammar', 'none_grammar'] if index % 2 == 0 else ['none_grammar', 'grammar']):
            job = copy.deepcopy(original); job['arm'] = arm
            payload = job['payload']; assert 'grammar' not in payload
            payload['grammar'] = GRAMMAR
            if arm == 'none_grammar': payload['tool_choice'] = 'none'
            restored = copy.deepcopy(payload); del restored['grammar']
            if arm == 'none_grammar': del restored['tool_choice']
            assert restored == original['payload']
            jobs.append(job)
    return jobs


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('mode',choices=['cpu','run'])
    parser.add_argument('--plan',type=Path,default=DEFAULT);args=parser.parse_args()
    plan=json.loads(args.plan.read_text());jobs=prepare(plan)
    output=ROOT/(plan['cpu_evidence'] if args.mode=='cpu' else plan['results_dir'])
    assert not output.exists(),'Never overwrite replay evidence'
    if args.mode=='cpu':
        output.write_text(json.dumps({'model_requests':0,'payloads':len(jobs),'grammar':GRAMMAR,'jobs':jobs},indent=2)+'\n')
        print('CPU prepared14 exact-prefix payloads; zero model requests');return
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip()
    for path,expected in plan['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected,path
    output.mkdir();(output/'plan.json').write_bytes(args.plan.read_bytes());(output/'executor_commit.txt').write_text(subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True))
    disabled=set()
    for index,job in enumerate(jobs):
        if job['arm'] in disabled:continue
        props=json.load(urllib.request.urlopen(plan['endpoint']+'/props',timeout=8));assert all(props.get(k)==v for k,v in plan['runtime_signature'].items())
        assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint']+'/slots',timeout=8)))
        attempt={'index':index,**job,'started_at_utc':datetime.now(timezone.utc).isoformat()}
        (output/f'attempt-{index:02}.json').write_text(json.dumps(attempt,indent=2)+'\n')
        before=time.monotonic();status=None
        request=urllib.request.Request(plan['endpoint']+'/v1/chat/completions',data=json.dumps(job['payload']).encode(),headers={'Content-Type':'application/json'})
        result={'content':'','sse_lines':[],'tool_calls':[],'finish_reasons':[],'usage':None,'done':False,'protocol_error':None}
        with (output/f'stream-{index:02}.jsonl').open('a') as journal:
            def retain(line):
                journal.write(json.dumps(line)+'\n');journal.flush()
            try:
                with urllib.request.urlopen(request,timeout=180) as response:result=read_sse(response,retain)
            except urllib.error.HTTPError as failure:
                status=failure.code;result['protocol_error']={'code':status,'message':failure.read().decode(errors='replace')}
            except Exception as failure:
                result['protocol_error']={'message':f'{type(failure).__name__}: {failure}'}
        final=result['content'];valid_text=1<=len(final)<=360 and '<' not in final and '>' not in final
        natural=not result['protocol_error'] and result['done'] and result['finish_reasons']==['stop'] and valid_text and bool(final.strip()) and not result['tool_calls']
        row={**attempt,**result,'elapsed_s':round(time.monotonic()-before,3),'valid_plain_grammar':valid_text,'natural_surface':natural,'http_error_status':status}
        with (output/'raw.jsonl').open('a') as file:file.write(json.dumps(row)+'\n')
        print(index,job['case']['task'],job['arm'],'natural',natural,repr(final),'error',result['protocol_error'],flush=True)
        if result['protocol_error']:
            if status and 400<=status<500:disabled.add(job['arm'])
            else:break
    print('Grammar replay finished; manual factual review required; no tool execution')


if __name__=='__main__':main()
