"""Seal independent7 before model exposure; register both hosts at fixed source."""
from pathlib import Path
import ast,datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent
def write(p,d):
    with Path(p).open('x') as stream:json.dump(d,stream,indent=2);stream.write('\n')
decl=read(out/'declaration.json');assert all(sha(p)==h for p,h in decl['source_sha256'].items())
corpus=Path('bench/synthetic/mellum-kb-independent7-v1-20261204')
mirror=Path('bench/synthetic/mellum-hermes-normal-independent7-v1-20261204')
tasks=read(corpus/'cases.json')['cases'];assert len(tasks)==36
oracle=read(out/'oracle-verification.json');assert oracle['cases']==oracle['pass']==36 and oracle['receipts']==155
oldtasks=read('bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json')['cases']
assert not {c['instruction'] for c in tasks}&{c['instruction'] for c in oldtasks}
files=[p for folder in [corpus,mirror,out] for p in folder.iterdir() if p.is_file() and p.name!='seal-and-preregister.py']
seal=out/'corpus-freeze.json'
write(seal,{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'New kitchen content and complete new request wording,36workflows7families,seeds10/11. Product frozen before authoring;developer-aware/not blinded. No model calls before seal. Exact bytes independently reproduced by measured CLI.','cases':36,'families':7,'intended_seeds':[10,11],'requested_atomic_mutations_per_seed':35,'instructions_identical_to_Studio':0,'authoring_receipts':88,'actual_cli_oracle_receipts':155,'cli_oracle_cases_pass':36,'host_documents_byte_identical':True,'manual_review':'Inspected all four documents and36instructions/operations. Setext root,Meal/Portions/Cook/Fridge shelf aligned table with escaped label,nested ordered checkbox tasks starting1andplain ordered list starting10,distinct scoped tables,duplicate heading and nested metadata. New wordings beyond noun substitution;developer-aware. No product tuning for these requests.','current_execution_source_union_still_matches':len(decl['source_sha256']),'files_sha256':{str(p.resolve().relative_to(Path.cwd())):sha(p) for p in files},'actual_independent7_model_calls':0,'candidate_gate':False})
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
bridge='bench/results/mellum_nested_checkbox_state_v1_20261204/retained-pi-verification.json'
focus='bench/results/mellum_nested_state_focused_pair_v1_20261204.json'
assert read(bridge)['candidate_gate'] and read(focus)['candidate_gate']
pins={str(p.resolve().relative_to(Path.cwd())):sha(p) for p in files+[seal]}
pi=read('bench/mellum_pi_kb_v50_nested_state_20261204_plan.json')
piname='mellum_pi_kb_independent7_v51_20261204';pipath=Path('bench')/(piname+'_plan.json')
pi.update(name=piname,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),cases=str(corpus/'cases.json'),tasks=[c['id'] for c in tasks],seeds=[10,11],results_dir='bench/results/'+piname,entry_verification=bridge,executor_commit=commit,
    source_sha256={**{p:sha(p) for p in pi['source_sha256']},**pins},corpus_freeze=str(seal.relative_to(Path.cwd())),corpus_freeze_sha256=sha(seal),
    hypothesis='New kitchen edits and read/policy requests succeed across36workflows and seeds10/11 at the frozen verified parent-state source,with exact documents and factual replies.',
    scope='Independent7 Pi72 qualification component,developer-aware but model-unexposed before registration. Pi Studio72/original56 retained only through explicit historical source no-effect bridge. Not global RC alone.',
    benchmark_impact='New named independent population at frozen final source;failed independent5/6 andguard-only49remain failed/exposed. New content,wording,formatting and seeds;unchanged hosts,decoding,strict auditors and correctness gates.',
    prior_unused_protocol={'plan':'bench/mellum_pi_kb_independent6_v48_20261204_plan.json','reason':'Actually failed seventh case;guard-onlyPi49 then capped unchanged. All failures retained,not resumed/regraded. Paired parent-state recovery passed before new corpus seal.'},
    source_epoch_declaration=decl['scope'],
    case_order_declaration={'scope':'All36 newly authored tasks in fixed authoring order for eachseed10/11,registered before any outcomes.','tasks_in_order':[c['id'] for c in tasks]},
    limitations=['Developer-aware,not developer-blind. Corpus model-unexposed before registration.','All earlier independent failures retained;new population cannot erase them.','Exact Mellum alias and explicit safe-routed only.','Pi still needs final aggregate/packages/source-version bridge/docs/site/platform CI;Hermes may be preview only after authorized deadline.'],
    decision_rule='Complete all72 workflows with exact whole-file outcomes,structured and typed contracts,factual full-reply review and actual final-hash checks. Require allpolicy correct,zeroincorrectchanged,atleast95overalland90eachfamily/seed under unchanged auditors. First-real-failure stop means incomplete or failing cohort cannot qualify;no completed-case retries.',
    stopping_rule='Full scripted72 and current retained Pi128 bridge plus paired parent-state recovery before actual72. Review every complete reply/document/check;stop first wrong/missing edit,factual/policy/runtime/cap/wire/check failure. No source/decoding tuning between hosts/seeds.',
    scheduling='Pi51 actual before Hermes actual. One actual host at a time;CPU/I/O may overlap and timings descriptive.')
