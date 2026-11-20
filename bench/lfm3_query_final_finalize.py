#!/usr/bin/env python3
"""Saved-record validation and reporting for post-query closure; no inference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import lfm3_query_final as control
from lfm3_package_finalize import raw_cases


def gate_passed(a, manifest, replay):
    left,right=control.CONDITIONS
    c=a['cells']['strict'];answers=a['answer_checks']
    return (c[right]['n']==24 and c[right]['correct']==24 and c[right]['harmful']==0 and
        answers[right]['passed']>=max(23,answers[left]['passed']) and
        all(a['answer_checks_by_seed'][str(seed)][right]['passed']>=11 for seed in control.SEEDS) and
        a['final_completion'][right]['passed']==24 and
        c[right]['mean_elapsed_s']<=.8*c[left]['mean_elapsed_s'] and
        c[right]['mean_output_tokens']<=c[left]['mean_output_tokens'] and
        a['read_gate_audit'][right]['successful_pre_route_reads']==0 and
        a['read_gate_audit'][right]['successful_post_route_reads']==0 and
        len(manifest['ceilings'])==56 and
        replay['parse_errors']==0 and replay['same_calls_as_delivered']==replay['generations'])


def normalized_cases(cases):
    # The unchanged C++ probe requires a tools key. Pi omits it when empty.
    # Normalize only the parser input; retain every original provider payload.
    normalized=[]
    for case in cases:
        if 'tools' not in case['payload']:
            case={**case,'payload':{**case['payload'],'tools':[]}}
            normalized.append(case['id'])
        yield case,normalized


def parser_replay(rows,manifest,probe,mh):
    config={k:manifest['server_props'][k] for k in ('chat_template','bos_token','eos_token')}
    pairs=list(normalized_cases(raw_cases(rows)))
    config['cases']=[case for case,_ in pairs]
    normalized=pairs[-1][1] if pairs else []
    with tempfile.TemporaryDirectory(prefix='lfm3-query-final-replay-') as directory:
        path=Path(directory)/'config.json';path.write_text(json.dumps(config))
        records=json.loads(subprocess.check_output([str(probe),str(path)],text=True))
    if len(records)!=len(config['cases']):raise RuntimeError('parser replay population mismatch')
    return {'generations':len(records),'same_calls_as_delivered':sum(r.get('same_calls_as_delivered',False) for r in records),
        'parse_errors':sum('error' in r for r in records),'records':records,
        'marker_without_parsed_call':[r['id'] for r in records if r.get('raw_has_tool_marker') and not r.get('tool_calls')],
        'empty_tools_normalized_for_parser_only':normalized,'manifest_sha256':mh,
        'probe_sha256':manifest['raw_probe_sha256'],'config_sha256':hashlib.sha256(json.dumps(config).encode()).hexdigest()}


def finalize(args):
    def path(s):return Path(str(args.prefix)+s)
    manifest=json.loads(path('_manifest.json').read_text());control.TARGETS.update(manifest['targets'])
    if control.sources()!=manifest['source_hashes']:raise RuntimeError('frozen sources changed')
    supplemental=json.loads(path('_supplemental_preflight.json').read_text())
    if control.d.original.composition.sha256_file(path('_cpu_manifest.json'))!=manifest['cpu_preflight_sha256']:raise RuntimeError('CPU preflight identity changed')
    if control.d.original.composition.sha256_file(path('_supplemental_preflight.json'))!=manifest['supplemental_preflight_sha256']:raise RuntimeError('supplemental preflight changed')
    if supplemental['manifest_sha256']!=manifest['cpu_preflight_sha256'] or not supplemental['all_passed'] or len(supplemental['cases'])!=6:raise RuntimeError('invalid supplemental preflight')
    if any(control.d.original.composition.sha256_file(control.ROOT/name)!=digest for name,digest in supplemental['source_hashes'].items()):raise RuntimeError('supplemental source changed')
    if control.d.original.composition.sha256_file(args.probe)!=manifest['raw_probe_sha256']:raise RuntimeError('parser probe changed')
    mh=control.d.original.composition.sha256_file(path('_manifest.json'))
    rows=[json.loads(line) for line in path('_sessions.jsonl').read_text().splitlines()]
    expected={(t,seed,c) for t in control.TASK_IDS for seed in control.SEEDS for c in control.CONDITIONS}
    if len(rows)!=48 or {(r['task_id'],r['seed'],r['condition']) for r in rows}!=expected:raise RuntimeError('incomplete or duplicate population')
    tasks={t['id']:t for t in control.load_tasks()}
    for row in rows:
        requests=[json.loads(p.read_text()) for p in sorted((control.ROOT/row['trace_dir']).glob('request-*.json'))]
        if row['manifest_sha256']!=mh or row['configuration_errors'] or control.validate_row(row,manifest):raise RuntimeError('invalid recorded session')
        if control.verify_requests(requests,tasks[row['task_id']],row['condition'],row['seed'],manifest):raise RuntimeError('provider request mismatch')
    recomputed=control.summarize({(r['task_id'],r['seed'],r['condition']):r for r in rows},True)
    analysis=json.loads(path('_analysis.json').read_text())
    for field in ('cells','paired','by_seed','by_family','outcomes','tool_choice','answer_checks','read_gate_audit','final_completion','answer_checks_by_seed'):
        if analysis[field]!=recomputed[field]:raise RuntimeError('summary mismatch: '+field)
    replay=parser_replay(rows,manifest,args.probe,mh);raw_path=path('_raw_parser_replay.json');control.base.write_new(raw_path,replay)
    passed=gate_passed(analysis,manifest,replay)
    title='Base LFM3 post-query closure v1 report';report=control.ROOT/'bench/LFM3_QUERY_FINAL_V1_REPORT.md'
    with report.open('x') as f:f.write('# '+title+'\n')
    subprocess.run(['incise','outline',str(report),'--json'],check=True)
    left,right=control.CONDITIONS;c=analysis['cells']['strict']
    table='| Measure | Read restored | Query final |\n| --- | --- | --- |\n'
    for label,key in [('Exact structured query correct','correct'),('Harmful changes','harmful')]:table+=f'| {label} | {c[left][key]}/24 | {c[right][key]}/24 |\n'
    for label,key in [('Mean seconds','mean_elapsed_s'),('Mean generated tokens','mean_output_tokens'),('Mean requests','mean_requests')]:table+=f'| {label} | {c[left][key]:.2f} | {c[right][key]:.2f} |\n'
    outcomes='\n'.join(f'- {r["task_id"]}, seed {r["seed"]}, {r["condition"]}: {r["checkpoints"]["8"]["strict"]["outcome"]}; answer check {r["answer_check"]["passed"]}; final completion {r["final_completion"]["passed"]}.' for r in rows)
    sections=[('Results','All 48 scheduled live sessions retained: twelve supported table reads at two paired fresh seeds.\n\n'+table+'\nFinal-response literal checks: '+json.dumps(analysis['answer_checks'],sort_keys=True)+'.\n\nCompleted text responses: '+json.dumps(analysis['final_completion'],sort_keys=True)+'.\n\n'+outcomes),
        ('Mechanism and validity','Read attempts/executions: '+json.dumps(analysis['read_gate_audit'],sort_keys=True)+'.\n\nBy-seed answer checks: '+json.dumps(analysis['answer_checks_by_seed'],sort_keys=True)+'.\n\nBy-seed exact query results: '+json.dumps(analysis['by_seed'],sort_keys=True)+'.\n\nPaired exact-query outcomes: '+json.dumps(analysis['paired'],sort_keys=True)+'. Repeated seeds and reused synthetic documents limit generalization; statistical values are descriptive.\n\nParser replay: '+str(replay['same_calls_as_delivered'])+'/'+str(replay['generations'])+' generations match delivered calls; '+str(replay['parse_errors'])+' errors. Missing tools keys were normalized to empty arrays only in parser-probe input for '+str(len(replay['empty_tools_normalized_for_parser_only']))+' generations; original provider requests remain untouched.'),
        ('Conditions and decision','Both arms use the same frozen integrated package with pending-read and native-write gating. First provider requests are identical. Control restores read after successful table_query. Treatment removes read after a validated host-computed table_query for the rest of that user request. Ordinary prompts, schema/result text and decoding stay identical. No other model instructions or answer data are added. Edits still restore read after success; unsupported fallback keeps standard tools. Production source and automatic profile selection are unchanged.\n\nOfficial base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, seeds 1701 and 1702, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. Three reused synthetic wiki documents and twelve supported request forms; arbitrary natural language and other host compositions remain unmeasured. Final-response checks retain the prior required-literal/zero-match logic and do not grade every prose claim. Final completion additionally requires nonempty assistant text with stop reason stop and no recognized tool-call markup.\n\nPreregistered gate requires 24/24 exact structured queries, no harmful changes, at least 23/24 literal checks and no decrease versus control, at least 11/12 literal checks per seed, all 24 completed text responses, at least 20% lower mean elapsed time, no increase in mean generated tokens, zero successful hidden reads, all 56 CPU preflights, and exact parser agreement. A pass supports production integration and broader retention, not automatic adoption or publication. Historical results remain current within their scopes.\n\nGate passed: '+str(passed)+'.'),
        ('Evidence',f'Prefix: {args.prefix.relative_to(control.ROOT)}. Package/provenance, reach analysis, preregistration, all 56 CPU task/condition ceilings, lifecycle and parser preflights, first-request capsules and source/runtime identities were frozen before inference. Retained all scored sessions, requests, raw/wire/slot captures, per-turn documents, host query reports, final text, grading and analysis. Progress JSON is mutable telemetry. Finalization uses saved evidence only.')]
    for heading,body in sections:subprocess.run(['incise','section-insert',str(report),'--args',json.dumps({'section':title,'position':'last-child','heading':heading,'body':body}),'--quiet'],check=True)
    subprocess.run(['incise','check',str(report),'--json'],check=True)
    if args.commit:
        if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=control.ROOT).strip():print('Existing staged work preserved; did not commit.',flush=True)
        else:
            paths=[report,raw_path]+[path(s) for s in ('_sessions.jsonl','_graded.jsonl','_analysis.json','_progress.json')]
            for condition in control.CONDITIONS:paths+=sorted(path('_'+condition+'_traces').rglob('*.json'))
            subprocess.run(['git','add','--',*map(str,paths)],cwd=control.ROOT,check=True)
            subprocess.run(['git','commit','-q','-m','Record paired LFM3 post-query closure results'],cwd=control.ROOT,check=True)
    print(json.dumps({'status':'finalized','gate_passed':passed,'cells':analysis['cells'],'answer_checks':analysis['answer_checks'],'final_completion':analysis['final_completion']}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,default=control.PREFIX)
    p.add_argument('--probe',type=Path,default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'));p.add_argument('--commit',action='store_true');args=p.parse_args()
    commands=subprocess.check_output(['ps','-axo','command'],text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ','grep ')) for line in commands.splitlines()):raise RuntimeError('mutation testing active')
    finalize(args)

if __name__=='__main__':main()
