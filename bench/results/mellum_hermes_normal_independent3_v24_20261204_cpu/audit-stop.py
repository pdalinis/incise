from pathlib import Path
import json,hashlib,datetime,sys
sys.path.insert(0,'bench');import mellum_hermes_normal_audit_v8 as auditor
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath=Path('bench/mellum_hermes_normal_independent3_v24_20261204_plan.json');plan=json.loads(planpath.read_text());pool=Path(plan['results']['cpu']);rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];cases={c['id']:c for c in plan['cases']}
outcomes=[auditor.audit_row(r,cases[r['case_id']],cases[r['case_id']]['turns'][r['turn']-1]) for r in rows]
freeze_path=Path('bench/results/mellum_independent3_host_freeze_v1_20261204.json');freeze=json.loads(freeze_path.read_text());mismatches=[p for p,h in freeze['source_union_sha256'].items() if sha(p)!=h];assert not mismatches
assert len(outcomes)==35 and sum(x['pass'] for x in outcomes)==34
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Partial stopped CPU preflight, not a complete cohort or model result. No exclusion or grading correction.','plan':str(planpath),'plan_sha256':sha(planpath),'raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha('bench/mellum_hermes_normal_audit_v8.py'),'planned_turns':72,'collected_turns':len(rows),'pass':sum(x['pass'] for x in outcomes),'source_union_checked':len(freeze['source_union_sha256']),'source_mismatches':mismatches,'summary':json.loads((pool/'summary.json').read_text()),'outcomes':outcomes,'execution_gate':False,'candidate_gate':False,'diagnosis':'../mellum_hermes_child_prerequisite_diagnosis_v1_20261204/verification.json'}
(pool/'partial-verification.json').write_text(json.dumps(report,indent=2)+'\n');(pool/'audit-stop.py').write_text(Path(__file__).read_text())
print(json.dumps({k:report[k] for k in ['collected_turns','pass','source_union_checked','execution_gate','candidate_gate']}));print('lastfailures',outcomes[-1]['failures'])
