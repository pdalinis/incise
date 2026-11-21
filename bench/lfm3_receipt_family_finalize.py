#!/usr/bin/env python3
"""Saved-record validation for the full read-family receipt test; no inference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import lfm3_receipt_family as control
from lfm3_package_finalize import raw_cases


def gate_passed(a, manifest, replay):
    left,right=control.CONDITIONS
    c=a['cells']['strict'];groups=a['groups'];answers=a['answer_checks']
    return (c[right]['n']==24 and c[right]['correct']==24 and c[right]['harmful']==0 and
        answers[right]['passed']>=max(23,answers[left]['passed']) and a['final_completion'][right]['passed']==24 and
        all(a['answer_checks_by_seed'][str(seed)][right]['passed']>=11 for seed in control.SEEDS) and
        c[right]['mean_elapsed_s']<=.8*c[left]['mean_elapsed_s'] and c[right]['mean_output_tokens']<=c[left]['mean_output_tokens'] and
        groups['residual'][right]['elapsed_s']<=.8*groups['residual'][left]['elapsed_s'] and
        groups['nonresidual'][right]['elapsed_s']<=1.1*groups['nonresidual'][left]['elapsed_s'] and
        all(groups[g][right]['answers']>=groups[g][left]['answers'] for g in ('residual','nonresidual','expansion','selected-clean')) and
        all(a['residual_by_seed'][str(seed)][right]['elapsed_s']<=a['residual_by_seed'][str(seed)][left]['elapsed_s'] and
            a['family_by_seed'][str(seed)][right]['elapsed_s']<=a['family_by_seed'][str(seed)][left]['elapsed_s'] for seed in control.SEEDS) and
        a['read_gate_audit'][right]['successful_pre_route_reads']==0 and len(manifest['ceilings'])==56 and
        replay['parse_errors']==0 and replay['same_calls_as_delivered']==replay['generations'])


def parser_replay(rows,manifest,probe,mh):
    config={k:manifest['server_props'][k] for k in ('chat_template','bos_token','eos_token')}
    config['cases']=raw_cases(rows)
    if any(not c['payload'].get('tools') for c in config['cases']):raise RuntimeError('unexpected tool-free request')
    with tempfile.TemporaryDirectory(prefix='lfm3-query-guidance-replay-') as directory:
        path=Path(directory)/'config.json';path.write_text(json.dumps(config))
        records=json.loads(subprocess.check_output([str(probe),str(path)],text=True))
    if len(records)!=len(config['cases']):raise RuntimeError('parser replay population mismatch')
    return {'generations':len(records),'same_calls_as_delivered':sum(r.get('same_calls_as_delivered',False) for r in records),
        'parse_errors':sum('error' in r for r in records),'records':records,
        'marker_without_parsed_call':[r['id'] for r in records if r.get('raw_has_tool_marker') and not r.get('tool_calls')],
        'manifest_sha256':mh,'probe_sha256':manifest['raw_probe_sha256'],
        'config_sha256':hashlib.sha256(json.dumps(config).encode()).hexdigest()}


def finalize(args):
    def path(s):return Path(str(args.prefix)+s)
    manifest=json.loads(path('_manifest.json').read_text());control.TARGETS.update(manifest['targets'])
    if control.sources()!=manifest['source_hashes']:raise RuntimeError('frozen sources changed')
    control.verify_supplemental(args,manifest)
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
    for field in ('cells','paired','by_seed','by_family','outcomes','tool_choice','answer_checks','read_gate_audit','final_completion','answer_checks_by_seed','groups','residual_by_seed','family_by_seed'):
        if analysis[field]!=recomputed[field]:raise RuntimeError('summary mismatch: '+field)
    replay=parser_replay(rows,manifest,args.probe,mh);raw_path=path('_raw_parser_replay.json');control.base.write_new(raw_path,replay)
    passed=gate_passed(analysis,manifest,replay)
    title='Base LFM3 full read-family execution receipt v1 report';report=control.ROOT/'bench/LFM3_RECEIPT_FAMILY_V1_REPORT.md'
    with report.open('x') as f:f.write('# '+title+'\n')
    subprocess.run(['incise','outline',str(report),'--json'],check=True)
    left,right=control.CONDITIONS;c=analysis['cells']['strict']
    table='| Measure | Guided result | Query receipt |\n| --- | --- | --- |\n'
    for label,key in [('Exact structured query correct','correct'),('Harmful changes','harmful')]:table+=f'| {label} | {c[left][key]}/24 | {c[right][key]}/24 |\n'
    for label,key in [('Mean seconds','mean_elapsed_s'),('Mean generated tokens','mean_output_tokens'),('Mean requests','mean_requests')]:table+=f'| {label} | {c[left][key]:.2f} | {c[right][key]:.2f} |\n'
    outcomes='\n'.join(f'- {r["task_id"]}, seed {r["seed"]}, {r["condition"]}: {r["checkpoints"]["8"]["strict"]["outcome"]}; answer check {r["answer_check"]["passed"]}; final completion {r["final_completion"]["passed"]}.' for r in rows)
    sections=[('Results','All 48 scheduled sessions retained: all twelve supported table-read tasks at two fresh paired seeds. Six tasks expand beyond the selected predecessor panel. This broadens task reach within three reused synthetic documents and supported request forms; it does not replace prior pools or establish unrestricted wiki performance.\n\n'+table+'\nFinal-response literal checks: '+json.dumps(analysis['answer_checks'],sort_keys=True)+'.\n\nCompleted text responses: '+json.dumps(analysis['final_completion'],sort_keys=True)+'.\n\n'+outcomes),
        ('Mechanism and validity','Post-query read attempts/executions: '+json.dumps(analysis['read_gate_audit'],sort_keys=True)+'. Raw read remains available in both arms.\n\nGroups: '+json.dumps(analysis['groups'],sort_keys=True)+'. Residual and nonresidual partition the twelve tasks. Expansion (six newly included tasks) and selected-clean (three original clean controls) are subsets of nonresidual and overlap that aggregate.\n\nResidual latency by seed: '+json.dumps(analysis['residual_by_seed'],sort_keys=True)+'.\n\nFamily latency by seed: '+json.dumps(analysis['family_by_seed'],sort_keys=True)+'.\n\nAnswer checks by seed: '+json.dumps(analysis['answer_checks_by_seed'],sort_keys=True)+'.\n\nPaired exact-query outcomes: '+json.dumps(analysis['paired'],sort_keys=True)+'. Statistics are descriptive on reused documents and repeated seeds.\n\nParser replay: '+str(replay['same_calls_as_delivered'])+'/'+str(replay['generations'])+' generations match delivered calls; '+str(replay['parse_errors'])+' errors. Original requests were replayed without tools normalization.'),
        ('Conditions and decision','Same frozen guided package and unchanged bench/lfm3_query_receipt.ts as the successful selected-case experiment. Only treatment prefixes successful validated filtered-query text with Executed query: plus JSON.stringify(details.query) and two newlines before the original result. Unfiltered/edit/fallback behavior, data/provenance, generic completion note, tool menus, user/system messages, confinement and refusal text remain unchanged. No answer keys, raw documents or source-path hints are added. Production code and automatic profile selection are unchanged.\n\nResidual tasks: '+', '.join(control.RESIDUAL_IDS)+'. Expansion tasks: '+', '.join(control.EXPANSION_IDS)+'. Fresh seeds 2101 and 2102; official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. Final-response required-literal/zero-match checks do not certify every prose claim. Completed text additionally requires assistant stop, nonempty text and no recognized tool markup.\n\nGate: treatment 24/24 exact queries, zero harm, at least 23/24 final-answer checks with no decrease versus control and at least 11/12 per seed, all 24 completed text responses, at least 20% lower family and residual-group mean elapsed time, no higher family generated tokens, nonresidual mean elapsed time no more than 110% of control, no answer-check regression in any reported group, no residual or family latency regression at either seed, no successful hidden pre-route reads, valid CPU/lifecycle preflights and exact parser agreement. Passing supports integrating the exact receipt after package-equivalence checks; it does not automatically adopt, publish, enable automatic selection, certify arbitrary natural language or rewrite the failed broader generic-guidance retention gate.\n\nGate passed: '+str(passed)+'.'),
        ('Evidence',f'Prefix: {args.prefix.relative_to(control.ROOT)}. Family-wide preregistration, unchanged package/wrapper identity, 56 actual-SDK CPU ceilings, six multi-user lifecycle cases, parser preflight, CPU/final manifests and source/runtime identities precede inference. All paired first requests match; filtered success prefixes are the sole deterministic provider difference. All raw/wire/slot captures, requests/results, per-turn documents, final text, grading and statistics are retained. Progress is mutable telemetry. Finalization performs no inference.')]
    for heading,body in sections:subprocess.run(['incise','section-insert',str(report),'--args',json.dumps({'section':title,'position':'last-child','heading':heading,'body':body}),'--quiet'],check=True)
    subprocess.run(['incise','check',str(report),'--json'],check=True)
    if args.commit:
        if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=control.ROOT).strip():print('Existing staged work preserved; did not commit.',flush=True)
        else:
            paths=[report,raw_path]+[path(s) for s in ('_sessions.jsonl','_graded.jsonl','_analysis.json','_progress.json')]
            for condition in control.CONDITIONS:paths+=sorted(path('_'+condition+'_traces').rglob('*.json'))
            with tempfile.NamedTemporaryFile(prefix='lfm3-receipt-family-stage-') as spec:
                spec.write(b'\0'.join(str(p.relative_to(control.ROOT)).encode() for p in paths)+b'\0');spec.flush()
                subprocess.run(['git','--literal-pathspecs','add','--pathspec-from-file='+spec.name,'--pathspec-file-nul'],cwd=control.ROOT,check=True)
            subprocess.run(['git','commit','-q','-m','Record full read-family LFM3 execution receipt results'],cwd=control.ROOT,check=True)
    print(json.dumps({'status':'finalized','gate_passed':passed,'cells':analysis['cells'],'answer_checks':analysis['answer_checks'],'final_completion':analysis['final_completion']}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,default=control.PREFIX)
    p.add_argument('--probe',type=Path,default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'));p.add_argument('--commit',action='store_true');args=p.parse_args()
    commands=subprocess.check_output(['ps','-axo','command'],text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ','grep ')) for line in commands.splitlines()):raise RuntimeError('mutation testing active')
    finalize(args)

if __name__=='__main__':main()
