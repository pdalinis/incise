from pathlib import Path
import json,hashlib,subprocess,shutil,datetime
root=Path.cwd();out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();prep=read(out/'preparation.json');work=Path(prep['private_root']);assert all(sha(n)==sha(work/n)==h for n,h in prep['source_sha256'].items())
local=read(out/'local-verification.json');assert local['all_pass'] and len(local['checks'])==10 and all(c['exit_code']==0 for c in local['checks'])
package=read(out/'pi-package-proof.json');hermes=read(out/'hermes-package-proof.json');sdk=read(out/'installed-sdk/scripted-verification.json');assert sdk['sdk_sessions']==len(sdk['records'])==69 and sdk['actual_model_calls']==0 and sdk['source_inputs_unchanged'];assert all(sha(n)==h for n,h in read(out/'installed-sdk/source-before.json').items())
for entry in package['archive_and_installed_files_byte_verified']:
 if entry['package']=='pi-incise':assert sha(root/'plugins/pi'/entry['path'])==entry['sha256']
assert len(package['archive_and_installed_files_byte_verified'])==46 and hermes['modules']==22 and hermes['semantic_smoke_pass'] and hermes['actual_host_file_guard'];assert package['resolver']['selected']['source']=='package';binary=package['resolver']['selected']['path'];assert sha(binary)==prep['binary_sha256']
for args in [[],['--profile','safe-small']]:assert subprocess.check_output([binary,'schema',*args])==subprocess.check_output(['target/debug/incise','schema',*args])
assert sha('target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
labels=0
for file in (out/'installed-sdk').glob('*-cli.jsonl'):
 for line in file.read_text().splitlines():
  row=json.loads(line)
  if 'binary_sha256'in row:assert row['binary_sha256']==prep['binary_sha256'];labels+=1
assert labels==842
for name,src in [('rust-tests','/private/tmp/incise-dev-preview-010p2-rust-tests.log'),('format','/private/tmp/incise-dev-preview-010p2-format.log'),('clippy','/private/tmp/incise-dev-preview-010p2-clippy.log'),('rustdoc','/private/tmp/incise-dev-preview-010p2-rustdoc.log'),('core-package','/private/tmp/incise-dev-preview-core-package.log'),('cli-package-list','/private/tmp/incise-dev-preview-cli-package-list.log')]:shutil.copyfile(src,out/(name+'.log'))
assert 'all 137622 cases agree' in (out/'differential.log').read_text();assert 'tests 292' in (out/'pi.log').read_text() and 'tests 5' in (out/'pi.log').read_text()
site=read(out/'site-verification.json');assert site['html_pages']==13 and site['local_link_and_fragment_issues']==[]
files=['README.md','MELLUM.md','plugins/pi/README.md','plugins/hermes/README.md','.github/release-notes/v0.10.0-preview.2.md','site/index.html','site/sitemap.xml','site/models/mellum-2-1-instruct/index.html']
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'shipping_target':'Explicit experimental developer preview,not a qualified beta or RC.','version':'0.10.0-preview.2','local_deterministic_checks_pass':True,'installed_Pi_files_verified':46,'installed_Pi_SDK_scripted_sessions':69,'actual_reader_hash_labels_verified':labels,'Hermes_archive_modules':22,'Hermes_actual_file_guard_smoke':True,'scripted_model_calls':0,'all137622_differential_cases_agree':True,'public_schema_bytes_unchanged':True,'preserved_B1_unchanged':True,'final_docs_site_sha256':{n:sha(n) for n in files},'source_sha256':prep['source_sha256'],'model_qualification_gate':False,'developer_preview_local_gate':True,'remaining':'GitHub platform CI,tagged publication,public registry/archive/site verification. BrowserOS unavailable;no visual QA claim.'};(out/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print({k:r[k] for k in ['installed_Pi_files_verified','installed_Pi_SDK_scripted_sessions','Hermes_archive_modules','developer_preview_local_gate','model_qualification_gate']})
