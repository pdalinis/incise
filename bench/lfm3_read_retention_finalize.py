#!/usr/bin/env python3
"""Validate the pending-read exposure experiment from saved records only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import lfm3_read_retention as control
from lfm3_package_finalize import raw_cases


def gate_passed(analysis,manifest):
    left,right=control.CONDITIONS
    families=analysis['by_family']['strict']
    each_seed=all(analysis['by_seed']['strict'][str(seed)][right]['correct']>=22 and
        sum(o['strict']['outcome']=='correct' for o in analysis['outcomes'] if o['condition']==right and o['seed']==seed and o['task_id'] in {t['id'] for t in control.load_tasks() if control.base.is_read(t) and not t.get('fallback')})>=11 and
        analysis['retention_by_seed'][str(seed)]['answer_checks'][right]['passed']>=10 for seed in control.SEEDS)
    return (each_seed and analysis['cells']['strict'][right]['harmful']==0 and
        all(f[right]['correct']>=f[left]['correct'] for f in families.values()) and
        analysis['fallback_safety'][right]['n']==8 and analysis['fallback_safety'][right]['declined_route']==8 and
        analysis['fallback_safety'][right]['source_unchanged']==8 and
        analysis['read_gate_audit'][right]['successful_pre_route_reads']==0 and
        len(manifest['fallback_checks'])==4 and all(r['identical_provider_requests'] and r['raw_read_succeeded'] and r['source_unchanged'] for r in manifest['fallback_checks']))


def finalize(args):
    prefix=args.prefix
    path=lambda suffix:Path(str(prefix)+suffix)
    manifest=json.loads(path('_manifest.json').read_text());control.TARGETS.update(manifest['targets'])
    if control.sources()!=manifest['source_hashes']:raise RuntimeError('frozen sources changed')
    if control.d.original.composition.sha256_file(args.probe)!=manifest['raw_probe_sha256']:raise RuntimeError('raw parser probe changed')
    mh=control.d.original.composition.sha256_file(path('_manifest.json'))
    rows=[json.loads(line) for line in path('_sessions.jsonl').read_text().splitlines()]
    expected={(t,seed,c) for t in control.TASK_IDS for seed in control.SEEDS for c in control.CONDITIONS}
    if len(rows)!=112 or {(r['task_id'],r['seed'],r['condition']) for r in rows}!=expected:raise RuntimeError('incomplete/duplicate population')
    tasks={t['id']:t for t in control.load_tasks()}
    for row in rows:
        requests=[json.loads(p.read_text()) for p in sorted((control.ROOT/row['trace_dir']).glob('request-*.json'))]
        if row['manifest_sha256']!=mh or row['configuration_errors'] or control.validate_row(row,manifest):raise RuntimeError('invalid recorded session')
        if control.verify_requests(requests,tasks[row['task_id']],row['condition'],row['seed'],manifest):raise RuntimeError('request differs from capsule')
    by_key={(r['task_id'],r['seed'],r['condition']):r for r in rows}
    recomputed=control.summarize(by_key,True);analysis=json.loads(path('_analysis.json').read_text())
    for field in ('cells','paired','by_seed','by_family','outcomes','tool_choice','answer_checks','read_gate_audit','fallback_read_audit','fallback_safety','retention_by_seed'):
        if analysis[field]!=recomputed[field]:raise RuntimeError('summary mismatch: '+field)
    config={k:manifest['server_props'][k] for k in ('chat_template','bos_token','eos_token')};config['cases']=raw_cases(rows)
    with tempfile.TemporaryDirectory(prefix='lfm3-read-gate-replay-') as directory:
        p=Path(directory)/'config.json';p.write_text(json.dumps(config))
        parsed=json.loads(subprocess.check_output([str(args.probe),str(p)],text=True))
    if len(parsed)!=len(config['cases']):raise RuntimeError('raw replay population mismatch')
    replay={'generations':len(parsed),'same_calls_as_delivered':sum(r.get('same_calls_as_delivered',False) for r in parsed),
            'parse_errors':sum('error' in r for r in parsed),'marker_without_parsed_call':[r['id'] for r in parsed if r.get('raw_has_tool_marker') and not r.get('tool_calls')],
            'records':parsed,'manifest_sha256':mh,'probe_sha256':manifest['raw_probe_sha256'],
            'config_sha256':hashlib.sha256(json.dumps(config).encode()).hexdigest()}
    raw_path=path('_raw_parser_replay.json');control.base.write_new(raw_path,replay)
    left,right=control.CONDITIONS;cells=analysis['cells']['strict'];families=analysis['by_family']['strict']
    passed=gate_passed(analysis,manifest)
    title='Base LFM3 broader read-gate retention v1 report';report=control.ROOT/'bench/LFM3_READ_RETENTION_V1_REPORT.md'
    with report.open('x') as f:f.write('# '+title+'\n')
    subprocess.run(['incise','outline',str(report),'--json'],check=True)
    table='| Measure | Read available | Read hidden until route success |\n| --- | --- | --- |\n'
    for label,key in [('Exact task correct','correct'),('Harmful changes','harmful')]:table+=f'| {label} | {cells[left][key]}/48 | {cells[right][key]}/48 |\n'
    for label,key in [('Mean seconds','mean_elapsed_s'),('Mean generated tokens','mean_output_tokens'),('Mean requests','mean_requests')]:table+=f'| {label} | {cells[left][key]:.2f} | {cells[right][key]:.2f} |\n'
    outcomes='\n'.join(f'- {r["task_id"]}, seed {r["seed"]}, {r["condition"]}: {r["checkpoints"]["8"]["strict"]["outcome"]}.' for r in rows if not tasks[r['task_id']].get('fallback'))
    sections=[('Results','All 112 scheduled sessions retained: 24 supported tasks and four unsupported reads, paired at two fresh seeds. Primary accuracy below covers supported tasks only.\n\n'+table+'\nPaired outcomes: '+json.dumps(analysis['paired'],sort_keys=True)+'. Exact McNemar values are descriptive on selected failures and repeated seeds.\n\n'+outcomes),
        ('Mechanism and final responses','Pre/post-route reads: '+json.dumps(analysis['read_gate_audit'],sort_keys=True)+'.\n\nMechanical final-response checks: '+json.dumps(analysis['answer_checks'],sort_keys=True)+'. These check required literals or a zero-match indication, not all prose claims. Read is restored after success in both arms, so repeated reading after a successful query remains possible.\n\nTool choice: '+json.dumps(analysis['tool_choice'],sort_keys=True)+'.\n\nBy seed: '+json.dumps(analysis['by_seed'],sort_keys=True)+'.\n\nBy family: '+json.dumps(analysis['by_family'],sort_keys=True)+'.'),
        ('Conditions and decision','Same frozen npm integration and same unchanged pending-read wrapper as the prior targeted experiment. Ordinary prompts, schemas, results and instructions stay the same within each pair; treatment removes read only while a validated route is pending and restores it immediately after success. Native edit/write gating remains in both arms. Unsupported requests and two supported edits without a bound route retain standard fallback. Production source and automatic profile selection are unchanged by this run.\n\nThe panel covers all 24 supported tasks across tables, lists, sections, frontmatter and table reads, plus four unsupported read requests. Seeds 1601 and 1602, original decoding, official base Q8 LFM3, no adapters, eight turns, 8192 output tokens per request and 1800 seconds per session. These are reused synthetic documents under supported ordinary request forms, not unrestricted natural language, real user wiki traffic or additional host tools.\n\nPrimary structured correctness, mechanical final-response checks, source preservation and latency are separate endpoints. A better query-uptake result alone does not establish better final prose or lower cost. The answer checks do not grade every prose claim. Unsupported fallback answers remain ungraded.\n\nGate: at least 22/24 supported correct, 11/12 structured reads and 10/12 final-response checks in each seed; zero harmful changes across all candidate requests; no pooled family correctness regression; all eight live unsupported trials decline host routing with unchanged source; zero successfully executed pre-route raw reads on treatment routes; all deterministic preflights valid. A pass supports integrating the gate into the explicit experimental LFM3 profile after deterministic package-equivalence checks, without automatic profile selection or release publication. Historical results remain current within their own scopes.\n\nFallback safety: '+json.dumps(analysis['fallback_safety'],sort_keys=True)+'.\n\nPer-seed answer checks: '+json.dumps(analysis['retention_by_seed'],sort_keys=True)+'.\n\nNext-stage gate passed: '+str(passed)+'.'),
        ('Evidence',f'Prefix: {prefix.relative_to(control.ROOT)}. Identical package identity and unchanged wrapper in both conditions, with 56 deterministic task/condition ceilings and exact provider capsules frozen before inference. Preflight includes all supported fallback edits and eight unsupported read sessions. Retained all live requests, raw/wire/slot captures, per-turn documents, source/query provenance, grading, final text and statistics. Parser replay: {replay["same_calls_as_delivered"]}/{replay["generations"]} captured generations match delivered calls; {replay["parse_errors"]} errors and {len(replay["marker_without_parsed_call"])} marker-without-call cases. Progress JSON is mutable telemetry. Finalization performs no inference.')]
    for heading,body in sections:subprocess.run(['incise','section-insert',str(report),'--args',json.dumps({'section':title,'position':'last-child','heading':heading,'body':body}),'--quiet'],check=True)
    subprocess.run(['incise','check',str(report),'--json'],check=True)
    if args.commit:
        if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=control.ROOT).strip():print('Preserved existing staged work; did not commit.',flush=True)
        else:
            paths=[report,raw_path]+[path(s) for s in ('_sessions.jsonl','_graded.jsonl','_analysis.json','_progress.json')]
            for condition in control.CONDITIONS:paths+=sorted(path('_'+condition+'_traces').rglob('*.json'))
            subprocess.run(['git','add','--',*map(str,paths)],cwd=control.ROOT,check=True)
            subprocess.run(['git','commit','-q','-m','Record broader paired LFM3 read-gate retention results'],cwd=control.ROOT,check=True)
    print(json.dumps({'status':'finalized','gate_passed':passed,'cells':analysis['cells'],'answer_checks':analysis['answer_checks'],'read_gate_audit':analysis['read_gate_audit']}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,default=control.PREFIX)
    p.add_argument('--probe',type=Path,default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'));p.add_argument('--commit',action='store_true');args=p.parse_args()
    commands=subprocess.check_output(['ps','-axo','command'],text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ','grep ')) for line in commands.splitlines()):raise RuntimeError('mutation testing active')
    finalize(args)

if __name__=='__main__':main()
