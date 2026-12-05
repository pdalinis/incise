"""Seal independent10 and preregister all200 final-source Pi workflows before exposure."""
from pathlib import Path
import datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent;root=Path.cwd();decl=read(out/'declaration.json')
assert all(sha(p)==h for p,h in decl['source_sha256'].items())
corpus=Path('bench/synthetic/mellum-kb-independent10-v1-20261204');tasks=read(corpus/'cases.json')['cases'];assert len(tasks)==36
oracle=read(out/'oracle-verification.json');assert oracle['cases']==oracle['pass']==36 and oracle['receipts']==155
manual=read(out/'manual-oracle-review.json');assert len(manual['reviews'])==36 and manual['cases_sha256']==sha(corpus/'cases.json') and all(r['instruction_matches_expected_change'] for r in manual['reviews'])
assert not {c['instruction'] for c in tasks}&{c['instruction'] for c in read('bench/synthetic/mellum-kb-independent7-v1-20261204/cases.json')['cases']}
def write(p,d):
 with Path(p).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
files=[p for folder in [corpus,out] for p in folder.iterdir() if p.is_file()]
seal=out/'corpus-freeze-v1.json';write(seal,{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Developer-aware,not blinded. New map-library instructions/data/formatting authored only after frozen recovery67 source and focused26 success;zero model exposure before seal. Exact35 atomic mutations across36tasks reproduced independently by Python and actual same-versionB2 readers/writers/checker.','tasks':36,'families':7,'seeds':[16,17],'manual_review':'Read all four resulting documents and authored/reviewed every instruction and operation. Reordered Source/Owner/Copies/Location table columns,plus-marker nested tasks with reversed order,separate period-marker queue starting8,ATX root,escaped table identity,scoped duplicate Inventory tables,YAML null,interleaved family order and varied natural request forms. Some elementary/common grammar overlaps old cases;no blinding or universal language claim. No hidden dispatch corrections or expected values from model output.','files_sha256':{str(p.resolve().relative_to(root)):sha(p) for p in files},'actual_model_calls':0,'candidate_gate':False})
configs=[('independent10_v71','bench/mellum_pi_kb_v67_append_recovery_focus_20261204_plan.json',[16,17],str(corpus/'cases.json'),[c['id'] for c in tasks],'bench/results/mellum_pi_kb_v67_append_recovery_focus_20261204/verification.json'),('regression_v72_studio','bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json',[4,5],None,None,'bench/results/mellum_pi_kb_independent10_v71_20261204/verification.json'),('regression_v73_original','bench/mellum_pi_kb_regression_v45_original_20261204_plan.json',[0,1],None,None,'bench/results/mellum_pi_kb_regression_v72_studio_20261204/verification.json')]
prepared=[];inputs=set(decl['source_sha256'])|{str(p.resolve().relative_to(root)) for p in files+[seal]}
for label,basepath,seeds,cases,ids,entry in configs:
 p=read(basepath);name='mellum_pi_kb_'+label+'_20261204';path=Path('bench')/(name+'_plan.json');operator=Path('bench/results')/('mellum_pi_'+label+'_operator_v1_20261204');operator.mkdir(exist_ok=True)
 for filename in ['inspect-row.py','wait-inspect.py','assess.py','closeout.py','admit.py']:
  s=(Path('bench/results/mellum_pi_v59_owned_cells_operator_v1_20261204')/filename).read_text().replace('mellum_pi_kb_v59_owned_cells_20261204',name)
  s=s.replace('incise-final59-',f'incise-{label}-').replace('Exposed final-source focused entry,not full qualification. ',f'Final-source {label} component,not global RC. ')
  if filename=='closeout.py':
   s=s.replace("assert expected==10 and plan['seeds']==[10,11]",f"assert expected=={72 if ids is not None or 'studio' in label else 56} and plan['seeds']=={seeds!r}")
   s=s.replace("bench/results/mellum_final_pi_source_freeze_v2_20261204.json","bench/results/mellum_final_pi_source_freeze_v5_20261204.json")
   s=s.replace('Completed ten exposed final-source focused entry model workflows',f'Completed {label} final-source actual model workflows').replace('All10 actual','All actual').replace('These are exposed focused tasks; not independent qualification or global RC.',f'This is the {label} component only;not global RC. Developer-aware independent10 was model-unexposed before seal;Studio/original are exposed regressions.').replace('All200 actual independent72+exposed128 qualification and final package/CI/docs/site/publication','All remaining final200 components and final package/CI/docs/site/publication')
  if filename=='admit.py':
   s=s.replace("assert len(rows)==10 and all(r['mechanical_pass'] for r in rows)","assert len(rows)==len(p['tasks'])*len(p['seeds']) and all(r['mechanical_pass'] for r in rows)")
   marker="c=read('bench/results/mellum_checkpoint_before_full_v1_20261204.json')"
   prefix="entry=read(p['entry_verification']);assert entry['candidate_gate']\nseal=read(p['corpus_freeze']);assert sha(p['corpus_freeze'])==p['corpus_freeze_sha256'] and all(sha(n)==h for n,h in seal['files_sha256'].items())\nassert read(pool/'cpu-parent-terminal.json')['exit_code']==0\n"
   s=s.replace(marker,prefix+marker).replace('Focused ten actual entry admission only;not qualification. CPU10 actual exit0 collected separately.',f'{label} component admission only;not completed qualification. Matching CPU count and actual exit0 verified.')
  (operator/filename).write_text(s)
 p.update(name=name,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),seeds=seeds,results_dir='bench/results/'+name,
  cases=cases or p['cases'],tasks=ids or p['tasks'],entry_verification=entry,
  binary='/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise',binary_sha256='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11',
  action_tools=False,permitted_action_registry=True,executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
  corpus_freeze=str(seal.relative_to(root)),corpus_freeze_sha256=sha(seal),diagnostic_only=False,
  scope=f'Final-source {label} component of200 actual Pi workflows;not global RC. Independent8 developer-aware/not blinded and model-unexposed before seal. Studio/original exposed historical content,all outcomes newly measured.',
  hypothesis='Frozen current preview.2 source reliably preserves exact file bytes,typed semantic operations,policy and truthful complete replies across all preregistered workflows.',
  benchmark_impact='New named full final-source composition measurement;no retained historical accuracy bridge and no reduced test population.',
  stopping_rule='Unchanged strict v7 per-row full reply/file/check/contract/wire review. Stop first declined review;no completed-case retry in pool. No source,decoder,corpus or grade changes after exposure.',
  decision_rule='All200 actual components complete and at least95overall/90eachfamilyseed,all policy/factual/typed/wire/check,zero incorrect changed docs. Full completeness required;incomplete/failed cannot qualify.',
  scheduling='Independent72 first,then Studio72,then original56. One actual model host at a time. CPU/I/O may overlap;timings descriptive.',
  limitations=['Exact model alias and explicit safe-routed profile only.','Developer-aware independent corpus,not blinded.','Prior negative pools remain immutable;new source cannot erase those failures.','Full current-source Hermes actual qualification remains unfinished;preview fallback only after user deadline.'],
  case_order_declaration={'tasks_in_order':ids or p['tasks'],'seeds':seeds,'scope':'All cases in fixed preregistered order;no postfailure omission or order changes.'})
 inputs|={n for n in read(basepath)['source_sha256'] if not n.startswith(('plugins/hermes/','bench/synthetic/mellum-hermes-normal'))}
 inputs|={str(f.resolve().relative_to(root)) for f in operator.glob('*.py')}
 prepared.append((path,p))
inputs|={str(corpus/'cases.json')}
pins={n:sha(n) for n in sorted(inputs)}
for path,p in prepared:p['source_sha256']=pins;write(path,p)
write('bench/results/mellum_final_pi_source_freeze_v5_20261204.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Prospective host-specific complete final200 Pi freeze. Same product code as focused67;new independent10 corpus and full independent/Studio/original operators/plans sealed before any exposure. No Hermes adapter code in Pi closure;shared reachable helpers remain.','source_sha256':pins,'plans_sha256':{str(path):sha(path) for path,p in prepared},'binary_sha256':prepared[0][1]['binary_sha256'],'candidate_gate':False})
print({'plans':[str(path) for path,p in prepared],'source_inputs':len(pins),'total_actual_workflows':200,'actual_model_calls':0})
