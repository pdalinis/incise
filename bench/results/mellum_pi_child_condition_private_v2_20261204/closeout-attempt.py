from pathlib import Path
import datetime,difflib,hashlib,json,re,shutil,subprocess,sys,tarfile
sys.path.insert(0,'bench');from mellum_native_receipt_v2 import native_receipt
root=Path.cwd();private=Path('/private/tmp/incise-mellum-pi-child-condition-v1');out=Path('bench/results/mellum_pi_child_condition_private_v2_20261204');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=['plugins/pi/extension/literal-requests.ts','plugins/pi/extension/literal-binding.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/extension/mellum-completion.ts','plugins/pi/test/literal-requests.test.ts','plugins/pi/test/literal-binding.test.ts','plugins/pi/test/prepared-writes.test.ts','bench/mellum_native_receipt_v2.py','bench/test_mellum_native_receipt_v2.py']
out.mkdir();shutil.copyfile(root/'bench/results/mellum_pi_child_condition_private_v1_20261204/reach.json',out/'reach.json');records=[];patch=[]
for name in paths:
 before=(root/name).read_text();after=(private/name).read_text();assert before!=after
 records.append({'path':name,'root_baseline_sha256':sha(root/name),'private_candidate_sha256':sha(private/name)})
 patch.append(f'diff --git a/{name} b/{name}\n'+''.join(difflib.unified_diff(before.splitlines(keepends=True),after.splitlines(keepends=True),fromfile='a/'+name,tofile='b/'+name)))
patchpath=out/'candidate.patch';assert not patchpath.exists();patchpath.write_text(''.join(patch));subprocess.run(['git','apply','--check',str(patchpath)],check=True)
archive=out/'candidate-sources.tar.gz'
with tarfile.open(archive,'w:gz') as tar:
 for name in paths:tar.add(private/name,arcname=name,recursive=False)
with tarfile.open(archive) as tar:
 for name in paths:assert tar.extractfile(name).read()==(private/name).read_bytes()
log=Path('/private/tmp/mellum-pi-child-condition-v4-tests.log').read_text();counts=[int(x) for x in re.findall(r'^ℹ tests (\d+)$',log,re.M)];passes=[int(x) for x in re.findall(r'^ℹ pass (\d+)$',log,re.M)];assert sum(counts)==sum(passes)==211 and all(int(x)==0 for x in re.findall(r'^ℹ fail (\d+)$',log,re.M))
for version in range(1,5):shutil.copyfile(f'/private/tmp/mellum-pi-child-condition-v{version}-tests.log',out/f'tests-attempt-{version}.log')
shutil.copyfile('/private/tmp/mellum-pi-child-condition-v2-typecheck.log',out/'typecheck.log')
for name in ['preparation.json','test-setup-correction.json','test-release-scope-setup.json']:shutil.copyfile(private/name,out/name)
shutil.copyfile('/private/tmp/mellum-pi-child-condition-reach-v1.mjs',out/'reach.mjs')
probe=Path('bench/results/mellum_pi_normal_child_condition_candidate_v2_20261204');row=json.loads((probe/'direct-child-result.json').read_text());receipt=native_receipt(row);assert receipt and receipt['hash']==row['final_sha256'] and receipt['check_status']=='info' and len(receipt['findings'])==2
trace=[json.loads(s) for s in (probe/'direct-child-cli.jsonl').read_text().splitlines()];assert sum(r['argv'][0]=='outline' for r in trace)==1
# Verify the new scoped no-edit receipt with actual CLI inspections and the stricter receiver.
import importlib.util,copy
spec=importlib.util.spec_from_file_location('private_native_v2',private/'bench/mellum_native_receipt_v2.py');strict=importlib.util.module_from_spec(spec);spec.loader.exec_module(strict)
false=json.loads((probe/'scoped-false-condition-result.json').read_text());false_trace=[json.loads(line) for line in (probe/'scoped-false-condition-cli.jsonl').read_text().splitlines()]
false['host_inspections']=[r for r in false_trace if r.get('reader_report') and r.get('binary_sha256')==sha(root/'target/debug/incise')]
false_receipt=strict.native_receipt(false);assert false_receipt and false_receipt['policy_route']=='condition-result' and false_receipt['hash']==false['final_sha256']
assert 'Harbor notebook > Projects > Gannet > Dependencies' in false_receipt['text']
# Synthetic counterexample: an existing full path must never be accepted as absent.
from test_mellum_native_receipt_v2 import policy_row
bad=policy_row('condition-result')
for container in [bad['tool_results'][0],bad['tool_execution_events'][0]['result']]:
 if isinstance(container['content'],str):container['content']=container['content'].replace('Travel','Notebook > Journal')
 else:container['content'][0]['text']=container['content'][0]['text'].replace('Travel','Notebook > Journal')
