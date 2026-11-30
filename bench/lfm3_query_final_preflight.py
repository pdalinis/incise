#!/usr/bin/env python3
"""Additional actual-SDK lifecycle and empty-tools parser preflights; CPU only."""
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import lfm3_query_final as c


def main():
    args=SimpleNamespace(node='node',binary=Path.home()/'.local/bin/incise',endpoint='http://127.0.0.1:8082/v1')
    manifest=json.loads(Path(str(c.PREFIX)+'_manifest.json').read_text());c.TARGETS.update(manifest['targets'])
    task=next(t for t in c.ALL_TASKS if t['id']=='fresh-read-high-priority');fallback=next(t for t in c.ALL_TASKS if t['id']=='fallback-or')
    read={'name':'read','arguments':{'path':task['fixture']}}
    write={'name':'write','arguments':{'path':task['fixture']},'currentSource':True}
    records=[]
    for condition in c.CONDITIONS:
      for name,calls,external in [('abandoned',[],False),('succeeded',[{'name':'table_query','arguments':{}}],False),('stale',[{'name':'table_query','arguments':{}}],True)]:
        with c.base.collector(),c.d.original.trial_sandbox() as sandbox:
            destination=c.d.original.copy_fixture(sandbox,task)
            trace=Path(str(c.PREFIX)+'_lifecycle_traces')/condition/name;trace.mkdir(parents=True,exist_ok=False)
            request=c.d.worker_request(args,sandbox,task,condition,1701,fixture=str(destination),traceDir=str(trace.resolve()))
            request['extension']=str(c.ROOT/'bench/lfm3_query_final.ts')
            request['rounds']=[{'prompt':c.base.prompt_for(task),'mockCalls':calls,'externalChange':external},
                {'prompt':c.base.prompt_for(fallback),'mockCalls':[read,write]}]
            env=c.d.worker_environment(args,sandbox,task,'lfm3-routed');env['INCISE_LFM3_PACKAGE_EXTENSION']=c.packages()[condition]['extension'];env['INCISE_LFM3_QUERY_FINAL']='1' if condition==c.CONDITIONS[1] else '0'
            proc=subprocess.run([args.node,str(c.ROOT/'bench/lfm3_read_gate_equivalence_trial.mjs')],input=json.dumps(request),text=True,capture_output=True,env=env,timeout=180,check=True)
            lines=[s.removeprefix(c.d.original.composition.RESULT_PREFIX) for s in proc.stdout.splitlines() if s.startswith(c.d.original.composition.RESULT_PREFIX)]
            if len(lines)!=1:raise RuntimeError('CPU result missing')
            result=json.loads(lines[0]);results=result['tool_results']
            if results[-1]['name']!='write' or results[-1]['is_error'] or results[-2]['name']!='read' or results[-2]['is_error']:raise RuntimeError('next-user fallback tools were not restored')
            query=next((r for r in results if r['name']=='table_query'),None)
            if name=='stale' and (not query or not query['is_error'] or 'changed' not in query['content'].lower()):raise RuntimeError('stale query did not refuse')
            payloads=[json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json'))]
            if name=='succeeded':
                second={t['function']['name'] for t in payloads[1].get('tools',[])}
                if second!=({'read'} if condition==c.CONDITIONS[0] else set()):raise RuntimeError('successful query did not transition correctly')
            if name=='stale' and {t['function']['name'] for t in payloads[1]['tools']}!={'table_query'}:raise RuntimeError('refusal incorrectly closed query tools')
            turns=[json.loads(p.read_text()) for p in sorted(trace.glob('turn-*.json'))]
            if any(t['off_target_files'] or t['fixture_missing'] for t in turns):raise RuntimeError('CPU confinement violation')
            subprocess.run([str(args.binary),'check',str(destination),'--json'],check=True,stdout=subprocess.DEVNULL)
            records.append({'condition':condition,'case':name,'trace_dir':str(trace.relative_to(c.ROOT)),'passed':True,'result':result})
            print('lifecycle',condition,name,'passed',flush=True)
    # Use an actual tool-less SDK payload, restore missing tools only for the
    # unchanged C++ probe interface, and require a plain response to parse.
    trace=c.ROOT/manifest['ceilings'][c.base.capsule_key(task['id'],c.CONDITIONS[1])]['trace_dir']
    payload=next(json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json')) if not json.loads(p.read_text()).get('tools'))
    normalized='tools' not in payload
    config={k:manifest['server_props'][k] for k in ('chat_template','bos_token','eos_token')}
    config['cases']=[{'id':'empty-tools-final','payload':{**payload,'tools':[]},'raw':'<think>Report is complete.</think>No matches.','delivered_calls':[]}]
    probe=Path('/private/tmp/incise-lfm3-20261115/raw-probe')
    with tempfile.TemporaryDirectory(prefix='lfm3-query-final-parser-') as directory:
        p=Path(directory)/'config.json';p.write_text(json.dumps(config))
        parser=json.loads(subprocess.check_output([str(probe),str(p)],text=True))
    if len(parser)!=1 or 'error' in parser[0] or not parser[0].get('same_calls_as_delivered') or not parser[0].get('content'):raise RuntimeError('empty-tools parser preflight failed')
    c.base.write_new(Path(str(c.PREFIX)+'_supplemental_preflight.json'),{'cases':records,'all_passed':True,'parser':parser,
        'empty_tools_normalized_for_parser_only':normalized,'manifest_sha256':c.d.original.composition.sha256_file(Path(str(c.PREFIX)+'_manifest.json')),
        'source_hashes':{name:c.d.original.composition.sha256_file(c.ROOT/name) for name in ('bench/lfm3_query_final_preflight.py','bench/lfm3_read_gate_equivalence_trial.mjs')}})
    print('Supplemental preflight passed: six actual-SDK multi-request cases plus pinned empty-tools parser.',flush=True)

if __name__=='__main__':main()
