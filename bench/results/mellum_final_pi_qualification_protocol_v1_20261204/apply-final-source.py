"""Promote the tested private source and matching preview.2 metadata only after audit."""
from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
root=Path.cwd();out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
prior=Path('bench/results/mellum_pi_kb_diagnostic_v57_recovery_20261204');audit=read(prior/'supplemental-audit.json');terminal=read(prior/'parent-terminal-v1.json')
assert audit['n']==36 and terminal['actual_exit']==0
assert set(audit['failed_cases'])<={'meal-new','stages-insert','meal-two-fields'},'Unaddressed diagnostic failures require a separately declared repair.'
freeze=read('bench/mellum_pi_kb_diagnostic_v57_recovery_20261204_plan.json')['source_union_sha256'];assert all(sha(p)==h for p,h in freeze.items())
private=Path('/private/tmp/incise-mellum-stale-read-candidate-v1');proof=read('bench/results/mellum_stale_read_protocol_v1_20261204/private-prototype-verification-v1.json')
assert all(sha(private/p)==h for p,h in proof['private_source_sha256'].items())
assert read('bench/results/mellum_owned_text_composition_v1_20261204/verification.json')['sdk_sessions']==200
code=['plugins/pi/extension/index.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/extension/mellum-completion.ts','plugins/pi/extension/mellum-owned-text.ts','plugins/pi/test/mellum-owned-text.test.ts','plugins/pi/extension/mellum-grounding.ts','plugins/pi/extension/mellum-recovery.ts','plugins/pi/extension/mellum-workflow.ts','plugins/pi/test/mellum-workflow.test.ts','plugins/pi/test/mellum-stale-read.test.ts']
versions=['Cargo.toml','Cargo.lock','crates/incise-cli/Cargo.toml','plugins/hermes/plugin.yaml','plugins/pi/package.json','plugins/pi/package-lock.json','.github/release-scope.json']+[str(p.relative_to(root)) for p in (root/'plugins/pi/native').glob('*/package.json')];assert len(versions)==11
old,new='0.10.0-preview.1','0.10.0-preview.2';before={p:sha(p) if Path(p).exists() else None for p in code+versions}
for p in versions:assert old in Path(p).read_text(),p
with (out/'root-promotion-before-v1.json').open('x') as f:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'paths':before,'private_prototype_sha256':sha('bench/results/mellum_stale_read_protocol_v1_20261204/private-prototype-verification-v1.json'),'scope':'Before root source/version promotion;not model/RC qualification.'},f,indent=2);f.write('\n')
for p in code:shutil.copyfile(private/p,root/p)
for p in versions:Path(p).write_text(Path(p).read_text().replace(old,new))
p=Path('plugins/pi/package.json');metadata=read(p)
if 'mellum' not in metadata['keywords']:metadata['keywords'].append('mellum')
p.write_text(json.dumps(metadata,indent=2)+'\n')
# Reuse only the existing matching Rust build; never touch measured B1.
compiled=Path('/private/tmp/incise-mellum-paired-package-preflight-v9');rust=[p for p in read('bench/results/mellum_paired_package_preflight_v15_20261204/preparation.json')['source_sha256'] if p.startswith('crates/') or p in ['Cargo.toml','Cargo.lock']]
assert len(rust)==37
assert all(Path(p).read_bytes()==(compiled/p).read_bytes() for p in rust)
binary=compiled/'target/release/incise';assert sha(binary)=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11'
assert subprocess.check_output([str(binary),'--version'],text=True).strip()=='incise '+new
assert sha('target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
for args in [[],['--profile','safe-small']]:assert subprocess.check_output([str(binary),'schema',*args])==subprocess.check_output(['target/debug/incise','schema',*args])
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Root source exactly promotes tested private modules and prospective preview.2 metadata. No external publication or new model accuracy claim. B1 preserved;new qualification will use matching B2.', 'version':new,'code_after_sha256':{p:sha(p) for p in code},'metadata_after_sha256':{p:sha(p) for p in versions},'unchanged_rust_inputs':{p:sha(p) for p in rust},'binary':str(binary),'binary_sha256':sha(binary),'public_schemas_byte_equal_to_B1':True,'candidate_gate':False,'release_candidate_gate':False}
with (out/'root-promotion-verification-v1.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps({'promoted_source_paths':len(code),'version_paths':len(versions),'version':new,'matching_Rust_inputs':len(rust),'B1_preserved':True,'new_model_calls':0}))
