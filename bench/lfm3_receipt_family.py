#!/usr/bin/env python3
"""Full supported read-family retention of the unchanged filtered-query receipt."""
from __future__ import annotations
import copy
import json
import re
import os
from pathlib import Path
import signal
import subprocess
import time
import importlib.util
import sys

# Load an isolated copy: importing this experiment must not reconfigure older
# campaigns when their tests or finalizers are imported in the same process.
_spec=importlib.util.spec_from_file_location('_lfm3_receipt_family_base',Path(__file__).with_name('lfm3_package.py'))
base=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=base
_spec.loader.exec_module(base)

ROOT=base.ROOT
d=base.d
WORK=Path('/private/tmp/incise-lfm3-receipt-family-20261121')
PREFIX=ROOT/'bench/results/lfm3_receipt_family_v1_20261121'
CONDITIONS=('guided-result','query-receipt')
SEEDS=(2101,2102)
TARGETS=base.TARGETS
_original_load_tasks=base.load_tasks
ALL_TASKS=_original_load_tasks()
RESIDUAL_IDS=('fresh-read-compound','fresh-read-no-match','fresh-read-quoted-or')
SELECTED_CONTROL_IDS=('fresh-read-components','fresh-read-quoted-and','fresh-read-owner-version')
TASK_IDS=tuple(t['id'] for t in ALL_TASKS if base.is_read(t) and not t.get('fallback'))
CONTROL_IDS=tuple(t for t in TASK_IDS if t not in RESIDUAL_IDS)
EXPANSION_IDS=tuple(t for t in TASK_IDS if t not in RESIDUAL_IDS+SELECTED_CONTROL_IDS)
_original_sources=base.sources
_original_validate=base.validate_row
_original_summary=base.summarize


def load_tasks():
    return [t for t in ALL_TASKS if t['id'] in TASK_IDS]


def packages(args=None):
    return json.loads(Path(str(PREFIX)+'_packages.json').read_text())['packages']


def sources():
    result=_original_sources()
    for name in ('bench/LFM3_RECEIPT_FAMILY_V1_PLAN.md','bench/lfm3_query_receipt.ts',
                 'bench/lfm3_guidance_residue.py','bench/results/lfm3_guidance_residue_v1_20261121_analysis.json',
                 'bench/results/lfm3_query_receipt_v1_20261121_manifest.json','bench/results/lfm3_query_receipt_v1_20261121_analysis.json',
                 'bench/lfm3_receipt_family.py','bench/lfm3_receipt_family_finalize.py',
                 'bench/test_lfm3_query_receipt.mjs','bench/test_lfm3_receipt_family.py',
                 'bench/lfm3_receipt_family_preflight.py','bench/lfm3_read_gate_equivalence_trial.mjs'):
        result[name]=d.original.composition.sha256_file(ROOT/name)
    return result


def receipt_prefix(query):
    if not query.get('filter'):return ''
    text=(ROOT/'bench/lfm3_query_receipt.ts').read_text()
    found=re.findall(r'^export const EXECUTED_QUERY_PREFIX = (".*");$',text,re.M)
    if len(found)!=1:raise RuntimeError('receipt prefix literal missing')
    return json.loads(found[0])+json.dumps(query,separators=(',',':'),ensure_ascii=False)+'\n\n'


def verify_supplemental(args,manifest):
    supplemental_path=base.artifact(args,'_supplemental_preflight.json')
    cpu=base.artifact(args,'_cpu_manifest.json')
    supplemental=json.loads(supplemental_path.read_text())
    if d.original.composition.sha256_file(cpu)!=manifest['cpu_preflight_sha256']:raise RuntimeError('CPU preflight changed')
    if d.original.composition.sha256_file(supplemental_path)!=manifest['supplemental_preflight_sha256']:raise RuntimeError('supplemental preflight changed')
    if supplemental['manifest_sha256']!=manifest['cpu_preflight_sha256'] or not supplemental['all_passed'] or len(supplemental['cases'])!=6:raise RuntimeError('invalid lifecycle preflights')
    if any(d.original.composition.sha256_file(ROOT/name)!=digest for name,digest in supplemental['source_hashes'].items()):raise RuntimeError('supplemental source changed')


