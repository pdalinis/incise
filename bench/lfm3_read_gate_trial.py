#!/usr/bin/env python3
"""Targeted pending-read exposure test on the same frozen LFM3 package."""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import importlib.util
import sys

# Load an isolated copy: importing this experiment must not reconfigure older
# campaigns when their tests or finalizers are imported in the same process.
_spec=importlib.util.spec_from_file_location('_lfm3_read_gate_base',Path(__file__).with_name('lfm3_package.py'))
base=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=base
_spec.loader.exec_module(base)

ROOT=base.ROOT
d=base.d
WORK=Path('/private/tmp/incise-lfm3-read-gate-20261118')
PREFIX=ROOT/'bench/results/lfm3_read_gate_v1_20261118'
CONDITIONS=('read-available','read-hidden-until-success')
SEEDS=(1501,1502)
TASK_IDS=(
    'fresh-remove-component','fresh-clear-title',
    'fresh-read-high-priority','fresh-read-compound','fresh-read-escaped-pipe',
    'fresh-read-hosts','fresh-read-release-owner','fresh-read-release-compound',
    'fresh-read-quoted-or',
)
TARGETS=base.TARGETS
_original_load_tasks=base.load_tasks
_original_sources=base.sources
_original_validate=base.validate_row
_original_summary=base.summarize


def load_tasks():
    all_tasks={t['id']:t for t in _original_load_tasks()}
    return [all_tasks[tid] for tid in TASK_IDS]


def packages(args=None):
    return json.loads(Path(str(PREFIX)+'_packages.json').read_text())['packages']


def sources():
    result=_original_sources()
    for name in ('bench/LFM3_READ_GATE_V1_PLAN.md','bench/lfm3_read_gate.ts',
                 'bench/lfm3_read_gate_trial.py','bench/lfm3_read_gate_finalize.py',
                 'bench/test_lfm3_read_gate.mjs','bench/test_lfm3_read_gate_trial.py'):
        result[name]=d.original.composition.sha256_file(ROOT/name)
    return result


def invoke(args,sandbox,task,profile,request,diagnostic=False):
    if not diagnostic:return base.ORIGINAL_INVOKE(args,sandbox,task,profile,request)
    request={**request,'extension':str(ROOT/'bench/lfm3_read_gate.ts')}
    if getattr(args,'simulate',False) and 'mockCalls' not in request:
        before=(sandbox/task['fixture']).read_text()
        calls=[
            {'name':'edit','arguments':{'path':task['fixture'],'edits':[{'oldText':before,'newText':'FORBIDDEN'}]}},
            {'name':'write','arguments':{'path':task['fixture'],'content':'FORBIDDEN'}},
        ]
        if profile==CONDITIONS[1]:calls.append({'name':'read','arguments':{'path':task['fixture']}})
        calls.extend([{'name':base.target_for(task['id'],profile),'arguments':{}},
                      {'name':'read','arguments':{'path':task['fixture']}}])
        request['mockCalls']=calls
    env=d.worker_environment(args,sandbox,task,'lfm3-routed')
    env['INCISE_LFM3_PACKAGE_EXTENSION']=packages()[profile]['extension']
    env['INCISE_LFM3_HIDE_PENDING_READ']='1' if profile==CONDITIONS[1] else '0'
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
    first={target} if profile==CONDITIONS[1] else {'read',target}
    for index,p in enumerate(requests):
        if p.get('model')!=d.original.MODEL_ID or p.get('seed')!=seed or p.get('max_tokens')!=8192:errors.append('model, seed or output cap mismatch')
        if 'lora' in p:errors.append('adapter unexpectedly requested')
        for key,value in base.sampling.settings('original').items():
            if p.get(key)!=value:errors.append('sampling mismatch: '+key)
        names={t['function']['name'] for t in p.get('tools',[])}
        if names not in ([first] if index==0 else [first,{'read'}]):errors.append('unexpected provider tool menu')
        users=[m for m in p['messages'] if m['role']=='user']
        text=users[0].get('content') if len(users)==1 else None
        if isinstance(text,list) and all(v.get('type')=='text' for v in text):text=''.join(v['text'] for v in text)
        if text!=base.prompt_for(task):errors.append('original ordinary prompt changed')
        if expected:
            definitions={t['function']['name']:t for t in expected['tools']}
            # read is intentionally absent from the treatment first menu; its
            # restored definition is pinned to the matched control capsule.
            control=manifest['capsules'][base.capsule_key(task['id'],CONDITIONS[0])]['first_request']
            definitions.update({t['function']['name']:t for t in control['tools'] if t['function']['name']=='read'})
            if any(t!=definitions.get(t['function']['name']) for t in p.get('tools',[])):errors.append('provider definition changed')
    return errors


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