write(pipath,pi)
h=read('bench/mellum_hermes_normal_v77_studio_20261204_plan.json')
hname='mellum_hermes_normal_independent7_v79_20261204';hpath=Path('bench')/(hname+'_plan.json')
target=Path('bench/results/mellum_declared_ambiguity_v26_20261204/ambiguity-targets.json')
hcases=[]
for seed in [10,11]:
    for c in tasks:
        file=Path(c['fixture']).name
        hcases.append({'id':f"{c['id']}--s{seed}",'source_task_id':c['id'],'seed':seed,'family':c['family'],'turns':[{'prompt':f"In `{file}`: {c['instruction']}",'inspect':file,'operations':[{'file':file,'op':o['operation'],'args':o['arguments']} for o in c['expected_operations']],'expected_sha256':c['expected_sha256'],'expect':c['expect'],'cpu_foreign_tools':['read_file','terminal']}]})
h.update(name=hname,at=pi['at'],fixture_root=str(mirror),configuration=str(mirror/'configuration.json'),documents=['AGENTS.md','kitchen.md','idea.md','pantry.md','oven.md'],cases=hcases,results={s:'bench/results/'+hname+'_'+s for s in ['cpu','live']},source_sha256={**{p:sha(p) for p in h['source_sha256']},**pins},fixture_sha256={str(p):sha(p) for p in mirror.iterdir()},entry_verifications=['bench/results/mellum_hermes_original_entry_v2_20261204.json'],ambiguity_targets=str(target),executor_commit=commit,scope='Independent7 Hermes72 at same frozen source as Pi51,new kitchen/pantry corpus sealed before either host model exposure;not developer-blind. Requires complete Studio and original Hermes entry.',hypothesis=pi['hypothesis'],benchmark_impact=pi['benchmark_impact'],source_epoch_declaration=decl['scope'],corpus_freeze=pi['corpus_freeze'],corpus_freeze_sha256=sha(seal),prior_attempt={'plan':'bench/mellum_pi_kb_independent6_v48_20261204_plan.json','reason':'Known global independent5/6 exposures and failures;new complete population after frozen repair.'},limitations=pi['limitations'],case_order_declaration=pi['case_order_declaration'],retained_pi_bridge=bridge)
write(hpath,h)
target.parent.mkdir();write(target,{'plan':str(hpath),'plan_sha256':sha(hpath),'scope':'Pre-exposure ambiguity targets for new kitchen/pantry corpus;actual paths/hash required by unchangedv9.','targets':[{'case_id':f'ambiguous-record--s{seed}','turn':1,'target':{'file':'kitchen.md','heading':'Record','input_sha256':sha(corpus/'kitchen.md'),'candidate_paths':['Kitchen notebook > Batch cooking > Lentil stew > Record','Kitchen notebook > Recipe index > Record']}} for seed in [10,11]]})
union={**pi['source_sha256'],**h['source_sha256']}
assert all(sha(p)==v for p,v in union.items())
freeze='mellum_independent7_qualification_freeze_v1_20261204.json'
write(Path('bench/results')/freeze,{'at':pi['at'],'scope':'Independent7 paired frozen source. No product tuning after seal. Admission gates separate;not accuracy proof.','source_commit':commit,'plans_sha256':{str(pipath):sha(pipath),str(hpath):sha(hpath)},'source_union_sha256':union,'binary_sha256':sha(pi['binary'])})
pop=Path('bench/results/mellum_pi_v51_operator_v1_20261204');pop.mkdir()
for path in Path('bench/results/mellum_pi_v48_operator_v1_20261204').glob('*.py'):
    s=path.read_text().replace('mellum_pi_kb_independent6_v48_20261204',piname).replace('mellum_pi_v48_operator','mellum_pi_v51_operator').replace('pi48-independent6','pi51-independent7').replace('independent6','independent7').replace('library','kitchen').replace('[8,9]','[10,11]')
    ast.parse(s);(pop/path.name).write_text(s)
hop=Path('bench/results/mellum_hermes_normal_v79_operator_v1_20261204');hop.mkdir()
for filename in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','cpu-proof.py','admit.py']:
    s=(Path('bench/results/mellum_hermes_normal_v74_operator_v1_20261204')/filename).read_text().replace('independent6_v74','independent7_v79').replace('v74_operator','v79_operator').replace('Hermes74','Hermes79').replace('mellum-v74-review','mellum-v79-review').replace('mellum_independent6_qualification_freeze_v1_20261204.json',freeze).replace('Independent6 library','Independent7 kitchen').replace('independent6 library','independent7 kitchen')
    ast.parse(s);(hop/filename).write_text(s)
print(json.dumps({'sealed_tasks':36,'seeds':[10,11],'source_union':len(union),'pi':str(pipath),'hermes':str(hpath),'actual_model_calls':0}))