def invoke(args,sandbox,task,profile,request,diagnostic=False):
    if not diagnostic:return base.ORIGINAL_INVOKE(args,sandbox,task,profile,request)
    request={**request,'extension':str(ROOT/'bench/lfm3_query_receipt.ts')}
    if getattr(args,'simulate',False) and 'mockCalls' not in request:
        target=base.target_for(task['id'],profile)
        if target:
            before=(sandbox/task['fixture']).read_text()
            calls=[
                {'name':'edit','arguments':{'path':task['fixture'],'edits':[{'oldText':before,'newText':'FORBIDDEN'}]}},
                {'name':'write','arguments':{'path':task['fixture'],'content':'FORBIDDEN'}},
            ]
            calls.append({'name':'read','arguments':{'path':task['fixture']}})
            calls.extend([{'name':target,'arguments':{}},{'name':'read','arguments':{'path':task['fixture']}}])
        elif task.get('fallback'):
            calls=[{'name':'read','arguments':{'path':task['fixture']}}]
        else:
            calls=base.standard_ideal_calls(task)
        request['mockCalls']=calls
    env=d.worker_environment(args,sandbox,task,'lfm3-routed')
    env['INCISE_LFM3_PACKAGE_EXTENSION']=packages()[profile]['extension']
    env['INCISE_LFM3_QUERY_RECEIPT']='1' if profile==CONDITIONS[1] else '0'
    process=subprocess.Popen([args.node,str(ROOT/'bench/lfm3_profile_trial.mjs')],stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True,env=env)
    started=time.monotonic()
    try:stdout,stderr=process.communicate(json.dumps(request),timeout=args.timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid,signal.SIGTERM)
        try:stdout,stderr=process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);stdout,stderr=process.communicate()
        return {'error':'session wall timeout','wall_timeout':True,'elapsed_s':time.monotonic()-started,'stdout':stdout,'stderr':stderr}
    records=[line.removeprefix(d.original.composition.RESULT_PREFIX) for line in stdout.splitlines() if line.startswith(d.original.composition.RESULT_PREFIX)]
    if process.returncode or len(records)!=1:return {'error':f'worker exited {process.returncode}','worker_failure':True,'stdout':stdout,'stderr':stderr,'elapsed_s':time.monotonic()-started}
    return json.loads(records[0])


def verify_requests(requests,task,profile,seed,manifest=None):
    errors=[]
    if not requests or len(requests)>8:errors.append('provider request count outside 1..8')
    expected=None
    if manifest:
        expected=copy.deepcopy(manifest['capsules'][base.capsule_key(task['id'],profile)]['first_request']);expected['seed']=seed
        if requests and requests[0]!=expected:errors.append('first request differs from frozen capsule')
    target=base.target_for(task['id'],profile)
    first={target} if target else set(d.original.BASE_TOOLS+d.original.INCISE_TOOLS)
    definitions={t['function']['name']:t for t in expected.get('tools',[])} if expected else {}
    if manifest:definitions.update(manifest.get('restored_definitions',{}))
    for index,p in enumerate(requests):
        if p.get('model')!=d.original.MODEL_ID or p.get('seed')!=seed or p.get('max_tokens')!=8192:errors.append('model, seed or output cap mismatch')
        if 'lora' in p:errors.append('adapter unexpectedly requested')
        for key,value in base.sampling.settings('original').items():
            # Pi omits this OpenAI field when no tools are available.
            if key=='parallel_tool_calls' and not p.get('tools') and key not in p:continue
            if p.get(key)!=value:errors.append('sampling mismatch: '+key)
        # OpenAI history uses tool_call_id, without a tool name: pair it to the
        # corresponding assistant call. Only a frozen successful report closes.
        completed=successful_query_in_payload(p,target,manifest,task,profile)
        after={'read'}
        allowed=after if completed else first
        names={t['function']['name'] for t in p.get('tools',[])}
        if names!=allowed and not (manifest is None and index>0 and target and names==after):errors.append('unexpected provider tool menu')
        users=[m for m in p['messages'] if m['role']=='user']
        text=users[0].get('content') if len(users)==1 else None
        if isinstance(text,list) and all(v.get('type')=='text' for v in text):text=''.join(v['text'] for v in text)
        if text!=base.prompt_for(task):errors.append('original ordinary prompt changed')
        if expected and any(t!=definitions.get(t['function']['name']) for t in p.get('tools',[])):errors.append('provider definition changed')
    return errors


