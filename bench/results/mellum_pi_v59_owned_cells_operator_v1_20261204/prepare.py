from pathlib import Path
import json,hashlib,subprocess,datetime
root=Path.cwd();out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=read('bench/mellum_pi_kb_v58_final_focus_20261204_plan.json')
proofpath=Path('bench/results/mellum_owned_cells_sdk_v1_20261204/verification.json');proof=read(proofpath)
assert proof['pi_tests']==268 and proof['sdk_sessions']==24 and proof['typecheck']
assert all(sha(n)==h for n,h in proof['source_sha256'].items())
inputs=set(p['source_sha256'])|set(proof['source_sha256'])|{str(n.relative_to(root)) for n in out.glob('*.py')}
inputs|={str(proofpath),'bench/results/mellum_owned_cells_sdk_v1_20261204/scripted-verification.json','bench/results/mellum_owned_cells_sdk_v1_20261204/scripted-sdk.py','bench/results/mellum_final_pi_qualification_protocol_v1_20261204/owned-cells-amendment-v3.json'}
p.update(name='mellum_pi_final59_owned_cells',results_dir='bench/results/mellum_pi_kb_v59_owned_cells_20261204',
 source_sha256={n:sha(n) for n in sorted(inputs)},executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
 hypothesis='Completely owned two-cell plan uses actual same-hash source selectors and existing guarded ordered executor; no stale batch or partial completion is needed for this explicit request.',
 scope='Ten exposed focused entry workflows only, source following rejected first case of58. New named immutable pool;not independent/full/global RC.')
assert sha(p['binary'])==p['binary_sha256']
path=Path('bench/mellum_pi_kb_v59_owned_cells_20261204_plan.json')
with path.open('x') as f:json.dump(p,f,indent=2);f.write('\n')
with Path('bench/results/mellum_final_pi_source_freeze_v2_20261204.json').open('x') as f:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Pre-exposure59 focus host-specific source freeze,not qualification. Existing Pi closure plus new pair module/test and proof.','source_sha256':p['source_sha256'],'focused_plan_sha256':sha(path),'binary_sha256':p['binary_sha256'],'candidate_gate':False},f,indent=2);f.write('\n')
print({'focus_workflows':10,'source_inputs':len(inputs),'actual_model_calls':0})
