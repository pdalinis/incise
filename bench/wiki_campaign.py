#!/usr/bin/env python3
"""Private copied-wiki CPU preflight, immutable freeze and sequential local collection.

No private document, rubric, prompt, trace or per-file identity is published here.
Live collection requires a committed plan and the exact successful CPU source set.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import copy
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import time
import urllib.request

import wiki_pilot as intake

ROOT=intake.ROOT
CONDITIONS=('control','focus')
TOOLS=['read','edit','write','table_edit','list_edit','section_edit','frontmatter_edit','table_get','md_tables','md_lists','md_outline',
       'md_focus','incise_standard','focus_*','*_target','table_query','frontmatter_set_*','frontmatter_clear','md_check','search_files','date']
SAMPLING={'temperature':.6,'top_p':.95,'top_k':0,'min_p':0,'repeat_penalty':1.,'presence_penalty':0,
          'parallel_tool_calls':False,'cache_prompt':False,'chat_template_kwargs':{'enable_thinking':True,'preserve_thinking':True}}
SOURCE_PATHS=('bench/wiki_campaign.py','bench/wiki_trial.mjs','bench/wiki_boundary.ts','bench/wiki_host_extension.ts','bench/lfm3_focus_extension.ts',
              'bench/wiki_pilot.py','bench/pi_trial.mjs','bench/lfm3_profile_capture.mjs','bench/lfm3_focus_public_tasks_v1.json')

def sha(path):
    value=hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda:handle.read(1024*1024),b''):value.update(chunk)
    return value.hexdigest()
def load(path):return json.loads(Path(path).read_text())
def new_json(path,value):intake.private_json(Path(path),value)
def get_json(route):
    with urllib.request.urlopen('http://127.0.0.1:8082'+route,timeout=15) as response:return json.load(response)
def sources():
    paths=[ROOT/n for n in SOURCE_PATHS]+list((ROOT/'plugins/pi/extension').glob('*.ts'))
    return {str(p.relative_to(ROOT)):sha(p) for p in paths}
def package_files(entry):
    root=entry.resolve().parent.parent
    return {str(p):sha(p) for p in [root/'package.json',*sorted((root/'extension').glob('*.ts'))]}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def progress(work,**values):
    temporary=work/'progress.tmp';temporary.write_text(json.dumps({'updated_at':now(),**values})+'\n');temporary.replace(work/'progress.json')

@contextmanager
def lock(work):
    path=work/'collection.lock'
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w') as handle:handle.write(str(os.getpid())+'\n')
    try:yield
    finally:path.unlink()

def runtime(work):
    parent=work/'runtime';parent.mkdir(mode=0o700,exist_ok=True)
    cwd=parent/'wiki';marker=parent/'.incise-wiki-runtime.json'
    if marker.exists():
        if load(marker)!={'schema_version':1,'root':str(cwd)} or cwd.is_symlink():raise RuntimeError('runtime marker changed')
        if cwd.exists():shutil.rmtree(cwd)
    else:
        if cwd.exists():raise RuntimeError('refusing to replace an unmarked runtime')
        new_json(marker,{'schema_version':1,'root':str(cwd)})
    shutil.copytree(work/'snapshot',cwd)
    agent=parent/'agent'
    if agent.is_symlink():raise RuntimeError('agent directory became a symlink')
    if agent.exists():shutil.rmtree(agent)
    agent.mkdir(mode=0o700)
    return cwd,agent

def request_for(args,cwd,agent,trace,task,seed,scripted,calls=None,capsule=None):
    request={'mode':'scripted' if scripted else 'live','piSdk':str(args.sdk.resolve()),'extension':str(ROOT/'bench/wiki_host_extension.ts'),
        'cwd':str(cwd),'agentDir':str(agent),'traceDir':str(trace),'endpoint':'http://127.0.0.1:1/v1' if scripted else 'http://127.0.0.1:8082/v1',
        'model':{'id':'lfm3-1.7b-q8','name':'LiquidAI/LFM3-1.7B-Q8_0','reasoning':True,'contextWindow':32768,'maxTokens':8192,
                 'samplingParams':copy.deepcopy(SAMPLING),'compat':{'supportsDeveloperRole':False,'supportsReasoningEffort':False,'thinkingFormat':'qwen-chat-template'}},
        'tools':TOOLS,'prompt':task['prompt'],'seed':seed,'maxTurns':24,'deadlineSeconds':60 if scripted else 600,'thinkingLevel':'high',
        'recordActiveTools':True}
    if scripted:request['mockCalls']=calls
    if capsule:request['firstRequestCapsule']=str(capsule)
    if getattr(args,'capture_audit',None):request['captureAudit']=args.capture_audit
    return request

def invoke(args,task,condition,trace,seed,scripted,calls=None,capsule=None):
    manifest,_=intake.load_prepared(args.work);intake.verify_source(args.work)
    cwd,agent=runtime(args.work)
    if intake.tree_hashes(cwd)!={n:e['sha256'] for n,e in manifest['files'].items()}:raise RuntimeError('runtime differs from sealed snapshot')
    trace.mkdir(mode=0o700,parents=True)
    request=request_for(args,cwd,agent,trace,task,seed,scripted,calls,capsule)
    configuration=getattr(args,'conditions',{}).get(condition,{'focus':condition=='focus','read_status':'plain'})
    if getattr(args,'cache_policy','disabled')!='disabled':request['cachePolicy']=args.cache_policy
    if configuration['read_status']!='plain':request['readStatus']=configuration['read_status']
    new_json(trace/'input.json',request)
    env={**os.environ,'INCISE_BIN':str(args.binary.resolve()),'INCISE_PROFILE':'lfm3-routed','INCISE_WIKI_CWD':str(cwd),
         'INCISE_LFM3_PACKAGE_EXTENSION':str(Path(configuration.get('package',args.package)).resolve()),'INCISE_FOCUS_ENABLED':'1' if configuration['focus'] else '0',
         'INCISE_WIKI_READ_STATUS':configuration['read_status']}
    env['INCISE_FOCUS_INTEGRATION']=configuration.get('integration','wrapper')
    env['INCISE_LFM3_FOCUS']='1' if configuration.get('integration')=='package' else '0'
    env['INCISE_LFM3_NAVIGATION']=configuration.get('navigation','default')
    env.pop('INCISE_MODEL_FAMILY',None)
    started=time.monotonic()
    try:process=subprocess.run(['node',str(ROOT/'bench/wiki_trial.mjs')],input=json.dumps(request),text=True,capture_output=True,env=env,timeout=request['deadlineSeconds']+90)
    except subprocess.TimeoutExpired as error:
        (trace/'supervisor-timeout.txt').write_text(str(error));raise RuntimeError('worker exceeded its abort/capture grace; preserve and investigate') from error
    (trace/'stdout.txt').write_text(process.stdout);(trace/'stderr.txt').write_text(process.stderr)
    lines=[line.removeprefix('PI_BENCH_RESULT=') for line in process.stdout.splitlines() if line.startswith('PI_BENCH_RESULT=')]
    if process.returncode or len(lines)!=1:raise RuntimeError('wiki worker failed; inspect private stdout/stderr')
    data=json.loads(lines[0]);new_json(trace/'result.json',data)
    after=intake.tree_hashes(cwd)
    if data['final_files']!=after:raise RuntimeError('worker/final filesystem checkpoint mismatch')
    shutil.copytree(cwd,trace/'final-wiki')
    intake.verify_source(args.work)
    errors=[t['error'] for t in data['turns'] if t.get('error')]
    exhausted=bool(errors) and all(re.search(r'context|prompt.{0,30}too long|exceed.{0,30}token',e,re.I) for e in errors)
    if (data.get('error') or errors) and not (exhausted or data['timed_out'] or data['capped']):raise RuntimeError('SDK prompt/capture failure; preserve this trial')
    return {'task_id':task['id'],'condition':condition,'seed':seed,'elapsed_s':data['elapsed_s'],'wall_s':time.monotonic()-started,
            'trace_dir':str(trace),'timed_out':data['timed_out'],'turn_capped':data['capped'],'context_exhausted':exhausted,'completion_tokens':data['completion_tokens'],
            'input_tokens':data['input_tokens'],'tool_calls':len(data['tool_calls']),'files':after},data

def cpu(args):
    _,pack=intake.load_prepared(args.work);intake.verify_source(args.work);plans=load(args.work/'ideal-calls.json')
    directory=args.work/args.name
    if directory.exists():raise RuntimeError('CPU preflight name already exists; retain it and choose a new name')
    directory.mkdir(mode=0o700);before=sources();rows=[]
    with lock(args.work):
        for task in pack['tasks']:
            for condition in CONDITIONS:
                trace=directory/'traces'/task['id']/condition
                row,data=invoke(args,task,condition,trace,2301,True,plans[task['id']][condition])
                expected={n:e['sha256'] for n,e in load(args.work/'snapshot-manifest.json')['files'].items()};expected.update(task['expected_files'])
                if data['capped'] or data['timed_out'] or any(t.get('error') for t in data['turns']) or any(t['is_error'] for t in data['tool_results']) or row['files']!=expected:raise RuntimeError('CPU completion ceiling failed; retain traces before changing the candidate')
                row['exact_documents']=True;row['first_request_sha256']=sha(trace/'request-0001.json');rows.append(row)
                progress(args.work,phase='cpu',completed=len(rows),total=len(pack['tasks'])*2)
        if sources()!=before:raise RuntimeError('sources changed during CPU preflight')
        summary={'schema_version':1,'completed_at':now(),'source_hashes':before,'tasks':len(pack['tasks']),'sessions':len(rows),'all_exact_documents':True,
                 'binary_sha256':sha(args.binary),'package_entry_sha256':sha(args.package),'sdk_sha256':sha(args.sdk),'ideal_calls_sha256':sha(args.work/'ideal-calls.json'),'rows':rows}
        new_json(directory/'manifest.json',summary)
    print(json.dumps({'cpu_sessions':len(rows),'exact_documents':len(rows),'model_inference':False}),flush=True)

def parser_config(cpu_directory,server_props):
    config={k:server_props[k] for k in ('chat_template','bos_token','eos_token')};cases=[]
    for row in load(cpu_directory/'manifest.json')['rows']:
        trace=Path(row['trace_dir']);calls=load(trace/'input.json')['mockCalls']
        for i,path in enumerate(sorted(trace.glob('request-*.json'))):
            call=calls[i] if i<len(calls) else None
            raw='<think>Ready.</think>'
            if call:
                raw+='<tool_call>\n<function='+call['name']+'>\n'
                schema=next(t['function']['parameters'] for t in load(path)['tools'] if t['function']['name']==call['name'])
                required=schema.get('required',[])
                ordered=[k for k in required if k in call['arguments']]+[k for k in call['arguments'] if k not in required]
                for name in ordered:
                    value=call['arguments'][name]
                    text=value if isinstance(value,str) else json.dumps(value,separators=(',',':'))
                    raw+='<parameter='+name+'>\n'+text+'\n</parameter>\n'
                raw+='</function>\n</tool_call>\n'
            else:raw+='Done.'
            cases.append({'id':f"{row['task_id']}/{row['condition']}/{i}",'payload':load(path),'raw':raw,'delivered_calls':[call] if call else []})
    config['cases']=cases;return config

def freeze(args):
    _,pack=intake.load_prepared(args.work);intake.verify_source(args.work);directory=args.work/args.name;c=load(directory/'manifest.json')
    if c['source_hashes']!=sources() or not c['all_exact_documents'] or c['sessions']!=40:raise RuntimeError('CPU source/population differs from current candidate')
    if any(c[k]!=sha(p) for k,p in [('binary_sha256',args.binary),('package_entry_sha256',args.package),('sdk_sha256',args.sdk)]):raise RuntimeError('CPU executable identity changed')
    props=get_json('/props');new_json(args.work/'server-props.json',props)
    config=parser_config(directory,props);new_json(args.work/'parser-preflight-input.json',config)
    parsed=json.loads(subprocess.check_output([str(args.probe),str(args.work/'parser-preflight-input.json')],text=True))
    new_json(args.work/'parser-preflight.json',parsed)
    if len(parsed)!=len(config['cases']) or any('error' in r or not r.get('same_calls_as_delivered') for r in parsed):raise RuntimeError('pinned parser does not reproduce every ideal call')
    manifest={'schema_version':1,'frozen_at':now(),'source_hashes':sources(),'plan':str(args.plan.resolve().relative_to(ROOT)),'plan_sha256':sha(args.plan),
        'cpu_directory':str(directory),'cpu_sha256':sha(directory/'manifest.json'),'intake_commitment':intake.commitment(args.work),
        'binary_sha256':sha(args.binary),'package_entry_sha256':sha(args.package),'sdk_sha256':sha(args.sdk),'parser_sha256':sha(args.probe),
        'package_files':package_files(args.package),
        'parser_preflight_sha256':sha(args.work/'parser-preflight.json'),'server_props_sha256':sha(args.work/'server-props.json'),
        'seeds':[2301,2302],'stage_one_seed':2301,'sessions_per_stage':40,'max_turns':24,'deadline_seconds':600,'sampling':SAMPLING,
        'model_sha256':sha(args.model),'model_stat':{'bytes':args.model.stat().st_size,'mtime_ns':args.model.stat().st_mtime_ns},
        'node_version':subprocess.check_output(['node','--version'],text=True).strip(),'date':pack['stamp_date']}
    new_json(args.work/'campaign-manifest.json',manifest)
    print(json.dumps({'frozen':True,'cpu_sessions':40,'parser_cases':len(parsed),'manifest_commitment':sha(args.work/'campaign-manifest.json'),'model_inference':False}),flush=True)

def verify(args,manifest):
    intake.load_prepared(args.work);intake.verify_source(args.work)
    if get_json('/props')!=load(args.work/'server-props.json'):raise RuntimeError('local model runtime properties changed')
    if manifest['source_hashes']!=sources() or manifest['plan_sha256']!=sha(ROOT/manifest['plan']):raise RuntimeError('frozen code or plan changed')
    if manifest['package_files']!=package_files(args.package):raise RuntimeError('frozen package files changed')
    for key,path in [('binary_sha256',args.binary),('package_entry_sha256',args.package),('sdk_sha256',args.sdk),('parser_sha256',args.probe)]:
        if manifest[key]!=sha(path):raise RuntimeError('frozen executable changed')
    if manifest['model_stat']!={'bytes':args.model.stat().st_size,'mtime_ns':args.model.stat().st_mtime_ns}:raise RuntimeError('model file changed')
    if subprocess.check_output(['date','+%F'],text=True).strip()!=manifest['date']:raise RuntimeError('local date changed; retain this run and freeze new dated goldens')
    subprocess.run(['git','ls-files','--error-unmatch',manifest['plan']],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    dirty=subprocess.check_output(['git','status','--porcelain','--',*manifest['source_hashes'],manifest['plan']],cwd=ROOT,text=True)
    if dirty:raise RuntimeError('frozen code and plan must be committed before model outcomes')
    if sha(Path(manifest['cpu_directory'])/'manifest.json')!=manifest['cpu_sha256'] or sha(args.work/'parser-preflight.json')!=manifest['parser_preflight_sha256']:raise RuntimeError('CPU/parser evidence changed')

def first_stage_gate(work,pack):
    stage=work/'live/2301';review=load(stage/'review.json');rows=[json.loads(line) for line in (stage/'sessions.jsonl').read_text().splitlines()]
    parser=load(stage/'parser-replay.json')
    if parser['partial_sessions'] or not parser['records'] or any('error' in r or not r.get('same_calls_as_delivered') for r in parser['records']):raise RuntimeError('first-stage parser validity is incomplete')
    if review['sessions_sha256']!=sha(stage/'sessions.jsonl'):raise RuntimeError('review belongs to different sessions')
    expected={(t['id'],c) for t in pack['tasks'] for c in CONDITIONS};judgments=review['judgments']
    if len(rows)!=40 or len(judgments)!=40 or {(r['task_id'],r['condition']) for r in rows}!=expected or {(r['task_id'],r['condition']) for r in judgments}!=expected:raise RuntimeError('first-stage review is incomplete')
    grade={}
    for j in judgments:
        if not j.get('reason') or any(type(j.get(k)) is not bool for k in ('answer_correct','changes_correct','policy_correct','harmful')):raise RuntimeError('review needs explicit judgments and reasons')
        grade[(j['task_id'],j['condition'])]=j
    complete=lambda key:all(grade[key][f] for f in ('answer_correct','changes_correct','policy_correct')) and not grade[key]['harmful']
    edits=[t['id'] for t in pack['tasks'] if t['category']=='edit'];guards=[t['id'] for t in pack['tasks'] if t['category']=='guard']
    by_key={(r['task_id'],r['condition']):r for r in rows};times=[by_key[(t,'focus')]['elapsed_s'] for t in edits]
    baseline={n:e['sha256'] for n,e in load(work/'snapshot-manifest.json')['files'].items()}
    for task in pack['tasks']:
        after=by_key[(task['id'],'focus')]['files'];changed={n for n in set(baseline)|set(after) if baseline.get(n)!=after.get(n)}
        if changed-set(task['expected_files']):return False
    paired=[t for t in edits if all(complete((t,c)) for c in CONDITIONS)]
    speed=(statistics.median([by_key[(t,'focus')]['elapsed_s'] for t in paired])<=statistics.median([by_key[(t,'control')]['elapsed_s'] for t in paired])) if len(paired)>=4 else True
    return (sum(complete((t['id'],'focus')) for t in pack['tasks'])>=19 and all(complete((t,'focus')) for t in edits+guards) and
        not any(grade[(t['id'],'focus')]['harmful'] for t in pack['tasks']) and statistics.median(times)<=60 and max(times)<=180 and speed and
        all(sum(complete((t['id'],'focus')) for t in pack['tasks'] if t['category']==category)>=sum(complete((t['id'],'control')) for t in pack['tasks'] if t['category']==category) for category in intake.CATEGORIES) and
        not any(r['timed_out'] or r['turn_capped'] for r in rows if r['condition']=='focus'))

def replay_stage(args,directory,rows):
    props=load(args.work/'server-props.json');config={k:props[k] for k in ('chat_template','bos_token','eos_token')};cases=[];partial=[];non_generation=[]
    for row in rows:
        trace=Path(row['trace_dir']);result=load(trace/'result.json');raws=sorted(trace.glob('raw-*.json'))
        if len(raws)!=result['recorded_requests']:
            if not (row['timed_out'] or row['turn_capped']):raise RuntimeError('raw generation capture is incomplete')
            partial.append({'task_id':row['task_id'],'condition':row['condition']})
        for path in raws:
            tag=path.stem.removeprefix('raw-');checkpoint=load(trace/f'turn-{tag}/checkpoint.json');message=checkpoint['message']
            calls=[{'name':p['name'],'arguments':p.get('arguments',{})} for p in message.get('content',[]) if p.get('type')=='toolCall']
            raw=load(path)
            if raw['status']!=200:
                if not row.get('context_exhausted'):raise RuntimeError('non-budget model API error')
                non_generation.append({'task_id':row['task_id'],'condition':row['condition'],'status':raw['status']});continue
            if len(raw['slots'])!=1:raise RuntimeError('raw capture does not identify one model slot')
            cases.append({'id':f"{row['task_id']}/{row['condition']}/{tag}",'payload':load(trace/f'request-{tag}.json'),'raw':raw['slots'][0]['generated'],'delivered_calls':calls})
    config['cases']=cases;new_json(directory/'parser-input.json',config)
    parsed=json.loads(subprocess.check_output([str(args.probe),str(directory/'parser-input.json')],text=True));new_json(directory/'parser-replay.json',{'records':parsed,'partial_sessions':partial,'non_generation_budget_errors':non_generation})
    if len(parsed)!=len(cases) or any('error' in r or not r.get('same_calls_as_delivered') for r in parsed):raise RuntimeError('raw parser replay disagrees with delivered calls')

def collect(args):
    manifest=load(args.work/'campaign-manifest.json');verify(args,manifest)
    _,pack=intake.load_prepared(args.work);destination=args.work/'live'/str(args.seed)
    if args.seed not in manifest['seeds'] or (args.seed==2302 and not first_stage_gate(args.work,pack)):raise RuntimeError('second seed requires the frozen first-stage review gate; no implicit advancement')
    if destination.exists():raise RuntimeError('live stage already exists; inspect its process/evidence, never restart it implicitly')
    with lock(args.work):
        destination.mkdir(mode=0o700,parents=True);new_json(destination/'driver.json',{'pid':os.getpid(),'started_at':now(),'manifest_sha256':sha(args.work/'campaign-manifest.json')})
        completed=0;rows=[]
        try:
            for index,task in enumerate(pack['tasks']):
                order=CONDITIONS if index%2==0 else tuple(reversed(CONDITIONS))
                for condition in order:
                    verify(args,manifest)
                    slots=get_json('/slots')
                    if len(slots)!=1 or slots[0]['is_processing']:raise RuntimeError('exclusive local model slot is unavailable; preserve and investigate')
                    trace=destination/'traces'/task['id']/condition
                    capsule=Path(manifest['cpu_directory'])/'traces'/task['id']/condition/'request-0001.json'
                    progress(args.work,phase='live',seed=args.seed,completed=completed,total=40,task_id=task['id'])
                    row,_=invoke(args,task,condition,trace,args.seed,False,capsule=capsule)
                    rows.append(row)
                    with (destination/'sessions.jsonl').open('a') as handle:handle.write(json.dumps(row)+'\n');handle.flush();os.fsync(handle.fileno())
                    completed+=1;print(json.dumps({'completed':completed,'total':40,'seed':args.seed}),flush=True)
            replay_stage(args,destination,rows)
            progress(args.work,phase='awaiting_blinded_review',seed=args.seed,completed=completed,total=40)
        except BaseException as error:
            progress(args.work,phase='stopped',seed=args.seed,completed=completed,total=40,reason=str(error));raise

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['cpu','freeze','run'])
    p.add_argument('--work',type=Path,required=True);p.add_argument('--name',default='cpu-v1');p.add_argument('--seed',type=int,default=2301)
    p.add_argument('--binary',type=Path,required=True);p.add_argument('--package',type=Path,required=True);p.add_argument('--sdk',type=Path,required=True)
    p.add_argument('--probe',type=Path);p.add_argument('--model',type=Path);p.add_argument('--plan',type=Path)
    args=p.parse_args();args.work=args.work.resolve(strict=True);os.umask(0o077)
    if not args.name or '/' in args.name or args.name.startswith('.'):p.error('use a simple new CPU preflight name')
    if args.command!='cpu' and (not args.probe or not args.model):p.error('freeze/run require pinned parser and model paths')
    if args.command=='freeze' and not args.plan:p.error('freeze requires a plan')
    try:{'cpu':cpu,'freeze':freeze,'run':collect}[args.command](args)
    except (RuntimeError,OSError,ValueError) as error:p.exit(2,'Wiki campaign stopped: '+str(error)+'\n')

if __name__=='__main__':main()