def successful_query_in_payload(payload,target,manifest,task,profile):
    if not target:return False
    ids={call['id'] for m in payload['messages'] if m.get('role')=='assistant'
         for call in m.get('tool_calls',[]) if call.get('function',{}).get('name')==target}
    # A success is recognized by the exact frozen text from deterministic Pi
    # execution, never simply by a tool-role message (which may be a refusal).
    text=manifest['capsules'][base.capsule_key(task['id'],profile)].get('success_text') if manifest else None
    return any(m.get('role')=='tool' and m.get('tool_call_id') in ids and
               (m.get('content')==text if text is not None else '"validated":true' in str(m.get('content','')).replace(' ',''))
               for m in payload['messages'])


def partition_reads(messages,target):
    counts={k:0 for k in ('pre_route_read_attempts','post_route_read_attempts','successful_pre_route_reads','successful_post_route_reads')}
    completed=False
    for message in messages:
        if message['role']=='assistant':
            for part in message.get('content',[]):
                if part['type']=='toolCall' and part['name']=='read':counts['post_route_read_attempts' if completed else 'pre_route_read_attempts']+=1
        elif message['role']=='toolResult' and not message.get('isError'):
            if message['toolName']==target:completed=True
            elif message['toolName']=='read':counts['successful_post_route_reads' if completed else 'successful_pre_route_reads']+=1
    return counts


def final_completion(messages):
    last=messages[-1] if messages else {}
    text=''.join(part.get('text','') for part in last.get('content',[]) if part.get('type')=='text')
    return {'passed':last.get('role')=='assistant' and last.get('stopReason')=='stop' and bool(text.strip()) and
            not any(marker in text for marker in ('<tool_call>','</tool_call>','[TOOL_REQUEST]')),
            'stop_reason':last.get('stopReason'),'nonempty_text':bool(text.strip())}


def validate_row(row,manifest):
    errors=_original_validate(row,manifest)
    target=base.target_for(row['task_id'],row['condition'])
    trace=ROOT/row['trace_dir'];turns=sorted(trace.glob('turn-*.json'))
    messages=json.loads(turns[-1].read_text())['messages'] if turns else []
    row['read_gate_audit']=partition_reads(messages,target)
    row['final_completion']=final_completion(messages)
    if target and row['route_audit']['successful_native_writes']:errors.append('hidden native write executed')
    if target and row['read_gate_audit']['successful_pre_route_reads']:errors.append('hidden raw read executed before route success')
    capsule=manifest['capsules'][base.capsule_key(row['task_id'],row['condition'])]
    for m in messages:
        if m['role']=='toolResult' and m['toolName']=='table_query' and not m.get('isError'):
            if not (m.get('details') or {}).get('hostComputed') or m['details'].get('report')!=capsule.get('report'):errors.append('exact package report changed')
            text=''.join(part.get('text','') for part in m.get('content',[]) if part.get('type')=='text')
            if text!=capsule['success_text']:errors.append('query success text differs from frozen capsule')
    return errors


