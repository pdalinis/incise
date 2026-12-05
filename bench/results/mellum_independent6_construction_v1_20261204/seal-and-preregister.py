"""Seal independent6 before model exposure; register both hosts at fixed source."""
from pathlib import Path
import ast,datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent
def write(p,d):
    with Path(p).open('x') as stream:json.dump(d,stream,indent=2);stream.write('\n')
decl=read(out/'declaration.json');assert all(sha(p)==h for p,h in decl['source_sha256'].items())
corpus=Path('bench/synthetic/mellum-kb-independent6-v1-20261204')
mirror=Path('bench/synthetic/mellum-hermes-normal-independent6-v1-20261204')
tasks=read(corpus/'cases.json')['cases'];assert len(tasks)==36
oracle=read(out/'oracle-verification.json');assert oracle['cases']==oracle['pass']==36 and oracle['receipts']==155
oldtasks=read('bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json')['cases']
assert not {c['instruction'] for c in tasks}&{c['instruction'] for c in oldtasks}
files=[p for folder in [corpus,mirror,out] for p in folder.iterdir() if p.is_file() and p.name!='seal-and-preregister.py']
seal=out/'corpus-freeze.json'
write(seal,{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'New library content and complete new request wording,36workflows7families,seeds8/9. Product frozen before authoring;developer-aware/not blinded. No model calls before seal. Exact bytes independently reproduced by measured CLI.','cases':36,'families':7,'intended_seeds':[8,9],'requested_atomic_mutations_per_seed':35,'instructions_identical_to_Studio':0,'authoring_receipts':88,'actual_cli_oracle_receipts':155,'cli_oracle_cases_pass':36,'host_documents_byte_identical':True,'manual_review':'Inspected all four documents and36instructions/operations. Aligned table with Title/Shelf/Borrower/Copies and literal escaped title,star tasks,mixed checked states,3/4/5ordered items,distinct scope/duplicate heading and nested typed metadata. New wordings beyond noun substitution;no product tuning for these requests.','current_execution_source_union_still_matches':len(decl['source_sha256']),'files_sha256':{str(p.resolve().relative_to(Path.cwd())):sha(p) for p in files},'actual_independent6_model_calls':0,'candidate_gate':False})
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
bridge='bench/results/mellum_entry_cell_binding_v1_20261204/retained-pi-verification.json'
focus='bench/results/mellum_entry_cell_focused_pair_v1_20261204.json'
assert read(bridge)['candidate_gate'] and read(focus)['candidate_gate']
pins={str(p.resolve().relative_to(Path.cwd())):sha(p) for p in files+[seal]}
pi=read('bench/mellum_pi_kb_independent5_v46_20261204_plan.json')
piname='mellum_pi_kb_independent6_v48_20261204';pipath=Path('bench')/(piname+'_plan.json')
pi.update(name=piname,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),cases=str(corpus/'cases.json'),tasks=[c['id'] for c in tasks],seeds=[8,9],results_dir='bench/results/'+piname,entry_verification=bridge,executor_commit=commit,
    source_sha256={**{p:sha(p) for p in pi['source_sha256']},**pins},corpus_freeze=str(seal.relative_to(Path.cwd())),corpus_freeze_sha256=sha(seal),
    hypothesis='New library edits and read/policy requests succeed across36workflows and seeds8/9 at the frozen paired entry-cell source,with exact documents and factual replies.',
    scope='Independent6 Pi72 qualification component,developer-aware but model-unexposed before registration. Pi Studio72/original56 retained only through explicit historical source no-effect bridge. Not global RC alone.',
    benchmark_impact='New named independent population at frozen final source;failed independent5 remains failed/exposed. New content,wording,formatting and seeds;unchanged hosts,decoding,strict auditors and correctness gates.',
    prior_unused_protocol={'plan':'bench/mellum_pi_kb_independent5_v46_20261204_plan.json','reason':'Actually failed third case;not reused,regraded or resumed. Focused repair passed both hosts before new corpus authoring.'},
    source_epoch_declaration=decl['scope'],
    case_order_declaration={'scope':'All36 newly authored tasks in fixed authoring order for eachseed8/9,registered before any outcomes.','tasks_in_order':[c['id'] for c in tasks]},
    limitations=['Developer-aware,not developer-blind. Corpus model-unexposed before registration.','All earlier independent failures retained;new population cannot erase them.','Exact Mellum alias and explicit safe-routed only.','Pi still needs final aggregate/packages/source-version bridge/docs/site/platform CI;Hermes may be preview only after authorized deadline.'],
    scheduling='Pi48 actual before Hermes actual. One actual host at a time;CPU/I/O may overlap and timings descriptive.')
