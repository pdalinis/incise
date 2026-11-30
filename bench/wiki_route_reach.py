#!/usr/bin/env python3
"""CPU-only SDK fallback probe for private, unchanged wiki prompts.

Uses scripted responses through the existing network-disabled replay worker.
This measures route activation and request equality, never task correctness.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from wiki_pilot import ROOT, PilotError, canonical, digest, private_json, regular_file, tree_hashes, within

STANDARD=('table_edit','list_edit','section_edit','frontmatter_edit','table_get','md_tables','md_lists','md_outline')
TOOLS=('read','edit','write',*STANDARD)
PROFILES=('standard','lfm3-routed')

def probe(args):
    snapshot=args.snapshot.resolve(strict=True);work=args.work.resolve()
    if within(args.tasks.resolve(),ROOT.resolve()) or within(snapshot,ROOT.resolve()):
        raise PilotError('private prompts and snapshot must stay outside the repository')
    if work.exists() or within(work,ROOT.resolve()) or within(work,snapshot) or within(snapshot,work):
        raise PilotError('use a new private work directory outside the repository and snapshot')
    pack=json.loads(args.tasks.read_text());tasks=pack['tasks']
    if not isinstance(tasks,list) or not 1<=len(tasks)<=20 or any(
        not isinstance(t,dict) or not re.fullmatch(r'pilot-\d{3}',str(t.get('id',''))) or
        not isinstance(t.get('prompt'),str) or not t['prompt'].strip() for t in tasks
    ) or len({t['id'] for t in tasks})!=len(tasks):
        raise PilotError('provide one to twenty uniquely identified draft tasks')
    if not isinstance(pack.get('files'),list) or not pack['files'] or len(set(pack['files']))!=len(pack['files']):
        raise PilotError('provide an explicit unique snapshot files list')
    contents={name:regular_file(snapshot,name).read_bytes() for name in pack['files']}
    if args.read_document not in contents:raise PilotError('the scripted common read must belong to the snapshot')
    work.mkdir(mode=0o700,parents=True);cwd=work/'wiki';cwd.mkdir(mode=0o700)
    agent=work/'agent';agent.mkdir(mode=0o700)
    for name,data in contents.items():
        target=cwd/name;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        target.write_bytes(data);target.chmod(0o600)
    before={name:digest(data) for name,data in contents.items()};rows=[]
    for task in tasks:
        paired={}
        for profile in PROFILES:
            traces=work/task['id']/profile;traces.mkdir(mode=0o700,parents=True)
            request={'piSdk':str(args.pi_sdk.resolve(strict=True)),'extension':str(args.extension.resolve(strict=True)),
                'cwd':str(cwd),'agentDir':str(agent),'traceDir':str(traces),'fixture':str(cwd/args.read_document),
                'endpoint':'http://127.0.0.1:1/v1','model':{'id':'lfm3-1.7b-q8','reasoning':True,'contextWindow':32768,'maxTokens':8192},
                'tools':list(TOOLS),'prompt':task['prompt'],'seed':2201,'maxTurns':4,
                'recordActiveTools':True,'recordProviderRequests':True,'recordProviderPayloads':True,
                'mockCalls':[{'name':'read','arguments':{'path':args.read_document}},
                    {'name':'md_outline','arguments':{'path':args.read_document}}]}
            private_json(traces/'input.json',request)
            result=subprocess.run(['node',str(ROOT/'bench/lfm3_read_gate_equivalence_trial.mjs')],input=json.dumps(request),
                text=True,capture_output=True,timeout=60,env={**os.environ,'INCISE_BIN':str(args.incise.resolve(strict=True)),'INCISE_PROFILE':profile})
            (traces/'stdout.txt').write_text(result.stdout);(traces/'stderr.txt').write_text(result.stderr)
            if result.returncode:raise PilotError('SDK reach worker failed; inspect private traces')
            data=json.loads(result.stdout.split('PI_BENCH_RESULT=',1)[1])
            requests=[json.loads(p.read_text()) for p in sorted(traces.glob('request-*.json'))]
            names=[t['function']['name'] for t in requests[0]['tools']] if requests else []
            if set(names)!=set(TOOLS):raise PilotError('bound route or different composition encountered; this scripted probe requires standard fallback')
            if len(requests)!=3 or data.get('error') or data.get('capped') or any(t.get('error') for t in data['turns']):
                raise PilotError('scripted SDK exchange failed; inspect private traces')
            if [t['name'] for t in data['tool_results']]!=['read','md_outline'] or any(t['is_error'] for t in data['tool_results']):
                raise PilotError('scripted read/outline failed; inspect private traces')
            paired[profile]={'requests':requests,'results':data['tool_results'],'active_tools':data['active_tools'],
                'bound_route':bool(set(names)-set(TOOLS)),'tool_names':names}
            if tree_hashes(cwd)!=before:raise PilotError('CPU read probe changed the copied wiki')
        a,b=(paired[p] for p in PROFILES)
        rows.append({'task_id':task['id'],'bound_route':b['bound_route'],
            'first_request_equal':a['requests'][0]==b['requests'][0],
            'all_three_requests_equal':a['requests']==b['requests'],
            'scripted_tool_results_equal':a['results']==b['results'],
            'active_tool_history_equal':a['active_tools']==b['active_tools'],
            'request_commitments':{p:[digest(canonical(r)) for r in paired[p]['requests']] for p in PROFILES}})
    for name,value in before.items():
        if digest(regular_file(snapshot,name).read_bytes())!=value:raise PilotError('input snapshot changed during probe')
    summary={'schema_version':1,'kind':'CPU-only scripted SDK reach','performs_model_inference':False,
        'tasks':len(tasks),'sessions':len(tasks)*2,'scripted_reads_per_session':2,
        'bound_routes':sum(r['bound_route'] for r in rows),
        'equal_first_requests':sum(r['first_request_equal'] for r in rows),
        'equal_all_three_requests':sum(r['all_three_requests_equal'] for r in rows),
        'equal_scripted_results':sum(r['scripted_tool_results_equal'] for r in rows),
        'equal_active_tool_histories':sum(r['active_tool_history_equal'] for r in rows),
        'snapshot_unchanged':True,'task_pack_commitment':digest(canonical(pack)),
        'prompt_commitment':digest(canonical([{'id':t['id'],'prompt':t['prompt']} for t in tasks])),
        'snapshot_commitment':digest(canonical(before)),
        'rows_commitment':digest(canonical(rows)),
        'limitation':'Scripted reads and outlines establish reach and bounded exchange equality; no model answers or universal executor equivalence are measured.'}
    private_json(work/'rows.json',rows);private_json(work/'summary.json',summary)
    return summary

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('tasks','snapshot','work','extension','pi-sdk','incise'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--read-document',default='INDEX.md');args=parser.parse_args()
    # All worker traces, including copies of private tool results, are owner-only.
    os.umask(0o077)
    try:result=probe(args)
    except (PilotError,OSError,ValueError,KeyError,subprocess.TimeoutExpired) as error:
        parser.exit(2,'CPU reach refused: '+str(error)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
