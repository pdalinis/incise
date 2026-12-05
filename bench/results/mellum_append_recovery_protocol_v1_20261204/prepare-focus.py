from pathlib import Path
import json,hashlib,subprocess,datetime
root=Path.cwd();read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
focus=Path('bench/results/mellum_pi_v67_append_recovery_operator_v1_20261204');focus.mkdir()
for file in ['inspect-row.py','assess.py','admit.py','wait-inspect.py','closeout.py']:
 s=(Path('bench/results/mellum_pi_v63_plain_list_operator_v1_20261204')/file).read_text().replace('mellum_pi_kb_v63_plain_list_focus_20261204','mellum_pi_kb_v67_append_recovery_focus_20261204').replace('incise-final63-','incise-final67-').replace('mellum_plain_list_source_freeze_v1_20261204','mellum_append_recovery_source_freeze_v1_20261204')
 s=s.replace('mellum_pi_v63_plain_list_operator_v1_20261204','mellum_pi_v67_append_recovery_operator_v1_20261204')
 s=s.replace('expected==12','expected==26').replace('len(rows)==12','len(rows)==26').replace('Focused twelve actual entry','Focused twenty-six actual entry').replace('CPU12','CPU26').replace('Completed twelve exposed','Completed twenty-six exposed').replace('All12 actual','All26 actual')
 (focus/file).write_text(s)
merged=Path('bench/synthetic/mellum-kb-focused-v67-20261204');merged.mkdir()
cases=read('bench/synthetic/mellum-kb-focused-v63-20261204/cases.json')['cases'];byid={c['id']:c for c in cases}
original=byid['two-paragraphs'];extra={**original,'id':'fallback-paragraph-pair','instruction':'Put a separate paragraph reading "Crate packed." at the end of Supply run. Then put a separate paragraph reading "Links checked." at the end of Observation index.'}
# Expected operation/hash and original immutable fixture retained; new exposed instruction only.
cases.append(extra)
with (merged/'cases.json').open('x') as f:json.dump({'scope':'Developer-aware exposed focused diagnostics. Not a fresh corpus,independence or generic accuracy claim. Existing case objects and fixtures unchanged; one separately named paraphrase retains its original oracle.','cases':cases},f,indent=2);f.write('\n')
proof=read('bench/results/mellum_append_recovery_sdk_v2_20261204/verification.json');assert proof['pi_tests']==284 and proof['sdk_sessions']==61 and proof['typecheck'] and all(sha(p)==h for p,h in proof['source_sha256'].items())
inputs=set(read('bench/results/mellum_plain_list_source_freeze_v1_20261204.json')['source_sha256'])|set(proof['source_sha256'])|{str(merged/'cases.json')}
inputs|={str(p) for p in focus.glob('*.py')}
inputs|={str(p) for p in Path('bench/results/mellum_append_recovery_protocol_v1_20261204').glob('*.json')}
inputs|={'bench/results/mellum_append_recovery_protocol_v1_20261204/prepare-focus.py','bench/results/mellum_append_recovery_sdk_v2_20261204/verification.json','bench/results/mellum_append_recovery_sdk_v2_20261204/scripted-verification.json','bench/results/mellum_append_recovery_sdk_v2_20261204/scripted-sdk.py','bench/results/mellum_pi_kb_v65_heading_focus_20261204/rejected-prefix-closeout-v1.json','bench/results/mellum_pi_kb_v66_append_scope_focus_20261204/rejected-prefix-closeout-v1.json'}
pins={p:sha(p) for p in sorted(inputs)};base=read('bench/mellum_pi_kb_v63_plain_list_focus_20261204_plan.json');commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
tasks=['fallback-paragraph-pair','two-cells','study-rename','audit-level','archive-leaf','two-paragraphs','child-condition','sequence-insert','meal-two-fields','meal-new','stages-insert','market-append','recipe-body']
base.update(source_sha256=pins,executor_commit=commit,entry_verification=None,seeds=[12,13],cases=str(merged/'cases.json'),tasks=tasks,name='mellum_pi_append_recovery67_focus',results_dir='bench/results/mellum_pi_kb_v67_append_recovery_focus_20261204',scope='Twenty-six exposed focused entry workflows,not full/independent qualification. Ordinary unbound sequential canaries first,then targeted repairs and earlier regressions.',hypothesis='Actual explicit append scopes narrow private destination enums and remain enforced by write-time veto. Structural fragments refuse before repeated absent-locator retries. Current-version read refresh retains narrowed schemas after successful own writes. Ordinary model arguments and every release gate remain unchanged. Earlier heading/compound repairs remain regression checks.',case_order_declaration={'tasks_in_order':tasks,'seeds':[12,13]})
fp=Path('bench/mellum_pi_kb_v67_append_recovery_focus_20261204_plan.json')
with fp.open('x') as f:json.dump(base,f,indent=2);f.write('\n')
freeze={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Append scoped schema/fragment recovery/per-version refresh source and host freeze before actual focused exposure;not qualification. Full312-input diagnostic and focused65 wrong-root negative outcomes retained.','source_sha256':pins,'focused_plan_sha256':sha(fp),'binary_sha256':base['binary_sha256'],'candidate_gate':False}
with Path('bench/results/mellum_append_recovery_source_freeze_v1_20261204.json').open('x') as f:json.dump(freeze,f,indent=2);f.write('\n')
print({'source_inputs':len(pins),'focus':26,'actual_model_calls':0})
