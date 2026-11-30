#!/usr/bin/env python3
"""CPU-only package equivalence on recorded LFM3 responses and lifecycle probes."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import lfm3_query_guidance as measured

ROOT=measured.ROOT
WORK=Path('/private/tmp/incise-lfm3-guidance-integration-20261121')
PREFIX=ROOT/'bench/results/lfm3_guidance_equivalence_v1_20261121'
SOURCE=ROOT/'bench/results/lfm3_query_guidance_v1_20261120'
sha=measured.d.original.composition.sha256_file

def path(suffix):return Path(str(PREFIX)+suffix)

def normalized_result(result):
    return {k:result.get(k) for k in ('error','capped','tool_calls','tool_results','final_content')}

def cases(manifest):
    tasks={t['id']:t for t in measured.ALL_TASKS}
    for line in Path(str(SOURCE)+'_sessions.jsonl').read_text().splitlines():
        row=json.loads(line)
        if row['condition']!=measured.CONDITIONS[1]:continue
        trace=ROOT/row['trace_dir'];raws=sorted(trace.glob('raw-*.json'))
        wires=[json.loads(p.read_text())['wire'] for p in raws]
        yield {'id':f'live-{row["task_id"]}-{row["seed"]}','kind':'recorded-wire','task':tasks[row['task_id']],
               'seed':row['seed'],'request_extra':{'replayWires':wires},'original_document':row['checkpoints']['8']['final_document'],'original_result':normalized_result(row['worker_result']),
               'source_raw_hashes':{str(p.relative_to(ROOT)):sha(p) for p in raws}}
    for task in measured.ALL_TASKS:
        target=manifest['targets'][measured.CONDITIONS[1]][task['id']]
        if target:
            before=(ROOT/task['fixture']).read_text()
            calls=[{'name':'edit','arguments':{'path':task['fixture'],'edits':[{'oldText':before,'newText':'FORBIDDEN'}]}},
                   {'name':'write','arguments':{'path':task['fixture'],'content':'FORBIDDEN'}},
                   {'name':'read','arguments':{'path':task['fixture']}},
                   {'name':target,'arguments':{}}, {'name':'read','arguments':{'path':task['fixture']}}]
        elif task.get('fallback'):calls=[{'name':'read','arguments':{'path':task['fixture']}}]
        else:calls=measured.base.standard_ideal_calls(task)
        yield {'id':'preflight-'+task['id'],'kind':'ideal-calls','task':task,'seed':1801,'request_extra':{'mockCalls':calls}}
    task=tasks['fresh-read-high-priority']
    for profile in ('standard','safe-routed','auto'):
        yield {'id':'profile-'+profile,'kind':'other-profile','profile':profile,'task':task,'seed':1801,'request_extra':{'mockCalls':[]}}
    fallback=tasks['fallback-or'];read={'name':'read','arguments':{'path':task['fixture']}}
    write={'name':'write','arguments':{'path':task['fixture']},'currentSource':True}
    for name,first in [('abandoned',{'mockCalls':[]}),('succeeded',{'mockCalls':[{'name':'table_query','arguments':{}}]}),
                       ('stale',{'mockCalls':[{'name':'table_query','arguments':{}}],'externalChange':True})]:
        rounds=[{'prompt':measured.base.prompt_for(task),**first},
                {'prompt':measured.base.prompt_for(fallback),'mockCalls':[read,write]}]
        yield {'id':'lifecycle-'+name,'kind':'lifecycle','task':task,'seed':1801,'request_extra':{'rounds':rounds}}

def actor(args,case,mode,old_entry,new_entry,manifest):
    task=case['task'];condition=measured.CONDITIONS[1]
    with measured.base.collector(),measured.d.original.trial_sandbox() as sandbox:
        destination=measured.d.original.copy_fixture(sandbox,task)
        trace=Path(str(PREFIX)+'_traces')/case['id']/mode;trace.mkdir(parents=True,exist_ok=False)
        request=measured.d.worker_request(args,sandbox,task,condition,case['seed'],fixture=str(destination),traceDir=str(trace.resolve()))
        request.update(case['request_extra'])
        plain=case['kind']=='other-profile'
        request['extension']=str(ROOT/('bench/lfm3_package_extension.ts' if mode=='integrated' or plain else 'bench/lfm3_query_guidance.ts'))
        env=measured.d.worker_environment(args,sandbox,task,'lfm3-routed')
        env['INCISE_PROFILE']=case.get('profile','lfm3-routed')
        env['INCISE_LFM3_PACKAGE_EXTENSION']=old_entry if mode=='measured-wrapper' else new_entry
        env['INCISE_LFM3_QUERY_GUIDANCE']='1'
        proc=subprocess.run([args.node,str(ROOT/'bench/lfm3_read_gate_equivalence_trial.mjs')],input=json.dumps(request),text=True,
                            capture_output=True,env=env,timeout=180)
        if proc.returncode:raise RuntimeError(f'{case["id"]} {mode}: {proc.stderr[-2500:]} {proc.stdout[-1000:]}')
        records=[line.removeprefix(measured.d.original.composition.RESULT_PREFIX) for line in proc.stdout.splitlines() if line.startswith(measured.d.original.composition.RESULT_PREFIX)]
        if len(records)!=1:raise RuntimeError('missing unique CPU replay result')
        result=json.loads(records[0]);requests=[p.read_bytes() for p in sorted(trace.glob('request-*.json'))]
        turns=[json.loads(p.read_text()) for p in sorted(trace.glob('turn-*.json'))]
        if result.get('error') or any(t['off_target_files'] or t['fixture_missing'] for t in turns):raise RuntimeError('replay worker failure or confinement violation')
        document=destination.read_bytes()
        if case['kind']=='recorded-wire' and document.decode()!=case['original_document']:raise RuntimeError('replay document differs from original recorded outcome')
        if case['kind']=='recorded-wire' and normalized_result(result)!=case['original_result']:raise RuntimeError('replay tool/model results differ from original')
        if case['kind']=='ideal-calls':
            target=manifest['targets'][condition][task['id']]
            results=result['tool_results']
            if target:
                blocked=[r for r in results if r['name'] in ('read','edit','write') and r['is_error']]
                if len(blocked)!=3 or any('not found' not in r['content'].lower() for r in blocked):raise RuntimeError('native gate preflight failed')
                if results[-1]['name']!='read' or results[-1]['is_error']:raise RuntimeError('post-route read restore failed')
                successes=[r for r in results if r['name']==target and not r['is_error']]
                if len(successes)!=1:raise RuntimeError('ideal bound route failed')
                cap=manifest['capsules'][measured.base.capsule_key(task['id'],condition)]
                if successes[0]['details']['resolvedArguments']!=cap['resolved_arguments']:raise RuntimeError('resolved arguments changed')
                if measured.base.is_read(task) and successes[0]['details'].get('report')!=cap['report']:raise RuntimeError('exact report changed')
            if 'expected_document' in task and document.decode()!=task['expected_document']:raise RuntimeError('ideal document golden mismatch')
        if case['kind']=='lifecycle':
            results=result['tool_results']
            if results[-1]['name']!='write' or results[-1]['is_error'] or results[-2]['name']!='read' or results[-2]['is_error']:raise RuntimeError('next-user fallback did not restore native tools')
            if case['id'].endswith('stale'):
                query=next(r for r in results if r['name']=='table_query')
                if not query['is_error'] or 'changed' not in query['content'].lower():raise RuntimeError('stale-source query was not refused')
        subprocess.run([str(args.binary),'check',str(destination),'--json'],check=True,stdout=subprocess.DEVNULL)
        return {'requests':requests,'result':normalized_result(result),'document':document,'trace_dir':str(trace.relative_to(ROOT))}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--node',default='node')
    parser.add_argument('--binary',type=Path,default=Path.home()/'.local/bin/incise');parser.add_argument('--endpoint',default='http://127.0.0.1:8082/v1')
    args=parser.parse_args()
    WORK.mkdir(exist_ok=True)
    manifest=json.loads(Path(str(SOURCE)+'_manifest.json').read_text());measured.TARGETS.update(manifest['targets'])
    candidate=json.loads((ROOT/'bench/results/lfm3_guidance_integration_v1_20261121_package.json').read_text());old=manifest['packages'][measured.CONDITIONS[1]]
    if sha(args.binary)!=manifest['binary_sha256']:raise RuntimeError('CLI identity changed')
    for package in (old,candidate):
        if sha(ROOT/package['archive'])!=package['archive_sha256']:raise RuntimeError('package archive changed')
        for name,digest in package['files'].items():
            if sha(Path(package['extension']).parent.parent/name)!=digest:raise RuntimeError('extracted package changed')
    if sha(ROOT/'bench/lfm3_query_guidance.ts')!=manifest['source_hashes']['bench/lfm3_query_guidance.ts']:raise RuntimeError('measured wrapper changed')
    all_cases=list(cases(manifest));records=[]
    if len(all_cases)!=58:raise RuntimeError('equivalence population changed')
    with path('_comparisons.jsonl').open('x') as pool,path('_exchanges.jsonl').open('x') as exchanges:
        for case in all_cases:
            old_run=actor(args,case,'measured-wrapper',old['extension'],candidate['extension'],manifest)
            new_run=actor(args,case,'integrated',old['extension'],candidate['extension'],manifest)
            equal={'provider_requests_equal':old_run['requests']==new_run['requests'],'tool_results_equal':old_run['result']==new_run['result'],'final_document_equal':old_run['document']==new_run['document']}
            record={'id':case['id'],'kind':case['kind'],**equal,'requests':len(old_run['requests']),
                    'request_hashes':{mode:[hashlib.sha256(p).hexdigest() for p in run['requests']] for mode,run in [('measured-wrapper',old_run),('integrated',new_run)]},
                    'document_sha256':hashlib.sha256(old_run['document']).hexdigest(),
                    'source_raw_hashes':case.get('source_raw_hashes',{}),'traces':{mode:run['trace_dir'] for mode,run in [('measured-wrapper',old_run),('integrated',new_run)]}}
            pool.write(json.dumps(record)+'\n');pool.flush();os.fsync(pool.fileno());records.append(record)
            exchanges.write(json.dumps({'id':case['id'],'provider_requests':[json.loads(p) for p in old_run['requests']],
                                        'model_and_tool_results':old_run['result'],'final_document':old_run['document'].decode()})+'\n');exchanges.flush()
            print(f'CPU equivalence {len(records)}/58 {case["id"]}: '+str(all(equal.values())),flush=True)
            if not all(equal.values()):raise RuntimeError('equivalence mismatch; preserved both traces')
    evidence={'status':'complete','cases':len(records),'sdk_sessions':len(records)*2,'provider_request_pairs':sum(r['requests'] for r in records),
              'all_equal':True,'scope':'CPU-only exact saved-wire replay plus ideal/lifecycle/profile probes; no model inference.',
              'case_groups':{k:sum(r['kind']==k for r in records) for k in {r['kind'] for r in records}},
              'source_manifest_sha256':sha(Path(str(SOURCE)+'_manifest.json')),'source_pool_sha256':sha(Path(str(SOURCE)+'_sessions.jsonl')),
              'candidate_archive_sha256':candidate['archive_sha256'],'measured_archive_sha256':old['archive_sha256'],
              'cli_sha256':sha(args.binary),'comparison_pool_sha256':sha(path('_comparisons.jsonl')),'exchanges_sha256':sha(path('_exchanges.jsonl')),
              'source_hashes':{n:sha(ROOT/n) for n in ('bench/lfm3_guidance_equivalence.py','bench/lfm3_read_gate_equivalence_trial.mjs','plugins/pi/extension/index.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/extension/lfm3-pending-read.ts','plugins/pi/extension/lfm3-read.ts')}}
    measured.base.write_new(path('_analysis.json'),evidence)
    print(json.dumps(evidence),flush=True)

if __name__=='__main__':main()
