"""Close current package evidence, independently of failed live qualification."""
from pathlib import Path
import datetime,hashlib,json,re,sys
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).parent;prep=read(out/'preparation.json');checks=read(out/'checks.json');work=Path(prep['private_root'])
assert checks['complete'] and checks['pass'] and all(r['exit_code']==0 for r in checks['checks'])
assert all(sha(p)==h for p,h in prep['source_sha256'].items())
for p,h in prep['source_sha256'].items():assert sha(work/p)==prep['metadata_only_changes'].get(p,{}).get('private_sha256',h)
pi=read(out/'pi-package-proof.json');assert len(pi['archive_and_installed_files_byte_verified'])==40 and pi['resolver']['selected']['source']=='package' and pi['resolver']['extensionImports'] and pi['sdk_entry_matches_measured']
probes=out/'installed-normal-sdk';native=[]
for name in ['global-positive-control','direct-child','scoped-false-condition','ordered-row','two-anchor-insertion','parent-first-child','repeated-clarification','ordered-removal','named-subtree-promotion','entry-labelled-cell','parent-state']:
    row=read(probes/(name+'-result.json'));trace=list(map(json.loads,(probes/(name+'-cli.jsonl')).read_text().splitlines()))
    row['host_inspections']=[r for r in trace if r.get('reader_report') and r.get('binary_sha256')==pi['resolver']['sha256']]
    receipt=native_receipt(row);assert receipt is not None,name
    native.append({'sample':name,'receipt':receipt,'actual_cli_trace_sha256':sha(probes/(name+'-cli.jsonl'))})
assert read(probes/'verification.json')['entry_labelled_cell_exact'] and read(probes/'verification.json')['parent_state_exact']
standard=read(out/'installed-typed-normal-finish/verification.json');assert standard['whole_document_independent_oracle_match'] and standard['one_successful_tool_call'] and standard['provider_requests']==2 and standard['actual_final_hash_check']['status']=='clean'
hermespath=Path('bench/results/mellum_hermes_package_preflight_v19_20261204/verification.json');h=read(hermespath)
assert all(sha(p)==v for p,v in h['source_sha256'].items()) and h['extracted_modules_byte_equal']==22 and not h['file_guards_stubbed']
assert h['packaged_entry_cell']['verification']['verified'] and h['packaged_entry_rows']['rows']['total']==3
assert h['packaged_named_row_membership']['rows']['total']==4
assert h['packaged_parent_state']['verification']['verified'] and h['packaged_parent_items']['list']['items'][2]['parent']==0 and h['packaged_parent_items']['list']['items'][2]['checked'] is True
assert (out/'hermes-plugin.log').read_text().count('  ok    ')==1413
assert sum(map(int,re.findall(r'ℹ tests (\d+)',(out/'pi-tests.log').read_text())))==243
f=read('bench/results/mellum_studio_regression_freeze_v16_20261204.json');assert all(sha(p)==v for p,v in f['source_union_sha256'].items())
with (out/'installed-native-receipts.json').open('x') as stream:json.dump(native,stream,indent=2);stream.write('\n')
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Unpublished current-source prospective preview.2 package preflight only. Independent7 Pi51 subsequently fails;package success does not qualify model behavior. No public version promotion,model calls or platformCI.','private_root':str(work),'prospective_version':'0.10.0-preview.2','source_inputs_verified':len(prep['source_sha256']),'frozen_inputs_verified':len(f['source_union_sha256']),'metadata_only_version_paths':11,'reused_unchanged_rust_inputs':37,'hermes_assertions':1413,'pi_tests':243,'pi_typecheck':True,'package_files_verified':40,'pi_actual_installed_sdk':'1.7.0','pi_native_source':'package','pi_scripted_normal_sdk_native_canaries':11,'pi_scripted_standard_reply_canaries':1,'hermes_extracted_modules':22,'hermes_actual_installed_file_guards':True,'hermes_entry_literal_pipe_exact':True,'parent_state_exact_in_both_archives':True,'hermes_named_row_membership_exact':True,'hermes_proof':str(hermespath),'hermes_proof_sha256':sha(hermespath),'actual_model_calls':0,'candidate_gate':False,'limits':'Apple Silicon only. Standard metadata canary intentionally uses model-written continuation simulated by scripted provider. Initial mock generic fallback and report KeyError preserved;additive verifier reuses completed valid result without repeating canary. New live correctness repair invalidates this package epoch.','evidence_sha256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='closeout.json'},'producer_sha256':sha(__file__)}
with (out/'closeout.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({k:report[k] for k in ['source_inputs_verified','pi_tests','hermes_assertions','pi_scripted_normal_sdk_native_canaries','actual_model_calls','candidate_gate']}))
