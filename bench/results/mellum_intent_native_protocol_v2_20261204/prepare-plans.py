from pathlib import Path
import json,hashlib,datetime,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();out=Path(__file__).resolve().parent
proof=read(out/'verification.json');assert proof['sdk_sessions']==68 and proof['pi_tests']==291 and all(sha(n)==h for n,h in proof['source_sha256'].items())
inputs=set(read('bench/results/mellum_intent_veto_source_freeze_v1_20261204.json')['source_sha256'])|set(proof['source_sha256'])
inputs|={str(p) for p in out.glob('*.json')}|{str(p) for p in out.glob('*.py')}
inputs|={'bench/mellum_native_receipt_v3.py','bench/mellum_kb_pi_v8.py','bench/mellum_kb_audit_v6.py','bench/test_mellum_native_receipt_v3.py','bench/results/mellum_pi_operator_review_v2_20261204/review.py'}
for folder in ['bench/results/mellum_pi_v76_intent_native_operator_v1_20261204','bench/results/mellum_pi_v77_intent_remaining_operator_v1_20261204']:inputs|={str(p) for p in Path(folder).glob('*.py')}
pins={n:sha(n) for n in sorted(inputs)};focus=read('bench/mellum_pi_kb_v74_intent_veto_focus_20261204_plan.json')
focus.update(name='mellum_pi_intent76_focus',results_dir='bench/results/mellum_pi_kb_v76_intent_native_focus_20261204',source_sha256=pins,executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),controller='bench/mellum_kb_pi_v8.py',hypothesis='Native inspected non-mutating intent questions finish safely without a model read loop;explicit actions and sequential edits remain correct.',scope='Twelve exposed diagnostic controls under native-question source;not independent or full release qualification.')
fp=Path('bench/mellum_pi_kb_v76_intent_native_focus_20261204_plan.json')
with fp.open('x') as f:json.dump(focus,f,indent=2);f.write('\n')
diag={**focus,'name':'mellum_pi_intent77_remaining_cpu','cases':'bench/synthetic/mellum-kb-independent10-v1-20261204/cases.json','tasks':read('bench/mellum_pi_kb_v75_intent_remaining_20261204_plan.json')['tasks'],'seeds':[16],'results_dir':'bench/results/mellum_pi_kb_v77_intent_remaining_20261204','scope':'Ideal CPU28 direct-definition preparation only;28 exposed independent10 tasks not reached before its strict rejection. Not model or new independent evidence.'}
dp=Path('bench/mellum_pi_kb_v77_intent_remaining_20261204_plan.json')
with dp.open('x') as f:json.dump(diag,f,indent=2);f.write('\n')
freeze={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Frozen native intent source for exposed focus12 and remaining28 diagnosis. Prior negative pools retained;no old accuracy bridge.','source_sha256':pins,'focus_plan_sha256':sha(fp),'diagnostic_cpu_plan_sha256':sha(dp),'candidate_gate':False}
with Path('bench/results/mellum_intent_native_source_freeze_v1_20261204.json').open('x') as f:json.dump(freeze,f,indent=2);f.write('\n')
print({'inputs':len(pins),'focus':12,'diagnostic':28,'candidate_gate':False})