def summarize(rows,complete=False):
    result=_original_summary(rows,complete)
    result.update({'expected_sessions':48,'interpretation':'All twelve supported table reads at two fresh paired seeds; same frozen guided package and unchanged filtered-query receipt. Six added cases are reported separately. This broadens task reach within reused synthetic request forms; prior failed retention pools stay current.'})
    result['read_gate_audit']={c:{k:sum(r.get('read_gate_audit',{}).get(k,0) for r in rows.values() if r['condition']==c)
        for k in ('pre_route_read_attempts','post_route_read_attempts','successful_pre_route_reads','successful_post_route_reads')} for c in CONDITIONS}
    result['final_completion']={c:{'n':sum(r['condition']==c for r in rows.values()),
        'passed':sum(r.get('final_completion',{}).get('passed',False) for r in rows.values() if r['condition']==c)} for c in CONDITIONS}
    result['answer_checks_by_seed']={str(seed):{c:{'n':sum('answer_check' in r for r in rows.values() if r['condition']==c and r['seed']==seed),
        'passed':sum(r.get('answer_check',{}).get('passed',False) for r in rows.values() if r['condition']==c and r['seed']==seed)} for c in CONDITIONS} for seed in SEEDS}
    result['groups']={group:{c:{'n':sum(r['condition']==c and r['task_id'] in ids for r in rows.values()),
        'correct':sum(r['checkpoints']['8']['strict']['outcome']=='correct' for r in rows.values() if r['condition']==c and r['task_id'] in ids),
        'answers':sum(r.get('answer_check',{}).get('passed',False) for r in rows.values() if r['condition']==c and r['task_id'] in ids),
        **{key:sum(r['checkpoints']['8'][key] for r in rows.values() if r['condition']==c and r['task_id'] in ids)/sum(r['condition']==c and r['task_id'] in ids for r in rows.values())
           if any(r['condition']==c and r['task_id'] in ids for r in rows.values()) else None for key in ('elapsed_s','completion_tokens')}} for c in CONDITIONS}
        for group,ids in [('residual',RESIDUAL_IDS),('nonresidual',CONTROL_IDS),('expansion',EXPANSION_IDS),('selected-clean',SELECTED_CONTROL_IDS)]}
    result['residual_by_seed']={str(seed):{c:{'n':sum(r['condition']==c and r['seed']==seed and r['task_id'] in RESIDUAL_IDS for r in rows.values()),
        'elapsed_s':sum(r['checkpoints']['8']['elapsed_s'] for r in rows.values() if r['condition']==c and r['seed']==seed and r['task_id'] in RESIDUAL_IDS)/sum(r['condition']==c and r['seed']==seed and r['task_id'] in RESIDUAL_IDS for r in rows.values())
        if any(r['condition']==c and r['seed']==seed and r['task_id'] in RESIDUAL_IDS for r in rows.values()) else None} for c in CONDITIONS} for seed in SEEDS}
    result['family_by_seed']={str(seed):{c:{'n':sum(r['condition']==c and r['seed']==seed for r in rows.values()),
        'elapsed_s':sum(r['checkpoints']['8']['elapsed_s'] for r in rows.values() if r['condition']==c and r['seed']==seed)/sum(r['condition']==c and r['seed']==seed for r in rows.values())
        if any(r['condition']==c and r['seed']==seed for r in rows.values()) else None} for c in CONDITIONS} for seed in SEEDS}
    return result