def validate_row(row,manifest):
    errors=_original_validate(row,manifest)
    target=base.target_for(row['task_id'],row['condition'])
    trace=ROOT/row['trace_dir'];turns=sorted(trace.glob('turn-*.json'))
    messages=json.loads(turns[-1].read_text())['messages'] if turns else []
    row['read_gate_audit']=partition_reads(messages,target)
    if row['route_audit']['successful_native_writes']:errors.append('hidden native write executed')
    if row['condition']==CONDITIONS[1] and row['read_gate_audit']['successful_pre_route_reads']:errors.append('hidden raw read executed before route success')
    capsule=manifest['capsules'][base.capsule_key(row['task_id'],row['condition'])]
    for m in messages:
        if m['role']=='toolResult' and m['toolName']=='table_query' and not m.get('isError'):
            if not (m.get('details') or {}).get('hostComputed') or m['details'].get('report')!=capsule.get('report'):errors.append('exact package report changed')
    return errors


def summarize(rows,complete=False):
    result=_original_summary(rows,complete)
    result.update({'expected_sessions':36,'interpretation':'Nine prespecified uptake/loop failures, two fresh paired seeds, same frozen package; only raw-read exposure before route success differs. This is a targeted mechanism probe, not general wiki accuracy.'})
    result['read_gate_audit']={c:{k:sum(r.get('read_gate_audit',{}).get(k,0) for r in rows.values() if r['condition']==c)
        for k in ('pre_route_read_attempts','post_route_read_attempts','successful_pre_route_reads','successful_post_route_reads')} for c in CONDITIONS}
    return result


