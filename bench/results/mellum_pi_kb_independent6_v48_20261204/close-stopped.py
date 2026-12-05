"""Preserve first fresh Pi48 failure before any repair source change."""
from pathlib import Path
import datetime,hashlib,json
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath=Path('bench/mellum_pi_kb_independent6_v48_20261204_plan.json');p=read(planpath);pool=Path(p['results_dir'])
rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));assert len(rows)==7
r=rows[-1];assert (r['task_id'],r['seed'])==('routine-complete',8) and r['incorrect_changed'] and not r['workflow_pass']
assert all(read(pool/f"review-{x['task_id']}--s{x['seed']}.json")['continue'] for x in rows[:-1])
assert not read(pool/'review-routine-complete--s8.json')['continue']
t=read(pool/'run-review-terminal.json');assert len(t['reviewed_cases'])==6 and t['stopped']
assert all(sha(f)==h for f,h in p['source_sha256'].items()) and sha(p['binary'])==p['binary_sha256']
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Stopped independent6 Pi48 at first real failure. Not complete accuracy or RC qualification.','process_exit':1,'planned':72,'recorded':7,'reviewed_passes':6,'failed_case':'routine-complete--s8','failure':'Model section-appends a top-level checked duplicate instead of checking existing nested task. Original task remains unchecked;false completion and preserved-nesting assertion.','failed_reply':r['final_content'],'failed_raw_failures':r['failures'],'failed_row_sha256':hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'initial_sha256':r['initial_sha256'],'final_sha256':r['final_sha256'],'source_inputs_verified':len(p['source_sha256']),'source_still_matches':True,'raw_sha256':sha(pool/'raw.jsonl'),'terminal_sha256':sha(pool/'run-review-terminal.json'),'negative_review_sha256':sha(pool/'review-routine-complete--s8.json'),'checker_limit':'Actual SDK final-hash check info with existing alignment findings establishes structural status,not the requested task-state operation.','exposure':'Independent6 now exposed;repair retests are development evidence. New model-unexposed corpus required after any source repair.','candidate_gate':False}
with (pool/'stopped-closeout.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps(report,indent=2))
