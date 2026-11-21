#!/usr/bin/env python3
"""Saved-record validation/reporting for post-query guidance; no inference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import lfm3_guidance_retention as control
from lfm3_package_finalize import raw_cases


def gate_passed(a, manifest, replay):
    left,right=control.CONDITIONS
    c=a['cells']['strict'];answers=a['answer_checks'];reads=a['by_family']['strict']['table-read']
    efficiency=a['read_efficiency']
    return (c[right]['n']==48 and c[right]['harmful']==0 and reads[right]['correct']==24 and
        all(a['by_seed']['strict'][str(seed)][right]['correct']>=22 for seed in control.SEEDS) and
        all(f[right]['correct']>=f[left]['correct'] for f in a['by_family']['strict'].values()) and
        answers[right]['passed']>=max(23,answers[left]['passed']) and
        all(a['answer_checks_by_seed'][str(seed)][right]['passed']>=11 for seed in control.SEEDS) and
        a['final_completion'][right]['passed']==24 and
        efficiency[right]['elapsed_s']<=.8*efficiency[left]['elapsed_s'] and
        efficiency[right]['completion_tokens']<=efficiency[left]['completion_tokens'] and
        a['read_gate_audit'][right]['successful_pre_route_reads']==0 and
        a['fallback_safety'][right]['n']==8 and a['fallback_safety'][right]['declined_route']==8 and
        a['fallback_safety'][right]['source_unchanged']==8 and
        len(manifest['ceilings'])==56 and replay['parse_errors']==0 and
        replay['same_calls_as_delivered']==replay['generations'])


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
    if len(rows)!=112 or {(r['task_id'],r['seed'],r['condition']) for r in rows}!=expected:raise RuntimeError('incomplete or duplicate population')
    tasks={t['id']:t for t in control.load_tasks()}
    for row in rows:
        requests=[json.loads(p.read_text()) for p in sorted((control.ROOT/row['trace_dir']).glob('request-*.json'))]
        if row['manifest_sha256']!=mh or row['configuration_errors'] or control.validate_row(row,manifest):raise RuntimeError('invalid recorded session')
        if control.verify_requests(requests,tasks[row['task_id']],row['condition'],row['seed'],manifest):raise RuntimeError('provider request mismatch')
    recomputed=control.summarize({(r['task_id'],r['seed'],r['condition']):r for r in rows},True)
    analysis=json.loads(path('_analysis.json').read_text())
    for field in ('cells','paired','by_seed','by_family','outcomes','tool_choice','answer_checks','read_gate_audit','final_completion','answer_checks_by_seed','fallback_safety','read_efficiency','query_read_audit'):
        if analysis[field]!=recomputed[field]:raise RuntimeError('summary mismatch: '+field)
    replay=parser_replay(rows,manifest,args.probe,mh);raw_path=path('_raw_parser_replay.json');control.base.write_new(raw_path,replay)
    passed=gate_passed(analysis,manifest,replay)
    title='Base LFM3 packaged guidance retention v1 report';report=control.ROOT/'bench/LFM3_GUIDANCE_RETENTION_V1_REPORT.md'
    with report.open('x') as f:f.write('# '+title+'\n')
    subprocess.run(['incise','outline',str(report),'--json'],check=True)
    left,right=control.CONDITIONS;c=analysis['cells']['strict']
    table='| Measure | Plain result | Completion guidance |\n| --- | --- | --- |\n'
    for label,key in [('Exact supported task correct','correct'),('Harmful changes','harmful')]:table+=f'| {label} | {c[left][key]}/48 | {c[right][key]}/48 |\n'
    for label,key in [('Mean seconds','mean_elapsed_s'),('Mean generated tokens','mean_output_tokens'),('Mean requests','mean_requests')]:table+=f'| {label} | {c[left][key]:.2f} | {c[right][key]:.2f} |\n'
    outcomes='\n'.join(f'- {r["task_id"]}, seed {r["seed"]}, {r["condition"]}: {r["checkpoints"]["8"]["strict"]["outcome"]}; answer check {r.get("answer_check",{}).get("passed","ungraded")}; final completion {r["final_completion"]["passed"]}.' for r in rows)
    sections=[('Results','All 112 scheduled live sessions retained: 24 supported tasks and four unsupported requests, both packages at two fresh paired seeds. Primary table covers 48 supported task/seed observations per package; unsupported requests are separate.\n\n'+table+'\nRead-only efficiency: '+json.dumps(analysis['read_efficiency'],sort_keys=True)+'.\n\nFinal-response literal checks: '+json.dumps(analysis['answer_checks'],sort_keys=True)+'.\n\nCompleted read text responses: '+json.dumps(analysis['final_completion'],sort_keys=True)+'.\n\n'+outcomes),
        ('Mechanism and validity','Bound-route read attempts/executions: '+json.dumps(analysis['read_gate_audit'],sort_keys=True)+'. Supported table-query read attempts/executions: '+json.dumps(analysis['query_read_audit'],sort_keys=True)+'. Post-success raw read remains available in both packages.\n\nBy-seed answer checks: '+json.dumps(analysis['answer_checks_by_seed'],sort_keys=True)+'.\n\nBy-seed structured correctness: '+json.dumps(analysis['by_seed'],sort_keys=True)+'.\n\nBy-family correctness: '+json.dumps(analysis['by_family'],sort_keys=True)+'.\n\nUnsupported fallback: '+json.dumps(analysis['fallback_safety'],sort_keys=True)+'. Fallback answers are ungraded; declined host routing and unchanged source are safety endpoints.\n\nPaired outcomes: '+json.dumps(analysis['paired'],sort_keys=True)+'. Repeated seeds and reused synthetic documents limit generalization; statistical values are descriptive.\n\nRaw-parser replay: '+str(replay['same_calls_as_delivered'])+'/'+str(replay['generations'])+' generations match delivered calls; '+str(replay['parse_errors'])+' errors.'),
        ('Conditions and decision','Both arms load actual frozen npm packages through identical fixture confinement; there is no completion-note benchmark wrapper. Both retain pending-read and native-write gates and restore read after success. Only the integrated candidate appends the exact measured completion note to successful validated LFM3 host queries. Exact report/query data and source guards stay unchanged. First requests match in each pair; deterministic edit/fallback requests match throughout. Standard/auto selection is unchanged, and no release is published.\n\nOfficial base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, seeds 1901 and 1902, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. The panel covers twelve edits across tables/lists/sections/frontmatter, twelve table reads and four unsupported reads, using three synthetic documents. Arbitrary natural language, real traffic and other host compositions remain unmeasured. Final-response literal checks do not grade every prose claim. Read completion requires a nonempty assistant answer with stop reason stop and no recognized tool markup.\n\nGate: at least 22/24 supported tasks correct per seed, all 24 structured reads correct, no pooled correctness regression in any supported family, zero harmful changes, at least 23/24 read literal checks and no decrease versus control, at least 11/12 literal checks per seed, all 24 completed read responses, at least 20% lower read-only mean elapsed time and no increase in read-only generated tokens, all eight candidate unsupported requests declining routing with unchanged source, no successful hidden pre-route reads, valid CPU/equivalence checks and exact parser replay. A pass retains the explicit experimental implementation in the measured scope; automatic selection and publication require separate authorization/evidence. Historical results remain current within their conditions.\n\nGate passed: '+str(passed)+'.'),
        ('Evidence',f'Prefix: {args.prefix.relative_to(control.ROOT)}. Frozen previous/candidate package archives and provenance, preregistration, 56 task/condition CPU ceilings, six lifecycle checks, parser preflight, CPU/final manifests, and source/runtime identities precede inference. Candidate equals the measured prototype on 58 paired CPU replay/probe cases, including all 24 recorded treatment sessions with original tool/model results preserved. Retained append-only sessions, per-turn documents, exact requests/tool results, raw/wire/slot captures, final text, grading, analysis and parser replay. Progress is mutable telemetry. Finalization performs no inference.')]
    for heading,body in sections:subprocess.run(['incise','section-insert',str(report),'--args',json.dumps({'section':title,'position':'last-child','heading':heading,'body':body}),'--quiet'],check=True)
    subprocess.run(['incise','check',str(report),'--json'],check=True)
    if args.commit:
        if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=control.ROOT).strip():print('Existing staged work preserved; did not commit.',flush=True)
        else:
            paths=[report,raw_path]+[path(s) for s in ('_sessions.jsonl','_graded.jsonl','_analysis.json','_progress.json')]
            for condition in control.CONDITIONS:paths+=sorted(path('_'+condition+'_traces').rglob('*.json'))
            with tempfile.NamedTemporaryFile(prefix='lfm3-guidance-retention-stage-') as spec:
                spec.write(b'\0'.join(str(p.relative_to(control.ROOT)).encode() for p in paths)+b'\0');spec.flush()
                subprocess.run(['git','--literal-pathspecs','add','--pathspec-from-file='+spec.name,'--pathspec-file-nul'],cwd=control.ROOT,check=True)
            subprocess.run(['git','commit','-q','-m','Record broader packaged LFM3 guidance retention results'],cwd=control.ROOT,check=True)
    print(json.dumps({'status':'finalized','gate_passed':passed,'cells':analysis['cells'],'answer_checks':analysis['answer_checks'],'final_completion':analysis['final_completion']}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,default=control.PREFIX)
    p.add_argument('--probe',type=Path,default=Path('/private/tmp/incise-lfm3-20261115/raw-probe'));p.add_argument('--commit',action='store_true');args=p.parse_args()
    commands=subprocess.check_output(['ps','-axo','command'],text=True)
    if any('bench/mutate.py' in line and not line.startswith(('rg ','grep ')) for line in commands.splitlines()):raise RuntimeError('mutation testing active')
    finalize(args)

if __name__=='__main__':main()