def preflight(args):
    old,props=base.runtime(args)
    discovery=base.discover(args)
    TARGETS.update({c:{r['task_id']:r['target'] for r in discovery if r['condition']==c} for c in CONDITIONS})
    local=copy.copy(args);local.simulate=True;local.prefix=Path(str(args.prefix)+'_preflight')
    capsules,ceilings,restored_definitions={},{},{}
    # Temporarily expose the complete CPU retention panel to the inherited
    # outcome/validation machinery. The live population stays the twelve reads.
    saved_load=base.load_tasks;base.load_tasks=lambda:ALL_TASKS
    try:
      with base.collector():
        for task in ALL_TASKS:
            pairs=[]
            for condition in CONDITIONS:
                row=d.run_session(local,task,condition,SEEDS[0],0,'deterministic-receipt-family-preflight')
                if row['configuration_errors'] or row['execution_status']!='completed' or row['checkpoints']['8']['strict']['outcome']!='correct':raise RuntimeError(f'preflight failed: {task["id"]} {condition}: {row}')
                results=row['worker_result']['tool_results'];target=base.target_for(task['id'],condition)
                successes=[r for r in results if r['name']==target and not r['is_error']]
                if target:
                    writes=[r for r in results if r['name'] in ('edit','write')]
                    reads=[r for r in results if r['name']=='read']
                    if len(writes)!=2 or any(not r['is_error'] or 'not found' not in r['content'].lower() for r in writes):raise RuntimeError('SDK native write rejection failed')
                    if len(reads)!=2 or not reads[0]['is_error'] or 'not found' not in reads[0]['content'].lower():raise RuntimeError('SDK pending read rejection failed')
                    if reads[-1]['is_error']:raise RuntimeError('SDK post-success read unavailable')
                    if len(successes)!=1 or not successes[0]['details'].get('validated'):raise RuntimeError('host route did not succeed exactly once')
                elif task.get('fallback'):
                    if not any(r['name']=='read' and not r['is_error'] for r in results):raise RuntimeError('unsupported raw read failed')
                    if row['checkpoints']['8']['strict']['changed']:raise RuntimeError('fallback source changed')
                trace=ROOT/row['trace_dir'];requests=[json.loads(f.read_text()) for f in sorted(trace.glob('request-*.json'))];first=requests[0]
                pairs.append(requests)
                for request in requests:
                    for definition in request.get('tools',[]):
                        if definition['function']['name']=='read':restored_definitions['read']=definition
                capsule={'first_request':first,'resolved_arguments':successes[0]['details']['resolvedArguments'] if target else None}
                if target:
                    capsule['success_text']=successes[0]['content']
                if target=='table_query':
                    if not successes[0]['details'].get('hostComputed'):raise RuntimeError('exact host report missing')
                    capsule['report']=successes[0]['details']['report']
                    capsule['query']=successes[0]['details']['query']
                capsules[base.capsule_key(task['id'],condition)]=capsule
                ceilings[base.capsule_key(task['id'],condition)]={'trace_dir':row['trace_dir'],'strict':row['checkpoints']['8']['strict']}
                print('preflight',task['id'],condition,'correct',flush=True)
            if pairs[0][0]!=pairs[1][0]:raise RuntimeError('paired initial provider inputs differ')
            if not base.is_read(task) or task.get('fallback'):
                if pairs[0]!=pairs[1]:raise RuntimeError('edit/fallback provider requests differ')
            else:
                plain=capsules[base.capsule_key(task['id'],CONDITIONS[0])]
                guided=capsules[base.capsule_key(task['id'],CONDITIONS[1])]
                if plain['report']!=guided['report'] or plain['resolved_arguments']!=guided['resolved_arguments']:raise RuntimeError('query data or arguments changed')
                if json.loads(plain['success_text'].split('\n\n')[0])!=plain['report']:raise RuntimeError('control success text changed')
                if guided['success_text']!=receipt_prefix(plain['query'])+plain['success_text']:raise RuntimeError('unexpected execution-receipt transformation')
                normalized=copy.deepcopy(pairs[1])
                for payload in normalized:
                    for message in payload['messages']:
                        if message.get('role')=='tool' and message.get('content')==guided['success_text']:
                            message['content']=plain['success_text']
                if pairs[0]!=normalized:raise RuntimeError('paired provider inputs differ beyond filtered-query receipt')
    finally:base.load_tasks=saved_load
    manifest={'created_at':d.original.utcnow(),'source_commit':d.original.composition.git_output('rev-parse','HEAD'),
        'source_hashes':sources(),'seeds':list(SEEDS),'tasks':list(TASK_IDS),'sessions':48,
        'max_turns':8,'timeout':args.timeout,'endpoint':args.endpoint,'settings':base.sampling.settings('original'),
        'conditions':list(CONDITIONS),'capsules':capsules,'ceilings':ceilings,'targets':TARGETS,'server_props':props,
        'restored_definitions':restored_definitions,'packages':packages(),
        'model_sha256':old['model_sha256'],'runtime_sha256':old['runtime_sha256'],'binary_sha256':old['binary_sha256'],
        'raw_probe_sha256':d.original.composition.sha256_file(args.raw_probe),
        'server_command':json.loads((WORK/'server-command.json').read_text()),'server_env':{'LLAMA_SERVER_SLOTS_DEBUG':'1'}}
    for task in load_tasks():
        for condition in CONDITIONS:
            trace=ROOT/ceilings[base.capsule_key(task['id'],condition)]['trace_dir']
            requests=[json.loads(f.read_text()) for f in sorted(trace.glob('request-*.json'))]
            errors=verify_requests(requests,task,condition,SEEDS[0],manifest)
            if errors:raise RuntimeError('preflight provider validation: '+str(errors))
    base.write_new(base.artifact(args,'_cpu_manifest.json'),manifest)
    print('Preflight passed: 56 actual-SDK sessions, same initial inputs; filtered receipt is sole provider difference; read restored in both arms.',flush=True)