assert native_receipt(bad) is not None and strict.native_receipt(bad) is None
actual_rows=[json.loads(line) for line in (root/'bench/results/mellum_pi_kb_regression_v15_full_20261204/raw.jsonl').read_text().splitlines()]
assert len(actual_rows)==56 and all(native_receipt(row)==strict.native_receipt(row) for row in actual_rows)
(out/'receiver-replay.json').write_text(json.dumps({'scope':'Evaluator-only strictness; synthetic false-absence counterexample and unchanged replay of56 actual historical rows. No new model result.','old_accepts_existing_full_path_as_absent':True,'private_rejects_existing_full_path_as_absent':True,'actual56_receipts_exactly_unchanged':True,'actual_scoped_false_condition_receipt':false_receipt,'actual_scoped_outline_inspections':len(false['host_inspections']),'candidate_gate':False},indent=2)+'\n')
shutil.copyfile('/private/tmp/mellum-pi-child-condition-v1-boundary-tests.log',out/'boundary-tests.log')
assert 'Ran 105 tests' in (out/'boundary-tests.log').read_text() and '\nOK\n' in (out/'boundary-tests.log').read_text()
freeze=json.loads(Path('bench/results/mellum_child_condition_host_freeze_v1_20261204.json').read_text());assert all(sha(p)==h for p,h in freeze['source_union_sha256'].items())
hermes=json.loads(Path('bench/mellum_hermes_normal_v26_full_20261204_plan.json').read_text());assert not set(paths)&set(hermes['source_sha256'])
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Isolated Pi candidate only, not applied to root while Hermes full26 model cohort runs. The normal-SDK probe demonstrates the same deterministic child-condition capability gap as Hermes; direct ideal execution did not exercise before_agent_start policy hooks. Zero real model requests in either probe.','benchmark_impact':'New Pi child-condition behavior requires model remeasurement after root promotion. Pure replay changes zero full56 literal/policy bindings and retains30 actual native-completion decisions; this is not an exact-source model qualification. New-content case seeds2/3 have two changed bindings.','private_root':str(private),'private_version':'0.10.0-preview.1','matching_cli_sha256':sha(private/'target/debug/incise'),'candidate_patch':str(patchpath),'candidate_patch_sha256':sha(patchpath),'patch_dry_run_passed':True,'source_archive':str(archive),'source_archive_sha256':sha(archive),'source_archive_members':len(paths),'source_archive_byte_roundtrip_verified':True,'changed_paths':records,'all_pi_tests':sum(counts),'pi_typecheck_passed':True,'new_pi_test_methods':6,'private_evaluation_tests':105,'new_receiver_test_methods':1,'guard_coverage':'Complete request ownership; direct child versus descendant/other parent; unique parent; scoped false-condition native reply; approval and extra intent; missing reads; exact own-body bytes; final-hash checks and stale-file refusal; SenseNova scope unchanged. All original205 Pi tests retained.','normal_sdk_probe':str(probe/'verification.json'),'normal_sdk_probe_sha256':sha(probe/'verification.json'),'probe_scope_clarification':'Four Pi product files and a stricter benchmark receiver differ only in this isolated copy. All root210 execution pins remain unchanged.','actual_normal_sdk_native_receipt':receipt,'actual_normal_sdk_outline_reads':1,'actual_scoped_false_condition_unchanged':True,'receiver_existing_full_path_false_absence_refused':True,'private_setup_failures_retained':'Wrong initial npm working directory; missing archived test receipts; missing release metadata in lean copy; direct-definition unit wrongly expected SDK-injected verification. Context/assertion corrections retained, no failures excluded.','root_source_freeze_checked':len(freeze['source_union_sha256']),'root_execution_sources_unchanged':True,'candidate_files_intersect_active_hermes_source_pins':False,'root_applied':False,'actual_model_calls':0,'candidate_gate':False,'next':'Finish frozen Hermes full26. Then promote the guarded Pi patch with baseline hash checks, preregister and complete current-source Pi regression, and preregister fresh paired qualification at updated source. Preserve old plans and all actual model data; no silent source repinning or completed-case retries within a cohort.'}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');(out/'closeout.py').write_text(Path(__file__).read_text());print(json.dumps({'private_tests':211,'evaluation_tests':105,'typecheck':True,'actual_sdk_one_outline':True,'exact_document_and_final_hash':True,'root_source_pins_unchanged':True,'root_applied':False,'candidate_gate':False}))