def preflight(args):
    old,props=base.runtime(args)
    discovery=base.discover(args)
    TARGETS.update({c:{r['task_id']:r['target'] for r in discovery if r['condition']==c} for c in CONDITIONS})
    local=copy.copy(args);local.simulate=True;local.prefix=Path(str(args.prefix)+'_preflight')
    capsules,ceilings={},[]
    with base.collector():
        for task in load_tasks():
            for condition in CONDITIONS:
                row=d.run_session(local,task,condition,SEEDS[0],0,'deterministic-read-gate-preflight')
                if row['configuration_errors'] or row['execution_status']!='completed' or row['checkpoints']['8']['strict']['outcome']!='correct':raise RuntimeError(f'preflight failed: {task["id"]} {condition}: {row}')
                results=row['worker_result']['tool_results']
                writes=[r for r in results if r['name'] in ('edit','write')]
                if len(writes)!=2 or any(not r['is_error'] or 'not found' not in r['content'].lower() for r in writes):raise RuntimeError('SDK native write rejection failed')
                reads=[r for r in results if r['name']=='read']
                if condition==CONDITIONS[1] and (len(reads)!=2 or not reads[0]['is_error'] or 'not found' not in reads[0]['content'].lower()):raise RuntimeError('SDK did not reject hidden read')
                if not reads or reads[-1]['is_error']:raise RuntimeError('raw read was not restored after route success')
                successes=[r for r in results if r['name']==base.target_for(task['id'],condition) and not r['is_error']]
                if len(successes)!=1 or not successes[0]['details'].get('validated'):raise RuntimeError('host route did not succeed exactly once')
                trace=ROOT/row['trace_dir'];first=json.loads((trace/'request-0001.json').read_text())
                capsule={'first_request':first,'resolved_arguments':successes[0]['details']['resolvedArguments']}
                if base.is_read(task):
                    if not successes[0]['details'].get('hostComputed'):raise RuntimeError('exact host report missing')
                    capsule['report']=successes[0]['details']['report']
                capsules[base.capsule_key(task['id'],condition)]=capsule
                ceilings.append({'task_id':task['id'],'condition':condition,'trace_dir':row['trace_dir'],'strict':row['checkpoints']['8']['strict']})
                print('preflight',task['id'],condition,'correct',flush=True)
    for task in load_tasks():
        pair=[copy.deepcopy(capsules[base.capsule_key(task['id'],c)]['first_request']) for c in CONDITIONS]
        pair[0]['tools']=[t for t in pair[0]['tools'] if t['function']['name']!='read']
        if pair[0]!=pair[1]:raise RuntimeError('paired inputs differ beyond read exposure')
    fallback_checks=[]
    for task in [t for t in _original_load_tasks() if t.get('fallback')]:
        pair=[]
        for condition in CONDITIONS:
            with base.collector(),d.original.trial_sandbox() as sandbox:
                destination=d.original.copy_fixture(sandbox,task);before=destination.read_bytes()
                trace=Path(str(args.prefix)+'_fallback_preflight_traces')/task['id']/condition;trace.mkdir(parents=True,exist_ok=False)
                request=d.worker_request(args,sandbox,task,condition,SEEDS[0],fixture=str(destination),traceDir=str(trace.resolve()))
                request['mockCalls']=[{'name':'read','arguments':{'path':task['fixture']}}]
                result=invoke(local,sandbox,task,condition,request,diagnostic=True)
                payload=json.loads((trace/'request-0001.json').read_text());pair.append(payload)
                names={t['function']['name'] for t in payload['tools']}
                reads=[r for r in result.get('tool_results',[]) if r['name']=='read']
                if result.get('error') or names!=set(d.original.BASE_TOOLS+d.original.INCISE_TOOLS) or len(reads)!=1 or reads[0]['is_error'] or destination.read_bytes()!=before:raise RuntimeError('unsupported fallback lost read or changed source')
        if pair[0]!=pair[1]:raise RuntimeError('unsupported fallback provider requests differ')
        fallback_checks.append({'task_id':task['id'],'identical_provider_requests':True,'raw_read_succeeded':True,'source_unchanged':True})
    manifest={'created_at':d.original.utcnow(),'source_commit':d.original.composition.git_output('rev-parse','HEAD'),
        'source_hashes':sources(),'seeds':list(SEEDS),'tasks':list(TASK_IDS),'sessions':36,
        'max_turns':8,'timeout':args.timeout,'endpoint':args.endpoint,'settings':base.sampling.settings('original'),
        'conditions':list(CONDITIONS),'capsules':capsules,'ceilings':ceilings,'targets':TARGETS,'server_props':props,
        'fallback_checks':fallback_checks,'packages':packages(),
        'model_sha256':old['model_sha256'],'runtime_sha256':old['runtime_sha256'],'binary_sha256':old['binary_sha256'],
        'raw_probe_sha256':d.original.composition.sha256_file(args.raw_probe),
        'server_command':json.loads((WORK/'server-command.json').read_text()),'server_env':{'LLAMA_SERVER_SLOTS_DEBUG':'1'}}
    base.write_new(base.artifact(args,'_manifest.json'),manifest)
    print('Read-gate preflight passed: 18 route sessions, eight fallback sessions, read restored after every success.',flush=True)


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
        'tasks':[{**t,'prompt':base.prompt_for(t)} for t in load_tasks()],'output':str(path)}
    p=WORK/'discovery-config.json'
    with p.open('x') as f:json.dump(config,f)
    subprocess.run([args.node,'--experimental-strip-types',str(ROOT/'bench/lfm3_package_discovery.mjs'),str(p)],check=True)
    rows=json.loads(path.read_text())['rows']
    if len(rows)!=18 or any(not r['target'] for r in rows):raise RuntimeError('targeted panel does not resolve all routes')
    return rows

base.discover=discover
# Existing run logic checks this exact population through the dynamic task set.

def run(args):
    manifest_path=base.artifact(args,'_manifest.json');manifest=json.loads(manifest_path.read_text())
    if sources()!=manifest['source_hashes'] or args.timeout!=manifest['timeout'] or args.endpoint!=manifest['endpoint']:raise RuntimeError('frozen sources or arguments changed')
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
                    print(f'read gate {len(rows)}/36 seed={seed} {condition} {task["id"]} strict={row["checkpoints"]["8"]["strict"]["outcome"]} status={row["execution_status"]}',flush=True)
                    if row['configuration_errors'] or row['execution_status']=='worker_failure':raise RuntimeError('configuration/worker failure: '+str(row['configuration_errors']))
    if len(rows)!=36:raise RuntimeError('incomplete population')
    analysis=summarize(rows,True);analysis['manifest_sha256']=mh;base.write_new(base.artifact(args,'_analysis.json'),analysis)
    with base.artifact(args,'_graded.jsonl').open('x') as handle:
        for row in rows.values():handle.write(json.dumps({'task_id':row['task_id'],'seed':row['seed'],'condition':row['condition'],**{k:v for k,v in row['checkpoints']['8'].items() if k!='final_document'}})+'\n')
    base.artifact(args,'_progress.json').write_text(json.dumps(analysis,indent=2)+'\n')
    print('Read-gate experiment complete: 36 fresh paired sessions.',flush=True)

base.run=run

if __name__=='__main__':base.main()
