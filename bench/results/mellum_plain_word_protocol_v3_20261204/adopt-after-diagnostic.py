"""Adopt only the privately verified guard fix after complete same-source diagnosis audit."""
from pathlib import Path
import json,hashlib,shutil,datetime,subprocess
out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
diag=read('bench/results/mellum_pi_kb_diagnostic_v78_remaining_20261204/verification.json');assert diag['completed']==28 and diag['actual_parent_exit']==0 and diag['candidate_gate'] is False
m=read('bench/mellum_pi_kb_diagnostic_v78_remaining_20261204_plan.json');assert all(sha(n)==h for n,h in m['source_union_sha256'].items())
proof=read(out/'verification.json');assert proof['pi_tests']==292 and proof['sdk_sessions']==69 and proof['typecheck'] and proof['actual_model_calls']==0
private=Path(read(out/'preparation-v2.json')['private_root']);assert all(sha(private/n)==h for n,h in proof['source_sha256'].items())
changes={n:{'before':sha(n),'after':h} for n,h in proof['source_sha256'].items() if sha(n)!=h};assert set(changes)=={'plugins/pi/extension/mellum-arguments.ts','plugins/pi/test/mellum-intent-veto.test.ts'}
for n in changes:shutil.copyfile(private/n,n)
assert all(sha(n)==h for n,h in proof['source_sha256'].items())
record={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Root adopts only privately tested plain-item guard correction after full diagnostic78 audit. All old negative rows immutable. Reopen,level scope,partial completion and factual failures remain unresolved;all200 final-source qualification and final archive/CI required.','changes':changes,'pi_tests':292,'sdk_sessions':69,'actual_model_calls_at_new_source':0,'candidate_gate':False}
with (out/'root-adoption.json').open('x') as f:json.dump(record,f,indent=2);f.write('\n')
inputs=set(m['source_union_sha256'])|set(proof['source_sha256'])|{str(p) for p in out.glob('*.py')}|{str(p) for p in out.glob('*.json')}|{str(p) for p in Path('bench/results/mellum_pi_v79_plain_word_operator_v1_20261204').glob('*.py')}
pins={n:sha(n) for n in sorted(inputs)};p=read('bench/mellum_pi_kb_v76_intent_native_focus_20261204_plan.json');p.update(name='mellum_pi_plain_word79',tasks=['queue-insert'],seeds=[16],cases='bench/synthetic/mellum-kb-independent10-v1-20261204/cases.json',results_dir='bench/results/mellum_pi_kb_v79_plain_word_focus_20261204',source_sha256=pins,entry_verification=None,executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),scope='One exposed actual plain-word guard regression after source repair. Old failed row unchanged;this is not fresh/general/full qualification.',case_order_declaration={'tasks_in_order':['queue-insert'],'seeds':[16]})
with Path('bench/mellum_pi_kb_v79_plain_word_focus_20261204_plan.json').open('x') as f:json.dump(p,f,indent=2);f.write('\n')
print({'adopted':list(changes),'source_inputs':len(pins),'candidate_gate':False})
