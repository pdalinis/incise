from pathlib import Path
import datetime,hashlib,importlib.util,json,re,subprocess,sys
root=Path.cwd();module=importlib.util.spec_from_file_location('incise',root/'plugins/hermes/__init__.py',submodule_search_locations=[str(root/'plugins/hermes')]);package=importlib.util.module_from_spec(module);sys.modules['incise']=package;module.loader.exec_module(package)
from incise.mellum_table import literal_row_add
plans=['bench/mellum_pi_kb_regression_v17_full_20261204_plan.json','bench/mellum_hermes_normal_v28_full_20261204_plan.json','bench/mellum_pi_kb_independent3_v18_20261204_plan.json','bench/mellum_hermes_normal_independent3_v29_20261204_plan.json']
requests=[]
for name in plans:
 plan=json.loads(Path(name).read_text())
 if 'results_dir' in plan:
  cases={c['id']:c for c in json.loads(Path(plan['cases']).read_text())['cases']}
  requests.extend({'plan':name,'case':f'{task}--s{seed}','prompt':cases[task]['instruction']} for seed in plan['seeds'] for task in plan['tasks'])
 else:
  requests.extend({'plan':name,'case':case['id'],'turn':n,'prompt':turn['prompt']} for case in plan['cases'] for n,turn in enumerate(case['turns'],1))
node="import {literalRowAdd} from './plugins/pi/extension/mellum-table.ts';let s='';for await(const b of process.stdin)s+=b;process.stdout.write(JSON.stringify(JSON.parse(s).map(x=>literalRowAdd(x.prompt)??null)));"
pi=json.loads(subprocess.check_output(['node','--experimental-strip-types','--input-type=module','-e',node],input=json.dumps(requests),text=True))
hermes=[literal_row_add(r['prompt']) for r in requests];assert pi==hermes
matches=[{**r,'binding':b} for r,b in zip(requests,pi) if b]
assert len(matches)==4 and all(r['case'].startswith('equipment-add--') for r in matches)
assert all('independent3' in r['plan'] for r in matches)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
files=['plugins/pi/extension/mellum-table.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/test/mellum-table.test.ts','plugins/pi/test/prepared-writes.test.ts','plugins/hermes/mellum_table.py','plugins/hermes/safe_routed.py','plugins/hermes/test_plugin.py']
folder=Path(__file__).parent
logs={p.name:sha(p) for p in folder.glob('*.log')}
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'benchmark_impact':'Targeted live remeasurement required for complete ordered row insertion. Original development tasks have zero parser matches; their results remain evidence at their frozen source, not silently repinned current-source qualification. Fresh Pi18 stopped on first real failure and must not be resumed. No new actual model calls after this fix.','requests_scanned':len(requests),'parser_parity':True,'matches':matches,'source_sha256':{p:sha(p) for p in files},'log_sha256':logs,'pi_suite_summaries':re.findall(r'ℹ (?:tests|pass|fail) \d+', (folder/'pi-tests.log').read_text()),'hermes_passing_assertions':len(re.findall(r'^  ok ',(folder/'hermes-tests.log').read_text(),re.M)),'evaluation_tests':(folder/'evaluation-tests.log').read_text().strip(),'checks':'Pi npm test,Pi typecheck,Hermes assertions,evaluation unit tests exit0. Initial new Pi stale test expected a returned object; actual correct thrown stale refusal required assert.rejects. Initial failed log retained.','core_schemas_refusals':'No core,CLI,default schema or refusal changes. Existing model-specific prepared table-add-row tool reused. Exact Mellum and opt-in safe-routed scope only.','candidate_gate':False,'remaining':'Preregister and run focused model tests; then qualifying complete and model-unexposed-content repeated-seed evidence,updated packages/docs/CI and publication.'}
with (folder/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({k:report[k] for k in ['requests_scanned','parser_parity','matches','pi_suite_summaries','hermes_passing_assertions','evaluation_tests','candidate_gate']},indent=2))
