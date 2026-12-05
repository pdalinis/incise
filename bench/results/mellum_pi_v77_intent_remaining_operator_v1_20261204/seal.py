"""After complete CPU28, preregister all28 isolated grounded model diagnostics."""
from pathlib import Path
import datetime,hashlib,json,subprocess,sys
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2);stream.write('\n')
assert sys.argv[1:]==['0'],'Supply the actually collected CPU process exit.'
planpath=Path('bench/mellum_pi_kb_v77_intent_remaining_20261204_plan.json');p=read(planpath);cpupool=Path(p['results_dir'])
freeze=read('bench/results/mellum_intent_native_source_freeze_v1_20261204.json')
assert sha(planpath)==freeze['diagnostic_cpu_plan_sha256'] and all(sha(n)==h for n,h in p['source_sha256'].items())
assert sha(p['binary'])==p['binary_sha256']
lines=(cpupool/'cpu.jsonl').read_text().splitlines();rows=list(map(json.loads,lines))
assert len(rows)==28 and all(r['mechanical_pass'] for r in rows)
assert [(r['task_id'],r['seed']) for r in rows]==[(task,16) for task in p['tasks']]
terminal=read(cpupool/'cpu-review-terminal.json');assert terminal['stopped'] is None
cpu={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':p['scope'],
    'n':28,'mechanical_pass':28,'process_exit':0,'process_exit_source':'Actually collected operator tool terminal.',
    'actual_model_calls':0,'plan_sha256':sha(planpath),'cpu_sha256':sha(cpupool/'cpu.jsonl'),'candidate_gate':False}
cpupath=cpupool/'cpu-dispatch-verification.json';write(cpupath,cpu)
pool=Path('bench/results/mellum_pi_kb_diagnostic_v77_intent_remaining_20261204');pool.mkdir();(pool/'plans').mkdir();(pool/'cases').mkdir()
plans={};commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
for line,row in zip(lines,rows):
    task=row['task_id'];child=pool/'cases'/task;child.mkdir();q=json.loads(json.dumps(p))
    q.update(name='mellum_pi_remaining77_'+task,tasks=[task],results_dir=str(child),executor_commit=commit,entry_verification='bench/results/mellum_pi_kb_v76_intent_native_focus_20261204/verification.json',
        scope='One exposed grounded-source actual diagnostic. All positive/negative strict reviews retained;no qualification or fresh-content claim.',
        stopping_rule='Strict v7 child stops after a failed review. Separately preregistered parent may advance once to a different isolated case;never retry or upgrade a negative.',
        case_order_declaration={'tasks_in_order':[task],'seeds':[16]})
    childplan=pool/'plans'/(task+'.json');write(childplan,q);plans[str(childplan)]=sha(childplan)
    (child/'cpu.jsonl').write_text(line+'\n')
    write(child/'retained-cpu-slice.json',{'scope':'Exact one-case slice of same-source direct-definition CPU28;not a new execution or model/provider check.',
        'source_cpu_plan_sha256':sha(planpath),'source_cpu_sha256':sha(cpupool/'cpu.jsonl'),'slice_sha256':sha(child/'cpu.jsonl'),'candidate_gate':False})
scripted='bench/results/mellum_intent_native_protocol_v2_20261204/scripted-verification.json'
m={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'name':'mellum_pi_kb_diagnostic_v77_intent_remaining_20261204',
    'results_dir':str(pool),'diagnostic_only':True,'candidate_gate':False,'release_candidate_gate':False,
    'source_union_sha256':p['source_sha256'],'child_plans_sha256':plans,'runtime':p['runtime'],'source_commit':commit,
    'deadline_utc':'2026-12-05T12:55:47+00:00','planned_cases':28,'seed':16,'request_temperature':0.6,
    'cpu_preflight':str(cpupath),'cpu_preflight_sha256':sha(cpupath),
    'scripted_preflight':scripted,'scripted_preflight_sha256':sha(scripted),
    'scope':'Remaining28 exposed independent10 tasks at seed16 under frozen intent-veto source. No qualification/retry/freshness claim;all original failures retained.',
    'decision_rule':'Review all28 exact files/full replies/checks/wire controls and supplemental contracts. Only consider full composition qualification after appropriate recovery;never call this exposed single-seed diagnostic an RC.',
    'registry':'v7 permits existing action aliases and list_get;actual advertising is selected by real plugin. action_tools=false applies only to ideal CPU argument translation,not registry restriction.',
    'timing_scope':'Descriptive;all costs/failures retained. Actual model hosts serial,CPU/I/O work may overlap.'}
write('bench/mellum_pi_kb_diagnostic_v77_intent_remaining_20261204_plan.json',m)
print(json.dumps({'cpu_n':28,'cpu_pass':28,'isolated_actual_cases':len(plans),'actual_model_calls':0,'source_inputs':len(p['source_sha256'])}))