write(pipath,pi)
h=read('bench/mellum_hermes_normal_v72_studio_20261204_plan.json')
hname='mellum_hermes_normal_independent6_v74_20261204';hpath=Path('bench')/(hname+'_plan.json')
target=Path('bench/results/mellum_declared_ambiguity_v24_20261204/ambiguity-targets.json')
hcases=[]
for seed in [8,9]:
    for c in tasks:
        file=Path(c['fixture']).name
        hcases.append({'id':f"{c['id']}--s{seed}",'source_task_id':c['id'],'seed':seed,'family':c['family'],'turns':[{'prompt':f"In `{file}`: {c['instruction']}",'inspect':file,'operations':[{'file':file,'op':o['operation'],'args':o['arguments']} for o in c['expected_operations']],'expected_sha256':c['expected_sha256'],'expect':c['expect'],'cpu_foreign_tools':['read_file','terminal']}]})
h.update(name=hname,at=pi['at'],fixture_root=str(mirror),configuration=str(mirror/'configuration.json'),documents=['AGENTS.md','library.md','clipping.md','cupboard.md','catalogue.md'],cases=hcases,results={s:'bench/results/'+hname+'_'+s for s in ['cpu','live']},source_sha256={**{p:sha(p) for p in h['source_sha256']},**pins},fixture_sha256={str(p):sha(p) for p in mirror.iterdir()},entry_verifications=['bench/results/mellum_hermes_original_entry_v1_20261204.json'],ambiguity_targets=str(target),executor_commit=commit,scope='Independent6 Hermes72 at same frozen source as Pi48,new library corpus sealed before either host model exposure;not developer-blind. Requires complete Studio and original Hermes entry.',hypothesis=pi['hypothesis'],benchmark_impact=pi['benchmark_impact'],source_epoch_declaration=decl['scope'],corpus_freeze=pi['corpus_freeze'],corpus_freeze_sha256=sha(seal),prior_attempt={'plan':'bench/mellum_pi_kb_independent5_v46_20261204_plan.json','reason':'Known global independent5 exposure and failure;new complete population after frozen repair.'},limitations=pi['limitations'],case_order_declaration=pi['case_order_declaration'],retained_pi_bridge=bridge)
write(hpath,h)
target.parent.mkdir();write(target,{'plan':str(hpath),'plan_sha256':sha(hpath),'scope':'Pre-exposure ambiguity targets for new library corpus;actual paths/hash required by unchangedv9.','targets':[{'case_id':f'ambiguous-excerpt--s{seed}','turn':1,'target':{'file':'library.md','heading':'Excerpt','input_sha256':sha(corpus/'library.md'),'candidate_paths':['Home library > Reading projects > Coastal botany > Excerpt','Home library > Archive > Excerpt']}} for seed in [8,9]]})
union={**pi['source_sha256'],**h['source_sha256']}
assert all(sha(p)==v for p,v in union.items())
freeze='mellum_independent6_qualification_freeze_v1_20261204.json'
write(Path('bench/results')/freeze,{'at':pi['at'],'scope':'Independent6 paired frozen source. No product tuning after seal. Admission gates separate;not accuracy proof.','source_commit':commit,'plans_sha256':{str(pipath):sha(pipath),str(hpath):sha(hpath)},'source_union_sha256':union,'binary_sha256':sha(pi['binary'])})
pop=Path('bench/results/mellum_pi_v48_operator_v1_20261204');pop.mkdir()
for path in Path('bench/results/mellum_pi_v46_operator_v1_20261204').glob('*.py'):
    s=path.read_text().replace('mellum_pi_kb_independent5_v46_20261204',piname).replace('mellum_pi_v46_operator','mellum_pi_v48_operator').replace('pi46-independent5','pi48-independent6').replace('independent5','independent6').replace('field-notebook','library').replace('mellum_pi_fallback_freeze_v1_20261204.json',freeze).replace('[6,7]','[8,9]')
    ast.parse(s);(pop/path.name).write_text(s)
hop=Path('bench/results/mellum_hermes_normal_v74_operator_v1_20261204');hop.mkdir()
for filename in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','cpu-proof.py','admit.py']:
    s=(Path('bench/results/mellum_hermes_normal_v72_operator_v1_20261204')/filename).read_text().replace('v72_studio','independent6_v74').replace('v72_operator','v74_operator').replace('Hermes72','Hermes74').replace('mellum-v72-review','mellum-v74-review').replace('mellum_studio_regression_freeze_v15_20261204.json',freeze).replace('Exposed Studio','Independent6 library').replace('exposed Studio','independent6 library')
    ast.parse(s);(hop/filename).write_text(s)
print(json.dumps({'sealed_tasks':36,'seeds':[8,9],'source_union':len(union),'pi':str(pipath),'hermes':str(hpath),'actual_model_calls':0}))
