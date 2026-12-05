"""Retain deterministic evidence and parser reach; no model requests."""
import hashlib, importlib.util, json, pathlib, subprocess, sys, types
ROOT=pathlib.Path.cwd();POOL=pathlib.Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('incise_test_delete',ROOT/'plugins/hermes/test_plugin.py')
test=importlib.util.module_from_spec(spec);spec.loader.exec_module(test)
from incise import mellum_literal_plan as new
before=types.ModuleType('incise.before_metadata_delete');before.__package__='incise'
exec(subprocess.check_output(['git','show','e78095a2:plugins/hermes/mellum_literal_plan.py']).decode(),before.__dict__)
reach=[]
for filename in ('bench/mellum_hermes_normal_v26_full_20261204_plan.json','bench/mellum_hermes_normal_independent3_v25_20261204_plan.json'):
 plan=json.loads(pathlib.Path(filename).read_text());changed=[];legacy=[]
 for case in plan['cases']:
  for turn,step in enumerate(case['turns'],1):
   prompt=step['prompt'];key=new.metadata_delete_literal(prompt)
   if key:changed.append({'case':case['id'],'turn':turn,'binding':key})
   for parser in ('body_literal','compound_literal','atomic_literal','section_compound_literal'):
    if getattr(before,parser)(prompt)!=getattr(new,parser)(prompt):legacy.append([case['id'],turn,parser])
 assert not legacy
 reach.append({'plan':filename,'plan_sha256':sha(filename),'turns':sum(len(c['turns']) for c in plan['cases']),'new_complete_deletion_bindings':changed,'changed_legacy_parsers':legacy})
assert len(reach[0]['new_complete_deletion_bindings'])==2
logs={p.name:sha(p) for p in POOL.glob('*.log')}
hermes=(POOL/'hermes-tests.log').read_text();pi=(POOL/'pi-tests.log').read_text();evaluation=(POOL/'evaluation-tests.log').read_text()
assert 'all checks passed.' in hermes and '  FAIL' not in hermes
assert 'ℹ tests 206' in pi and 'ℹ tests 5' in pi and 'ℹ fail 0' in pi
assert 'Ran 105 tests' in evaluation and evaluation.rstrip().endswith('OK')
report={'scope':'Deterministic complete-key deletion binding for exact Mellum Hermes; promoted Pi child-condition candidate. No new model results or release qualification.',
 'benchmark_impact':'Targeted deletion and conditional live remeasurement plus both-host full and independent-content qualification at the resulting frozen source. New complete request ownership changes available tools and continuation; old model accuracy is historical for its exact source.',
 'hermes_assertions':hermes.count('  ok    '),'pi_tests':211,'pi_typecheck_passed':True,'evaluation_tests':105,
 'reach':reach,'source_sha256':{str(p):sha(p) for p in [pathlib.Path('plugins/hermes/mellum_literal_plan.py'),pathlib.Path('plugins/hermes/safe_routed.py'),pathlib.Path('plugins/hermes/test_plugin.py')]},
 'initial_test_failure':'Initial new test expected deletion of a nested key on a YAML sequence item marker. Existing CLI correctly refused to remove its marker. Corrected assertion verifies unchanged refusal and bytes; added successful whole-item deletion. Product logic was unchanged by assertion correction. initial-tests.log retained.',
 'logs_sha256':logs,'actual_model_calls':0,'candidate_gate':False}
with (POOL/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'hermes_assertions':report['hermes_assertions'],'reach':reach},indent=2))