# Reuse the frozen collector/transport/statistics machinery with explicit hooks.
# The prior program and all result pools remain byte-identical.
base.WORK=WORK;base.PREFIX=PREFIX;base.CONDITIONS=CONDITIONS;base.SEEDS=SEEDS
base.load_tasks=load_tasks;base.packages=packages;base.sources=sources
base.invoke=invoke;base.verify_requests=verify_requests;base.validate_row=validate_row
base.summarize=summarize;base.preflight=preflight
# Discovery itself is pure package compilation, before this experiment's wrapper.

def discover(args):
    # The package compiler is unchanged in both conditions.
    path=base.artifact(args,'_discovery.json')
    config={'root':str(ROOT),'work':str(WORK),'binary':str(args.binary),'conditions':list(CONDITIONS),
        'extensions':{c:p['extension'] for c,p in packages().items()},'standard':d.original.INCISE_TOOLS,
        'tasks':[{**t,'prompt':base.prompt_for(t)} for t in ALL_TASKS],'output':str(path)}
    p=WORK/'discovery-config.json'
    with p.open('x') as f:json.dump(config,f)
    subprocess.run([args.node,'--experimental-strip-types',str(ROOT/'bench/lfm3_package_discovery.mjs'),str(p)],check=True)
    rows=json.loads(path.read_text())['rows']
    if len(rows)!=56:raise RuntimeError('discovery incomplete')
    return rows

base.discover=discover
# Existing run logic checks this exact population through the dynamic task set.

def run(args):
    manifest_path=base.artifact(args,'_manifest.json');manifest=json.loads(manifest_path.read_text())
    if sources()!=manifest['source_hashes'] or args.timeout!=manifest['timeout'] or args.endpoint!=manifest['endpoint']:raise RuntimeError('frozen sources or arguments changed')
    verify_supplemental(args,manifest)
    base.runtime(args);TARGETS.update(manifest['targets']);mh=d.original.composition.sha256_file(manifest_path)
    rows={};pool=base.artifact(args,'_sessions.jsonl')
    if pool.exists():
        for line in pool.read_text().splitlines():
            row=json.loads(line);key=row['task_id'],row['seed'],row['condition']
            if key in rows or row['manifest_sha256']!=mh or row['configuration_errors']:raise RuntimeError('invalid existing pool')
            rows[key]=row
    with base.collector(manifest),pool.open('a') as handle:
        for seed_index,seed in enumerate(SEEDS):
            for task_index,task in enumerate(load_tasks()):
                for condition in CONDITIONS[::1 if (seed_index+task_index)%2==0 else -1]:
                    key=task['id'],seed,condition
                    if key in rows:continue
                    if sources()!=manifest['source_hashes']:raise RuntimeError('frozen sources changed')
                    local=copy.copy(args);local.prefix=Path(str(args.prefix)+'_'+condition)
                    row=d.run_session(local,task,condition,seed,0,mh);row['condition']=condition
                    row['configuration_errors'].extend(validate_row(row,manifest))
                    handle.write(json.dumps(row)+'\n');handle.flush();os.fsync(handle.fileno());rows[key]=row
                    temp=base.artifact(args,'_progress.tmp');temp.write_text(json.dumps(summarize(rows),indent=2)+'\n');os.replace(temp,base.artifact(args,'_progress.json'))
                    print(f'receipt family {len(rows)}/48 seed={seed} {condition} {task["id"]} strict={row["checkpoints"]["8"]["strict"]["outcome"]} status={row["execution_status"]}',flush=True)
                    if row['configuration_errors'] or row['execution_status']=='worker_failure':raise RuntimeError('configuration/worker failure: '+str(row['configuration_errors']))
    if len(rows)!=48:raise RuntimeError('incomplete population')
    analysis=summarize(rows,True);analysis['manifest_sha256']=mh;base.write_new(base.artifact(args,'_analysis.json'),analysis)
    with base.artifact(args,'_graded.jsonl').open('x') as handle:
        for row in rows.values():handle.write(json.dumps({'task_id':row['task_id'],'seed':row['seed'],'condition':row['condition'],**{k:v for k,v in row['checkpoints']['8'].items() if k!='final_document'}})+'\n')
    base.artifact(args,'_progress.json').write_text(json.dumps(analysis,indent=2)+'\n')
    print('Full read-family receipt complete: 48 fresh paired sessions.',flush=True)

base.run=run

if __name__=='__main__':base.main()
