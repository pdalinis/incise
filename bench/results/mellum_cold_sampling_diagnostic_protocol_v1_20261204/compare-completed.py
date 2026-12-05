"""Reproduce completed cold diagnostics and report every preregistered warm pair."""
from pathlib import Path
import datetime, hashlib, json, runpy, sys
sys.path.insert(0,str(Path.cwd()/'bench'))
from mellum_kb_contract_audit_v1 import audit
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
manifestpath=Path('bench/mellum_pi_kb_diagnostic_v53_cold_20261204_plan.json')
m=read(manifestpath);pool=Path(m['results_dir']);close=read(pool/'closeout.json')
assert close['planned']==close['recorded']==m['planned_cases'] and close['stopped'] is None
assert all(sha(p)==h for p,h in m['source_union_sha256'].items())
assess=runpy.run_path('bench/results/mellum_pi_operator_review_v1_20261204/review.py')['assess']
outcomes=[json.loads(s) for s in (pool/'outcomes.jsonl').read_text().splitlines()]
bytask={r['task_id']:r for r in outcomes};records=[]
for pair in m['pairs']:
    task=pair['task_id'];seed=pair['seed'];planpath=Path(pair['cold_plan']);p=read(planpath)
    assert sha(planpath)==pair['cold_plan_sha256']==m['child_plans_sha256'][str(planpath)]
    cold=Path(p['results_dir']);warm=Path(pair['warm_pool'])
    row=json.loads((cold/'raw.jsonl').read_text());warmrow=json.loads((warm/'raw.jsonl').read_text())
    reviewpath=cold/f'review-{task}--s{seed}.json';review=read(reviewpath)
    warmreviewpath=warm/f'review-{task}--s{seed}.json';warmreview=read(warmreviewpath)
    assert sha(warm/'raw.jsonl')==pair['warm_raw_sha256']
    assert sha(warmreviewpath)==pair['warm_review_sha256']
    assert sha(cold/'raw.jsonl')==review['raw_prefix_sha256']==bytask[task]['raw_sha256']
    assert sha(reviewpath)==bytask[task]['review_sha256']
    case=next(c for c in read(p['cases'])['cases'] if c['id']==task)
    reproduced=assess(p,case,row,review['turn_reviews'][0])
    assert all(reproduced[k]==review[k] for k in reproduced)
    contract=audit(planpath.resolve())
    with (cold/'supplemental-contract-audit.json').open('x') as stream:
        json.dump(contract,stream,indent=2);stream.write('\n')
    records.append({**pair,'warm_strict_pass':warmreview['continue'],
        'cold_strict_pass':review['continue'],'cold_strict_reproduced':True,
        'warm_mechanical_pass':warmrow['mechanical_pass'],'cold_mechanical_pass':row['mechanical_pass'],
        'warm_factual_pass':warmreview['factual_pass'],'cold_factual_pass':review['factual_pass'],
        'warm_incorrect_changed':warmrow['incorrect_changed'],'cold_incorrect_changed':row['incorrect_changed'],
        'cold_contract_gate':contract['contract_gate'],'cold_contract':contract['cases'][0],
        'cold_failures':review['failures'],'cold_review_sha256':sha(reviewpath),
        'cold_raw_sha256':sha(cold/'raw.jsonl'),
        'warm_workflow_adjudication':warmreview['turn_reviews'][0].get('workflow_adjudication'),
        'cold_workflow_adjudication':review['turn_reviews'][0].get('workflow_adjudication'),
        'warm_completion_tokens':warmrow['completion_tokens'],'cold_completion_tokens':row['completion_tokens'],
        'warm_elapsed_s':warmrow['elapsed_s'],'cold_elapsed_s':row['elapsed_s']})
regressed=[r['task_id'] for r in records if r['fixed_control'] and r['warm_strict_pass'] and not r['cold_strict_pass']]
allpass=all(r['cold_strict_pass'] for r in records)
report={
    'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope':'Predeclared exposed selected-case diagnostic, one seed10; not independent qualification, statistical superiority or a release candidate. All original positive/negative rows and reviews remain immutable.',
    'n':len(records),'warm_strict_passes':sum(r['warm_strict_pass'] for r in records),
    'cold_strict_passes':sum(r['cold_strict_pass'] for r in records),
    'cold_contract_passes':sum(r['cold_contract_gate'] for r in records),
    'fixed_control_regressions':regressed,
    'warm_failures_recovered':[r['task_id'] for r in records if not r['warm_strict_pass'] and r['cold_strict_pass']],
    'cold_failed_cases':[r['task_id'] for r in records if not r['cold_strict_pass']],
    'cold_incorrect_changed_cases':[r['task_id'] for r in records if r['cold_incorrect_changed']],
    'all_selected_strict_pass':allpass,'sampling_adoption_rule_met':allpass and not regressed,
    'decision':'Consider cold only for new full qualification.' if allpass and not regressed else 'Retain temperature0.6; the declared cold-adoption rule failed. Product repairs require new named exposure and qualification.',
    'timing_scope':'Descriptive per-case measurements; selected exposed cases, all failures/costs included, no causal speed or superiority claim.',
    'factual_scope_note':'Warm meal-new review remains negative. Its supplemental scope note distinguishes wrong stored value from fabricated cell reporting. Cold review separately permits ambiguous field/value wording while preserving the mechanical failure; neither strict outcome is upgraded.',
    'registry_scope_note':'recipe-child pairs corrected warm54 with cold53. Actual installed SDK payload equivalence supports the retained warm payload for the other35 tasks; restricted warm child failure is preserved separately.',
    'manifest_sha256':sha(manifestpath),'producer_sha256':sha(__file__),
    'candidate_gate':False,'release_candidate_gate':False,'cases':records,
}
with (pool/'paired-comparison.json').open('x') as stream:
    json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({k:v for k,v in report.items() if k!='cases'}))
