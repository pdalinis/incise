"""Freeze two exposed row-addition seeds before model outcomes."""
from pathlib import Path
import datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=read('bench/mellum_hermes_normal_v67_nested_task_20261204_plan.json');studio=read('bench/mellum_hermes_normal_v68_studio_20261204_plan.json')
name='mellum_hermes_normal_v69_named_row_20261204';plan.pop('operator_launch_erratum',None)
plan.update(name=name,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
 hypothesis='Complete labelled row insertion binds actual unique table columns,uses guarded table-add-row,and produces a fourth real table row with exact bytes and factual completion across seeds4/5.',
 benchmark_impact='Targeted Hermes named-row recovery followed by complete composition regression.2newbindings and2section-refusals across144existing turns. Positional-row section refusal additionally covered in deterministic tests. Pi138pins and B1 unchanged;retain Pi40 under explicit exact bridge only.',
 source_sha256={p:sha(p) for p in plan['source_sha256']},cases=[c for c in studio['cases'] if c['source_task_id']=='material-add'],
 results={s:'bench/results/'+name+'_'+s for s in ['cpu','live']},scope='Exposed named-row recovery2,seeds4/5,exact Mellum explicit Hermes safe-routed;not complete,fresh or RC.',
 control='Hermes68 passes12reviewed cases then section-appends a blank and orphan pipe line outside Materials. Actual final table readers retain3original rows. Incorrect changed document and false completion remain failed.',
 prior_attempt={'plan':'bench/mellum_hermes_normal_v68_studio_20261204_plan.json','reason':'Real incorrect document and false completion;new source named trial,not resumption or regrade.'},
 decision_rule='Both scripted and actual cases must match exact full-document oracle,including fourth actual Materials table row and preserved unrelated bytes. Actual structured table mutation,final-hash child check and factual review required. No completed-case retry or source tuning.',
 stopping_rule='CPU2 must pass and source/runtime/confinement admission must be committed before actual calls. Inspect complete replies,diffs and checks;stop first wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure. No tuning between seeds.',
 executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
 limitations=['Developer-known exposed failure and content;not independent or developer-blind.',
 'Bounded complete unquoted row grammar requires every inspected column exactly once;ordinary guarded tools handle unsupported requests.',
 'CPU/archive tests make zero model calls and do not prove model accuracy.',
 'Pi40 retained under exact138-input bridge only. Full original/fresh qualification,final packages,docs/site/CI and publication remain.',
 'Hermes68 and previous future protocols remain failed/historical. Independent5 has zero actual model calls and was not consulted for tuning.'])
assert len(plan['cases'])==2 and [c['seed'] for c in plan['cases']]==[4,5]
for field in ['source_sha256','host_sha256','fixture_sha256']:assert all(sha(p)==h for p,h in plan[field].items())
with (Path('bench')/(name+'_plan.json')).open('x') as f:json.dump(plan,f,indent=2);f.write('\n')
operator=Path('bench/results/mellum_hermes_normal_v69_operator_v1_20261204');operator.mkdir();prior=Path('bench/results/mellum_hermes_normal_v67_operator_v1_20261204')
for filename in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','admit.py']:
 s=(prior/filename).read_text().replace('v67_nested_task','v69_named_row').replace('v67_operator','v69_operator').replace('mellum-v67-review','mellum-v69-review').replace('Hermes67 nested-task-preservation','Hermes69 named-row-addition').replace('mellum_nested_task_preservation_v1_20261204','mellum_named_row_addition_v2_20261204')
 (operator/filename).write_text(s)
print(name)
