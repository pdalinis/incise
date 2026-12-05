from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,sys
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v6');out=root/'bench/results/mellum_paired_package_preflight_v12_20261204';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
prep=json.loads((out/'preparation.json').read_text());checks=json.loads((out/'checks.json').read_text());assert checks['complete'] and checks['pass']
for rel,h in prep['source_sha256'].items():
 assert sha(root/rel)==h,rel
 expected=prep['metadata_only_changes'].get(rel,{}).get('private_sha256',h)
 assert sha(work/rel)==expected,rel
freeze=json.loads((root/'bench/results/mellum_studio_regression_freeze_v4_20261204.json').read_text());assert all(sha(root/f)==h for f,h in freeze['source_union_sha256'].items());assert sha(root/'target/debug/incise')==json.loads((root/'bench/results/mellum_combined_host_freeze_v3_20261204/freeze.json').read_text())['binary_sha256']
hermes=json.loads((work/'hermes-package-proof.json').read_text());assert hermes['hermes_module_count']==22
for name in ('packaged_conditional_canary','packaged_metadata_delete_canary','packaged_ordered_row_canary'):
 c=hermes[name];assert c['whole_document_independent_oracle_match'] and c['file_guards_stubbed'] is False and c['mutation']['verification']['verified'] and c['mutation']['verification']['report']['hash']==c['mutation']['hash']
assert hermes['packaged_ordered_row_canary']['actual_tables_reader_calls']==1
assert hermes['packaged_conditional_canary']['actual_outline_reader_calls']==1 and hermes['packaged_metadata_delete_canary']['actual_keys_reader_calls']==1
for name in ('hermes-package-proof.json','dist/incise-hermes-v0.10.0-preview.2.tar.gz'):shutil.copyfile(work/name,out/Path(name).name)
pi=json.loads((out/'pi-package-proof.json').read_text());assert len(pi['archive_and_installed_files_byte_verified'])==39 and pi['resolver']['selected']['source']=='package' and pi['resolver']['extensionImports'] and pi['sdk_entry_matches_measured']
sys.path.insert(0,str(root/'bench'));from mellum_native_receipt_v2 import native_receipt
probes=out/'installed-normal-sdk';native=[]
for name in ('global-positive-control','direct-child','scoped-false-condition','ordered-row','two-anchor-insertion'):
 row=json.loads((probes/(name+'-result.json')).read_text());trace=[json.loads(s) for s in (probes/(name+'-cli.jsonl')).read_text().splitlines()]
 row['host_inspections']=[r for r in trace if r.get('reader_report') and r.get('binary_sha256')==pi['resolver']['sha256']]
 receipt=native_receipt(row);assert receipt is not None,name
 native.append({'sample':name,'receipt':receipt,'actual_cli_trace_sha256':sha(probes/(name+'-cli.jsonl'))})
with (out/'installed-native-receipts.json').open('x') as f:json.dump(native,f,indent=2);f.write('\n')
assert (out/'hermes-plugin.log').read_text().count('  ok    ')==1065
pi_log=(out/'pi-tests.log').read_text();assert 'ℹ tests 217' in pi_log and 'ℹ tests 5' in pi_log
assert 'Ran 105 tests' in (out/'mellum-boundaries.log').read_text()
extra=json.loads((out/'hermes-two-anchor-canary.json').read_text());assert extra['whole_document_independent_oracle_match'] and extra['mutation']['verification']['verified'] and extra['file_guards_stubbed'] is False
files=['hermes-two-anchor-canary.json','preparation.json','checks.json','hermes-package-proof.json','incise-hermes-v0.10.0-preview.2.tar.gz','pi-package-proof.json','installed-native-receipts.json','installed-normal-sdk/verification.json','pi-incise-0.10.0-preview.2.tgz','pdalinis-pi-incise-darwin-arm64-0.10.0-preview.2.tgz']
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Current combined source unpublished prospective preview.2 package preflight. Root remains measured preview.1. Actual extracted Hermes integration uses installed file guards; actual installed Pi SDK normal session.prompt uses scripted-only provider and native termination receipts. No new Rust build,actual model call,all-platform CI or release qualification.','private_root':str(work),'prospective_version':'0.10.0-preview.2','version_applied_to_root':False,'version_reserved_or_published':False,'source_inputs_verified':len(prep['source_sha256']),'frozen_inputs_verified':len(freeze['source_union_sha256']),'checks':{'hermes_assertions':1065,'pi_tests':222,'pi_typecheck':True,'evaluation_tests':105,'matching_version_configuration_checks':2,'hermes_archive_modules':22,'hermes_packaged_conditional_whole_document_check':True,'hermes_packaged_metadata_deletion_whole_document_check':True,'hermes_actual_installed_guards':True,'hermes_packaged_four_cell_row_exact':True,'hermes_two_anchor_numbering_exact':True,'pi_normal_peer_install_sdk':'1.7.0','pi_archive_installed_files_byte_verified':39,'pi_full_extension_jiti_imported':True,'pi_native_binary_selected_without_override_or_path':True,'pi_normal_sdk_native_canaries':5,'pi_two_anchor_numbering_exact':True,'pi_direct_child_exact_edit':True,'pi_four_cell_row_exact':True,'pi_scoped_false_condition_unchanged':True},'rust_build':prep['reused_unchanged_rust_build'],'evidence_sha256':{f:sha(out/f) for f in files},'still_required':['complete current Hermes full72 actual cohort and paired full audit','genuinely new independent content and original regressions at final source','final version availability/root version/source bridge,accurate final packaged docs and platform CI','qualified RC push,release/npm/public-site publication and verification'],'candidate_gate':False}
with (out/'closeout.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'source_inputs_verified':report['source_inputs_verified'],'frozen_inputs_verified':report['frozen_inputs_verified'],'checks':report['checks'],'candidate_gate':False}))
