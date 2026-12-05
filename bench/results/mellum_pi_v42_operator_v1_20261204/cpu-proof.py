from pathlib import Path
import datetime,hashlib,json
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath=Path('bench/mellum_pi_kb_independent5_v42_20261204_plan.json');plan=json.loads(planpath.read_text());pool=Path(plan['results_dir'])
rows=list(map(json.loads,(pool/'cpu.jsonl').read_text().splitlines()));expected=[(task,seed) for seed in plan['seeds'] for task in plan['tasks']]
assert len(expected)==72 and [(r['task_id'],r['seed']) for r in rows]==expected and all(r['mechanical_pass'] for r in rows)
terminal=json.loads((pool/'cpu-review-terminal.json').read_text());assert terminal['stopped'] is None
freeze=json.loads(Path('bench/results/mellum_independent5_qualification_freeze_v1_20261204.json').read_text());assert all(sha(p)==h for p,h in freeze['source_union_sha256'].items())
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'72 ideal CPU dispatch cases only,no model accuracy claim. Actual CPU terminal0 must be collected first.','process_exit':0,'plan_sha256':sha(planpath),'n':72,'mechanical_pass':72,'source_pins_match':True,'raw_sha256':sha(pool/'cpu.jsonl'),'actual_model_calls':0,'candidate_gate':False,'producer_sha256':sha(__file__)}
with (pool/'cpu-dispatch-verification.json').open('x') as out:json.dump(report,out,indent=2);out.write('\n')
print(json.dumps(report))
