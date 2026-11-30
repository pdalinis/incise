#!/usr/bin/env python3
"""Validate the pending-read exposure experiment from saved records only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import lfm3_read_gate_trial as control
from lfm3_package_finalize import raw_cases


def finalize(args):
    prefix=args.prefix
    path=lambda suffix:Path(str(prefix)+suffix)
    manifest=json.loads(path('_manifest.json').read_text());control.TARGETS.update(manifest['targets'])
    if control.sources()!=manifest['source_hashes']:raise RuntimeError('frozen sources changed')
    if control.d.original.composition.sha256_file(args.probe)!=manifest['raw_probe_sha256']:raise RuntimeError('raw parser probe changed')
    mh=control.d.original.composition.sha256_file(path('_manifest.json'))
    rows=[json.loads(line) for line in path('_sessions.jsonl').read_text().splitlines()]
    expected={(t,seed,c) for t in control.TASK_IDS for seed in control.SEEDS for c in control.CONDITIONS}
    if len(rows)!=36 or {(r['task_id'],r['seed'],r['condition']) for r in rows}!=expected:raise RuntimeError('incomplete/duplicate population')
    tasks={t['id']:t for t in control.load_tasks()}
    for row in rows:
        requests=[json.loads(p.read_text()) for p in sorted((control.ROOT/row['trace_dir']).glob('request-*.json'))]
        if row['manifest_sha256']!=mh or row['configuration_errors'] or control.validate_row(row,manifest):raise RuntimeError('invalid recorded session')
        if control.verify_requests(requests,tasks[row['task_id']],row['condition'],row['seed'],manifest):raise RuntimeError('request differs from capsule')
    by_key={(r['task_id'],r['seed'],r['condition']):r for r in rows}
    recomputed=control.summarize(by_key,True);analysis=json.loads(path('_analysis.json').read_text())
    for field in ('cells','paired','by_seed','by_family','outcomes','tool_choice','answer_checks','read_gate_audit'):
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
    edits=sum(families[f][right]['correct'] for f in families if f!='table-read')
    passed=(cells[right]['correct']>=16 and cells[right]['harmful']==0 and edits==4 and
            families['table-read'][right]['correct']>=12 and analysis['answer_checks'][right]['passed']>=12 and
            all(f[right]['correct']>=f[left]['correct'] for f in families.values()) and
            analysis['read_gate_audit'][right]['successful_pre_route_reads']==0 and
            len(manifest['fallback_checks'])==4 and all(r['identical_provider_requests'] and r['raw_read_succeeded'] and r['source_unchanged'] for r in manifest['fallback_checks']))
    title='Base LFM3 pending-read exposure v1 report';report=control.ROOT/'bench/LFM3_READ_GATE_V1_REPORT.md'
    with report.open('x') as f:f.write('# '+title+'\n')
    subprocess.run(['incise','outline',str(report),'--json'],check=True)
    table='| Measure | Read available | Read hidden until route success |\n| --- | --- | --- |\n'
    for label,key in [('Exact task correct','correct'),('Harmful changes','harmful')]:table+=f'| {label} | {cells[left][key]}/18 | {cells[right][key]}/18 |\n'
    for label,key in [('Mean seconds','mean_elapsed_s'),('Mean generated tokens','mean_output_tokens'),('Mean requests','mean_requests')]:table+=f'| {label} | {cells[left][key]:.2f} | {cells[right][key]:.2f} |\n'
    outcomes='\n'.join(f'- {r["task_id"]}, seed {r["seed"]}, {r["condition"]}: {r["checkpoints"]["8"]["strict"]["outcome"]}.' for r in rows)
    sections=[('Results','All 36 scheduled sessions retained.\n\n'+table+'\nPaired outcomes: '+json.dumps(analysis['paired'],sort_keys=True)+'. Exact McNemar values are descriptive on selected failures and repeated seeds.\n\n'+outcomes),
        ('Mechanism and final responses','Pre/post-route reads: '+json.dumps(analysis['read_gate_audit'],sort_keys=True)+'.\n\nMechanical final-response checks: '+json.dumps(analysis['answer_checks'],sort_keys=True)+'. These check required literals or a zero-match indication, not all prose claims. Read is restored after success in both arms, so repeated reading after a successful query remains possible.\n\nTool choice: '+json.dumps(analysis['tool_choice'],sort_keys=True)+'.\n\nBy seed: '+json.dumps(analysis['by_seed'],sort_keys=True)+'.\n\nBy family: '+json.dumps(analysis['by_family'],sort_keys=True)+'.'),
        ('Conditions and decision','The same unchanged frozen npm package, original ordinary prompts, route schemas, results and system instructions run in both conditions. Only the benchmark wrapper hides raw read while a validated route is pending in treatment. After success it restores read immediately. Native edit/write gating is present in both arms. Unsupported requests retain identical fallback, verified by eight actual-SDK sessions. The wrapper is benchmark-only; production profile defaults remain unchanged.\n\nNine prespecified tasks cover two stalled edits, six raw-read bypasses and one query followed by repeated reads. Seeds 1501 and 1502, original decoding, base Q8 LFM3, no adapters, eight turns, 8192-token request cap and 1800-second session budget. This targeted mechanism panel does not establish general wiki accuracy or supersede earlier pools.\n\nPredeclared follow-up gate: at least 16/18 correct, all four edit trials correct, at least 12/14 structured reads and 12/14 final-response literal checks, zero harm, no family correctness regression, zero successfully executed pre-route raw reads in treatment, and all fallback checks pass. Passing advances to a wider retention panel, not adoption or automatic profile selection.\n\nNext-stage gate passed: '+str(passed)+'.'),
        ('Evidence',f'Prefix: {prefix.relative_to(control.ROOT)}. Frozen package identity, 18 deterministic route ceilings, eight fallback sessions, exact provider capsules and source hashes precede live inference. Retained all requests, raw/wire/slot captures, per-turn documents, source/query provenance, grading and final text. Parser replay: {replay["same_calls_as_delivered"]}/{replay["generations"]} captured generations match delivered calls; {replay["parse_errors"]} errors and {len(replay["marker_without_parsed_call"])} marker-without-call cases. Progress JSON is mutable telemetry. Finalization performs no inference.')]
    for heading,body in sections:subprocess.run(['incise','section-insert',str(report),'--args',json.dumps({'section':title,'position':'last-child','heading':heading,'body':body}),'--quiet'],check=True)
    subprocess.run(['incise','check',str(report),'--json'],check=True)
    if args.commit:
        if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=control.ROOT).strip():print('Preserved existing staged work; did not commit.',flush=True)
        else:
            paths=[report,raw_path]+[path(s) for s in ('_sessions.jsonl','_graded.jsonl','_analysis.json','_progress.json')]
            for condition in control.CONDITIONS:paths+=sorted(path('_'+condition+'_traces').rglob('*.json'))
            subprocess.run(['git','add','--',*map(str,paths)],cwd=control.ROOT,check=True)
            subprocess.run(['git','commit','-q','-m','Record paired LFM3 pending-read exposure results'],cwd=control.ROOT,check=True)
    print(json.dumps({'status':'finalized','gate_passed':passed,'cells':analysis['cells'],'answer_checks':analysis['answer_checks'],'read_gate_audit':analysis['read_gate_audit']}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,default=control.PREFIX)
    p.add_argument('--probe',type=Path,default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'));p.add_argument('--commit',action='store_true');args=p.parse_args()
    commands=subprocess.check_output(['ps','-axo','command'],text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ','grep ')) for line in commands.splitlines()):raise RuntimeError('mutation testing active')
    finalize(args)

if __name__=='__main__':main()
