"""Select the predeclared warm negatives and fixed controls after the full warm sweep."""
from pathlib import Path
import datetime,hashlib,json,subprocess
out=Path(__file__).resolve().parent;root=Path.cwd();read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
    with Path(p).open('x') as stream:json.dump(d,stream,indent=2);stream.write('\n')
declpath=Path('bench/results/mellum_cold_sampling_diagnostic_protocol_v1_20261204/declaration.json');decl=read(declpath)
correctionpath=Path('bench/results/mellum_cold_sampling_diagnostic_protocol_v1_20261204/pre-exposure-registry-correction-v2.json');correction=read(correctionpath)
registry_path=Path('bench/results/mellum_registry_composition_replay_v1_20261204/verification.json');registry=read(registry_path);assert registry['changed_cases']==['recipe-child']
corrected_warm=Path('bench/results/mellum_pi_kb_v54_registry_control_20261204');assert (corrected_warm/'closeout.json').exists()
assert read(corrected_warm/'closeout.json')['recorded']==1
warm=Path('bench/results/mellum_pi_kb_diagnostic_v52_remaining_20261204');closeout=read(warm/'closeout.json')
assert closeout['planned']==closeout['recorded']==35 and closeout['stopped'] is None
assert all(sha(p)==h for p,h in decl['source_sha256'].items())
warmoutcomes=list(map(json.loads,(warm/'outcomes.jsonl').read_text().splitlines()))
selected={r['task_id'] for r in warmoutcomes if not r['strict_review_pass']}|set(decl['fixed_controls'])|{'meal-new'}
priorpath=Path('bench/mellum_pi_kb_independent7_v51_20261204_plan.json');prior=read(priorpath)
tasks=[task for task in prior['tasks'] if task in selected];assert len(tasks)==len(selected)
pool=Path('bench/results/mellum_pi_kb_diagnostic_v53_cold_20261204');pool.mkdir();(pool/'plans').mkdir();(pool/'cases').mkdir()
scripts={str(p.relative_to(root)):sha(p) for p in out.glob('*.py')}
sources={**decl['source_sha256'],**scripts,str(declpath):sha(declpath),str(correctionpath):sha(correctionpath),str(registry_path):sha(registry_path)}
assert all(sha(p)==h for p,h in sources.items())
cpu=Path(prior['results_dir'])/'cpu.jsonl';lines=cpu.read_text().splitlines();bytask={json.loads(s)['task_id']:s for s in lines if json.loads(s)['seed']==10}
plans={};pairs=[];commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
for task in tasks:
    p=json.loads(json.dumps(prior));casepool=pool/'cases'/task;casepool.mkdir()
    p['model_definition']['samplingParams']['temperature']=0.0;p['sampling']['temperature']=0.0
    p.update(name='mellum_pi_cold53_'+task,tasks=[task],seeds=[10],results_dir=str(casepool),entry_verification=None,action_tools=True,
        diagnostic_only=True,candidate_gate=False,scope='One exposed cold-sampling diagnostic;temperature0versuspairedwarm0.6. No qualification or source tuning.',
        hypothesis=decl['hypothesis'],benchmark_impact='Only actual request temperature changes among model-visible execution controls. Same source/SDK/model/checkpoint/fixtures/instructions/seed/turncaps. Strict positive/negative reviews unchanged;not a qualified release run.',
        source_sha256={**prior['source_sha256'],**scripts,str(declpath):sha(declpath)},executor_commit=commit,
        decision_rule=decl['decision_rule'],stopping_rule='Strict child stops on first failed review;diagnostic parent preserves negative and may advance once to another case. Stopunexpectedruntime/source drift,missingrow or userdeadline. No completed cold-case retry.',
        case_order_declaration={'tasks_in_order':[task],'seeds':[10]},limitations=['Exposed selected cases,not unbiased or full/fresh qualification.','All original warm failures retained;paired treatment is not a repair retry or regrade.','Choosing cold for a release requires new complete Pi/Hermes model regressions and independent8.'])
    for key in ['profile','runtime','cases','worker','pi_sdk','max_turns','binary','binary_sha256']:
        assert p[key]==prior[key],key
    before=json.loads(json.dumps(prior['model_definition']));before['samplingParams']['temperature']=0.0;assert p['model_definition']==before
    before=dict(prior['sampling']);before['temperature']=0.0;assert p['sampling']==before
    path=pool/'plans'/(task+'.json');write(path,p);plans[str(path)]=sha(path)
    (casepool/'cpu.jsonl').write_text(bytask[task]+'\n')
    write(casepool/'retained-cpu-slice.json',{'scope':'Exact prior ideal CPU row retained for same action/SDK/source/oracle. Ideal provider is never called,so changing sampling has no mechanical effect. Not a new CPU execution,wire verification or actual model call. Cold actual payload is separately checked by unchanged strict reviewer.','source_plan':str(priorpath),'source_plan_sha256':sha(priorpath),'original_cpu_sha256':sha(cpu),'slice_sha256':sha(casepool/'cpu.jsonl'),'candidate_gate':False})
    warmcase=corrected_warm if task in registry['changed_cases'] else Path(prior['results_dir']) if task=='meal-new' else warm/'cases'/task
    pairs.append({'task_id':task,'seed':10,'warm_pool':str(warmcase),'warm_raw_sha256':sha(warmcase/'raw.jsonl'),'warm_review_sha256':sha(warmcase/f'review-{task}--s10.json'),'cold_plan':str(path),'cold_plan_sha256':sha(path),'fixed_control':task in decl['fixed_controls'],'corrected_registry_warm_control':task in registry['changed_cases']})
manifest={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'name':'mellum_pi_kb_diagnostic_v53_cold_20261204','diagnostic_only':True,'candidate_gate':False,'release_candidate_gate':False,'results_dir':str(pool),'source_union_sha256':sources,'child_plans_sha256':plans,'runtime':prior['runtime'],'source_commit':commit,'deadline_utc':'2026-12-05T12:55:47+00:00','seed':10,'request_temperature':0.0,'warm_temperature':0.6,'planned_cases':len(tasks),'ordinary_action_aliases_permitted':True,'registry_correction':str(correctionpath),'registry_correction_sha256':sha(correctionpath),'registry_equivalence_proof_sha256':sha(registry_path),'corrected_warm_control_closeout_sha256':sha(corrected_warm/'closeout.json'),'selection_declaration':str(declpath),'selection_declaration_sha256':sha(declpath),'scope':decl['scope'],'hypothesis':decl['hypothesis'],'decision_rule':decl['decision_rule'],'pairs':pairs,'all_other_model_controls_unchanged':True,'timing_scope':'Descriptive only;CPU and I/O may overlap,actual model hosts serial.'}
write('bench/mellum_pi_kb_diagnostic_v53_cold_20261204_plan.json',manifest)
print(json.dumps({'selected':len(tasks),'tasks':tasks,'source_union':len(sources),'temperature':0.0,'actual_cold_model_calls':0,'candidate_gate':False}))
