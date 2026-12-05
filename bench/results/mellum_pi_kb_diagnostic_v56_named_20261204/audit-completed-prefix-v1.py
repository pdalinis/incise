"""Reproduce every completed diagnostic's unchanged strict and typed contracts."""
from pathlib import Path
import datetime, hashlib, json, runpy, sys
sys.path.insert(0, str(Path.cwd()/'bench'))
from mellum_kb_contract_audit_v1 import audit
read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
pool = Path(__file__).resolve().parent
manifestpath = Path('bench/mellum_pi_kb_diagnostic_v56_named_20261204_plan.json')
manifest = read(manifestpath)
closeout = read(pool/'closeout.json')
assert closeout['recorded'] ==18 and closeout['planned']==36
assert read(pool/'early-stop-verification-v1.json')['parent_actual_exit']==130
assert all(sha(p) == h for p,h in manifest['source_union_sha256'].items())
assess = runpy.run_path('bench/results/mellum_pi_operator_review_v1_20261204/review.py')['assess']
outcomes = [json.loads(s) for s in (pool/'outcomes.jsonl').read_text().splitlines()]
records = []
for outcome in outcomes:
    planpath = Path(outcome['child_plan'])
    assert sha(planpath) == manifest['child_plans_sha256'][str(planpath)]
    plan = read(planpath)
    casepool = Path(plan['results_dir'])
    row = json.loads((casepool/'raw.jsonl').read_text())
    case = next(c for c in read(plan['cases'])['cases'] if c['id'] == row['task_id'])
    reviewpath = casepool/f"review-{row['task_id']}--s{row['seed']}.json"
    review = read(reviewpath)
    assert sha(reviewpath) == outcome['review_sha256']
    assert sha(casepool/'raw.jsonl') == outcome['raw_sha256'] == review['raw_prefix_sha256']
    reproduced = assess(plan,case,row,review['turn_reviews'][0])
    assert all(reproduced[k] == review[k] for k in reproduced)
    contract = audit(planpath.resolve())
    with (casepool/'supplemental-contract-audit.json').open('x') as stream:
        json.dump(contract,stream,indent=2); stream.write('\n')
    records.append({**outcome,'strict_review_reproduced':True,
        'contract_gate':contract['contract_gate'],'contract':contract['cases'][0],
        'workflow_adjudication':review['turn_reviews'][0].get('workflow_adjudication'),
        'completion_tokens':row['completion_tokens'],'elapsed_s':row['elapsed_s']})
report = {
    'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope':'Only18 completed cases of interrupted36 planned named-operation/source-context diagnostic,seed10;nineteenth interrupted and17 unstarted. No full-pool accuracy claim. Separate strict factual/byte/check/wire reproduction and supplemental typed/dispatch checks; no release qualification or unbiased accuracy claim.',
    'n':len(records),'strict_review_passes':sum(r['strict_review_pass'] for r in records),
    'contract_passes':sum(r['contract_gate'] for r in records),
    'strict_and_contract_passes':sum(r['strict_review_pass'] and r['contract_gate'] for r in records),
    'failed_cases':[r['task_id'] for r in records if not r['strict_review_pass']],
    'incorrect_changed_cases':[r['task_id'] for r in records if r['incorrect_changed']],
    'mean_completion_tokens_per_task':sum(r['completion_tokens'] for r in records)/len(records),
    'mean_elapsed_s_per_task':sum(r['elapsed_s'] for r in records)/len(records),
    'timing_scope':'Descriptive; includes failures, all provider turns and allowed concurrent CPU/I/O work.',
    'manifest_sha256':sha(manifestpath),'producer_sha256':sha(__file__),
    'candidate_gate':False,'release_candidate_gate':False,'cases':records,
}
with (pool/'completed-prefix-audit-v1.json').open('x') as stream:
    json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({k:v for k,v in report.items() if k!='cases'}))
