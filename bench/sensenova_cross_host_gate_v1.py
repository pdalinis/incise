"""Gate one complete final-candidate full56 pool; never substitute pilot/CPU data."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
from sensenova_workflow_audit_v3 import audit as workflow_audit

SEEDS={307,331,353}
CONTEXT='bench/synthetic/sensenova-cross-host-full56-v2-20261201'
ROOT=Path(__file__).resolve().parents[1]
REFERENCE_SHA={'pi':'35e5a6077a48c671985a1552982726914a5df90e7b5fcaf7a744708c806686db',
    'hermes':'4f70ea71ade04e605fb2ca6c5055a0ddbff14afd057bb7e6f5f22dc645a64d75'}
CONTEXT_SHA='ef43c2c55bea82aa3ebfeb75684c395d33b2d07db40cca6e94fce2612ba2faa1'


def latency(rows):
    values=[row['elapsed_s'] for row in rows]
    if len(values)!=56 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 for v in values):
        return {'pass':False,'error':'Require all 56 finite nonnegative turn timings.'}
    median=statistics.median(values)
    p95=sorted(values)[math.ceil(.95*len(values))-1]
    return {'pass':median<=90 and p95<=240,'count':56,'median_s':median,'p95_s':p95,
        'estimator':'Median of all 56 turns; p95 nearest rank ceil(0.95*n), the 54th sorted turn. No excluded authored or resumed turns.'}


def review_errors(pool,plan,raw):
    errors=[];lines=raw.splitlines(keepends=True);offset=0
    for case in plan['cases']:
        count=len(case['turns']);end=offset+count
        if len(lines)<end:
            errors.append([case['id'],'missing turn(s) for factual review']);break
        records=[json.loads(line) for line in lines[offset:end]]
        if [(r['case_id'],r['turn']) for r in records]!=[(case['id'],i+1) for i in range(count)]:
            errors.append([case['id'],'wrong task/turn order'])
        file=pool/('review-'+case['id']+'.json')
        if not file.exists():errors.append([case['id'],'missing actual factual/intent review'])
        else:
            decision=json.loads(file.read_text())
            digest=hashlib.sha256(b''.join(lines[:end])).hexdigest()
            if decision.get('case_id')!=case['id'] or decision.get('continue') is not True or decision.get('raw_prefix_sha256')!=digest or not str(decision.get('review','')).strip():
                errors.append([case['id'],'invalid, refused or stale factual review'])
        offset=end
    if offset!=len(lines):errors.append(['population','extra or missing recorded turns'])
    return errors


def audit(pool,host):
    pool=Path(pool);plan=json.loads((pool/'plan.json').read_text());raw=(pool/'raw.jsonl').read_bytes()
    rows=[json.loads(line) for line in raw.splitlines()];summary=json.loads((pool/'summary.json').read_text())
    mechanical=workflow_audit(pool,host);errors=list(mechanical['errors'])
    public=[c for c in plan['cases'] if c['id'].startswith('public--')]
    authored=[c for c in plan['cases'] if not c['id'].startswith('public--')]
    if len(public)!=48 or len(authored)!=4 or sum(len(c['turns']) for c in authored)!=8 or len(rows)!=56:
        errors.append(['population','Require 48 frozen public tasks plus all eight authored turns.'])
    reference=(ROOT/f'bench/sensenova_{host}_full56_v2_20261201_plan.json').read_bytes()
    context=(ROOT/'bench/sensenova_receipt_context_v1_20261201_addendum.json').read_bytes()
    if hashlib.sha256(reference).hexdigest()!=REFERENCE_SHA[host] or plan['cases']!=json.loads(reference)['cases']:
        errors.append(['population','Task prompts, oracles or turn definitions differ from the frozen full56 reference.'])
    if hashlib.sha256(context).hexdigest()!=CONTEXT_SHA or plan.get('fixture_sha256')!=json.loads(context)['sha256']:
        errors.append(['context','Wrong or incomplete final project/corpus fixture hashes.'])
    if plan.get('seed') not in SEEDS or plan.get('model')!='sensenova-loop-9b-q8' or plan.get('profile')!='auto':
        errors.append(['recipe','Wrong final qualification seed/model/profile.'])
    if plan.get('fixture_root')!=CONTEXT or plan.get('host_patch') or plan.get('prototype_tools'):
        errors.append(['candidate','Require final receipt context and actual packaged product, with no prototype or private host overlay.'])
    if summary.get('stage')!='live' or summary.get('stopped') is not None or not summary.get('actual_provider_requests') or any(r.get('stage')!='live' for r in rows):
        errors.append(['runtime','Require a terminal, complete live pool.'])
    errors+=review_errors(pool,plan,raw)
    timing=latency(rows)
    if not timing['pass']:errors.append(['latency',timing])
    return {'decision':'PASS one final full56 pool' if not errors else 'FAIL final full56 gate',
        'host':host,'seed':plan.get('seed'),'errors':errors,'latency':timing,
        'raw_sha256':hashlib.sha256(raw).hexdigest(),'workflow_audit':mechanical,
        'scope':'One host/seed only. All six host/seed pools, separate negative gates, coherent installable packages, required CI and accurate documentation are still required. Factual reviews are unblinded operator reviews.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('host',choices=['pi','hermes']);parser.add_argument('pool',type=Path)
    args=parser.parse_args();result=audit(args.pool,args.host);print(json.dumps(result,indent=2));raise SystemExit(bool(result['errors']))
