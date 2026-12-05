"""Register isolated diagnostic coverage after independent7 qualification stopped."""
from pathlib import Path
import datetime,hashlib,json,subprocess
out=Path(__file__).resolve().parent;root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text())
def write(p,d):
    with Path(p).open('x') as stream:json.dump(d,stream,indent=2);stream.write('\n')
priorpath=Path('bench/mellum_pi_kb_independent7_v51_20261204_plan.json');prior=read(priorpath)
stopped=read(Path(prior['results_dir'])/'stopped-closeout.json');assert stopped['failed_case']=='meal-new--s10' and stopped['recorded']==1
pool=Path('bench/results/mellum_pi_kb_diagnostic_v52_remaining_20261204');pool.mkdir();(pool/'plans').mkdir();(pool/'cases').mkdir()
freeze=read('bench/results/mellum_independent7_qualification_freeze_v1_20261204.json')
sources={**freeze['source_union_sha256'],**{str(p.relative_to(root)):sha(p) for p in out.glob('*.py')}}
assert all(sha(p)==h for p,h in sources.items())
cpu=Path(prior['results_dir'])/'cpu.jsonl';lines=cpu.read_text().splitlines();bytask={json.loads(s)['task_id']:s for s in lines if json.loads(s)['seed']==10}
plans={};commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
for task in prior['tasks'][1:]:
    p=json.loads(json.dumps(prior));casepool=pool/'cases'/task;casepool.mkdir()
    p.update(name='mellum_pi_diagnostic52_'+task,tasks=[task],seeds=[10],results_dir=str(casepool),entry_verification=None,
        diagnostic_only=True,candidate_gate=False,scope='One isolated exposed independent7 diagnostic. Strict child stops on failure;separate parent records negatives and advances coverage. Never full/fresh/qualification.',
        hypothesis='Characterize unchanged-source errors across every remaining task before batch repairs.',
        benchmark_impact='Diagnostic scheduling only;model-facing source,worker,SDK,prompts,fixtures,decoding,seed10,turncaps and strict review unchanged. New private parent advances after each isolated positive/negative result without regrading or repeating it.',
        source_sha256={**prior['source_sha256'],**{str(p.relative_to(root)):sha(p) for p in out.glob('*.py')}},executor_commit=commit,
        decision_rule='Record one real outcome and strict full reply/document/check review. Not a release metric or pass gate. Parent may continue to another separately copied case after a recorded model failure;negative remains negative.',
        stopping_rule='Strict child stops on its first failed review. Parent stops on unexpected missing row,unreviewed result,source/runtime drift or deadline;otherwise records result and advances once to next registered case.',
        case_order_declaration={'tasks_in_order':[task],'seeds':[10]},
        limitations=['Globally exposed independent7 content;not fresh,blinded,paired,complete qualification or release evidence.','meal-new already failed and is excluded;no completed-case retries.','No product/decoding/source tuning until this coverage sweep finishes.','All original release correctness gates unchanged.'])
    path=pool/'plans'/(task+'.json');write(path,p);plans[str(path)]=sha(path)
    (casepool/'cpu.jsonl').write_text(bytask[task]+'\n')
    assert json.loads(bytask[task])['mechanical_pass']
    write(casepool/'retained-cpu-slice.json',{'scope':'Exact already executed Pi51 CPU row for the same task,seed10,model-visible source and oracle. Not a new CPU execution or model call.','source_plan':str(priorpath),'source_plan_sha256':sha(priorpath),'original_cpu_sha256':sha(cpu),'slice_sha256':sha(casepool/'cpu.jsonl'),'new_control_scripts_only':sorted(str(p.relative_to(root)) for p in out.glob('*.py')),'candidate_gate':False})
assert len(plans)==35
manifest={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'name':'mellum_pi_kb_diagnostic_v52_remaining_20261204','diagnostic_only':True,'candidate_gate':False,'release_candidate_gate':False,'results_dir':str(pool),'source_union_sha256':sources,'child_plans_sha256':plans,'runtime':prior['runtime'],'prior_failed_qualification':str(priorpath),'failed_qualification_closeout_sha256':sha(Path(prior['results_dir'])/'stopped-closeout.json'),'seed':10,'planned_cases':35,'excluded_completed_task':'meal-new','source_commit':commit,'deadline_utc':'2026-12-05T12:55:47+00:00','scope':'Separate exposed diagnostic sweep,not continuation of failed qualification. Every child independently preserves strict source/wire/whole-file/check/factual review and stops on failure. Parent records all negatives and continues to a different task,onecaseonce. No new product changes until complete coverage;all beta quality gates unchanged.','retained_cpu_slice_scope':'Reuse exact prior ideal CPU rows;not newly executed or model-accuracy evidence.','hypothesis':'Find multiple error classes under unchanged source before coherent batch repair,then require new independently sealed content.','timing_scope':'Descriptive only;two Hermes scripted preflights/CPU and operator I/O may overlap. Actual model hosts serial.'}
write('bench/mellum_pi_kb_diagnostic_v52_remaining_20261204_plan.json',manifest)
print(json.dumps({'planned':35,'source_union':len(sources),'actual_model_calls':0,'diagnostic_only':True,'candidate_gate':False}))
