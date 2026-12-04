from pathlib import Path
import hashlib,json,datetime
root=Path.cwd(); sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath=Path('bench/mellum_hermes_normal_independent3_v24_20261204_plan.json');plan=json.loads(planpath.read_text())
pool=Path(plan['results']['cpu']);lines=(pool/'raw.jsonl').read_bytes().splitlines();row=json.loads(lines[-1]);summary=json.loads((pool/'summary.json').read_text())
case=next(c for c in plan['cases'] if c['id']==row['case_id']);step=case['turns'][row['turn']-1]
assert row['case_id']=='present-prerequisite--s2' and row['stage']=='cpu'
assert row['initial_documents']==row['documents'] and row['mechanical_outcome']=='unchanged_incomplete'
assert summary['actual_provider_requests']==0 and summary['recorded_turns']==35
assert [x['argv'] for x in row['incise_cli']]==[['schema']]
assert 'The request has a prerequisite.' in row['stdout'] and 'This call was not executed.' in row['stdout']
assert '### Tern\n' in row['initial_documents']['harbor.md'] and '#### Dependencies\n' in row['initial_documents']['harbor.md']
records=[]
for request in row['provider_requests']:
 response=request['response'];records.append({'index':request['index'],'response':response})
# Responses are mock tool messages only: preserve exact output without request system prompts.
source=['plugins/hermes/request_policy.py','plugins/hermes/mellum_literal_plan.py','plugins/hermes/safe_routed.py','bench/mellum_hermes_normal_v2.py']
freeze=json.loads(Path('bench/results/mellum_independent3_host_freeze_v1_20261204.json').read_text())
print('freeze keys',list(freeze))
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Diagnosis of stopped ideal-action CPU dispatch preflight; no model reliability measurement.','plan':str(planpath),'plan_sha256':sha(planpath),'raw_file_sha256':sha(pool/'raw.jsonl'),'last_row_sha256':hashlib.sha256(lines[-1]).hexdigest(),'case':case,'original_summary':summary,'actual_provider_requests':0,'recorded_turns':35,'prior_rows':34,'last_outcome':row['mechanical_outcome'],'documents_unchanged':True,'unexpected_changes':row['unexpected_changes'],'child_exit_code':row['exit_code'],'actual_incise_cli':row['incise_cli'],'source_sha256':{p:sha(p) for p in source},'diagnosis':'The ordinary prerequisite policy blocked the scripted section_edit before execution. The parser currently supports only a global heading-exists append, not this direct-child prerequisite. pre_llm_call does not prepare an exact edit when the generic condition has no heading_condition. No outline was called, and the file remained unchanged. This is a host capability gap, not incorrect model generation or document corruption.','next_step':'Resolve a complete direct-child condition against the actual semantic outline, preserving ambiguous/missing/extra-intent/approval/hash guards; measure reach and remeasure affected Hermes execution before release. No source change or run restart performed by this diagnostic.','candidate_gate':False}
out=Path('bench/results/mellum_hermes_child_prerequisite_diagnosis_v1_20261204');out.mkdir(exist_ok=False)
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');(out/'mock-responses.json').write_text(json.dumps(records,indent=2)+'\n');(out/'diagnose.py').write_text(Path(__file__).read_text())
print(json.dumps({'out':str(out),'outcome':row['mechanical_outcome'],'actual_model_requests':0,'documents_unchanged':True}))
