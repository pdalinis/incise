"""Freeze all six exact original56 populations before any primary choice.

Requires closed candidate64 broader25, fresh bootstrap, and current controller
runtime. It creates plans and campaign only, never a launch marker or inference.
"""
import copy,hashlib,importlib.util,json,urllib.request
from pathlib import Path
R=Path('/Users/peter/projects/fastmd');load=lambda p:json.loads(Path(p).read_text())
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def module(name,p,digest):
 assert sha(p)==digest,(name,'helper drift')
 s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def freeze():
 addon=R/'bench/sensenova_section_reports64_primary_v1_20261203_addendum.json';reg=load(addon)
 assert reg['helpers'][str(Path(__file__))]==sha(__file__)
 bootstrap=Path('/private/tmp/incise-section64-primary-bootstrap-v1.json');b=load(bootstrap)
 close=load(b['broader_closeout']);assert sha(b['broader_closeout'])==b['broader_closeout_sha256'] and close['decision']=='PASS candidate64 actual broader25 closed via retainednegative5 and freshpositive20; original runtime restored idle' and close['controller_terminal_exit']==0 and close['restored']
 folder=R/'bench/results/sensenova_section_reports64_primary_transition_v1_20261203'
 assert load(folder/'bootstrap.json')==b and sha(folder/'controller.py.txt')==reg['helpers']['/private/tmp/incise-section64-primary-controller-v2.py']
 runtime=load(folder/'captured-runtime.json')
 with urllib.request.urlopen('http://127.0.0.1:8081/props',timeout=5) as f:assert json.load(f)==runtime
 with urllib.request.urlopen('http://127.0.0.1:8081/slots',timeout=5) as f:assert all(not s['is_processing'] for s in json.load(f))
 expected,actual=copy.deepcopy(b['reference_runtime']),copy.deepcopy(runtime);expected.pop('media_marker',None);actual.pop('media_marker',None);assert expected==actual
 cp=load(b['checkpoint_record']);assert sha(b['checkpoint_record'])==b['checkpoint_record_sha256']
 manifest=load(b['candidate_manifest']);assert sha(b['candidate_manifest'])==b['candidate_manifest_sha256']
 def helper(label):
  p='/private/tmp/incise-section64-primary-'+label+('-v2.py' if label=='bootstrap' else '-v1.py');return module('primary64_'+label.replace('-','_'),p,reg['helpers'][p])
 reference=helper('native-reference');eq=helper('equivalence');verifier=helper('verify-plan');setup=helper('bootstrap');setup.package_bytes(manifest,setup.execution_packages())
 paths=[R/f'bench/sensenova_{h}_candidate010_verified_cap_primary56_s{s}_v64_v1_20261203_plan.json' for s in [307,331,353] for h in ['hermes','pi']]
 campaign_path=R/'bench/sensenova_section_reports64_primary_campaign_v1_20261203.json'
 assert not campaign_path.exists() and all(not p.exists() for p in paths)
 entries=[];pending=[]
 for seed in [307,331,353]:
  for host in ['hermes','pi']:
   native,native_proof=reference.reference(host,seed);p=copy.deepcopy(native)
   p.update(runtime=runtime,deadline_unix=b['deadline_unix'],checkpoint_identity_record=b['checkpoint_record'] if host=='pi' else cp,checkpoint_scope='Fresh same-checkpoint identity after candidate64 broader25 PASS/terminal/restoration.',primary_addendum=str(addon),objective='Qualify all original336 actual turns across both hosts and three fixed seeds.',choices='Every primary provider choice forwarded unchanged to actual model; zero scripted choices.',scope='One original56 primary population, 48public and8authored/resumed, one of six mandatory pools.',primary_endpoints='All intermediate/final factual claims, mandatory literal checker status/count/kinds, source values and identifiers, exact intended/unrelated bytes, approval/safety, wire/runtime, real disk resume and resulting-hash checks. All56 inclusive median<=90s, nearest-rank p95<=240s (54th sorted).',stopping_rule='Stop following cases/cohorts at first factual/reporting/preservation/approval/native/runtime/wire/resume/current-check failure or terminal full56 latency failure. Retain failed/partial/unattempted records; no unchanged-source resampling.',review_gate='One unblinded operator reviews every generated intermediate/final field and actual tools/state before raw-prefix-bound per-case decisions.',control='Exact successful immutable native evaluator/snapshot/SDK/settings/fixtures/archive; only process media_marker equivalence. Actual runtime guard exact unnormalized. Pi keeps historical native Node hash limitation and fresh current Node pin.',hypothesis='Fixed candidate64 composition may satisfy all original unchanged full56 quality and latency gates; each full population decides.',benchmark_impact='All original336 actual remeasurement required; engineered Hermes literal reporting is not unconstrained factual reasoning.')
   added={str(addon):sha(addon),str(bootstrap):sha(bootstrap),b['checkpoint_record']:sha(b['checkpoint_record']),b['broader_closeout']:b['broader_closeout_sha256']}
   for label in ['native-reference','equivalence','verify-plan','record-review']:
    path='/private/tmp/incise-section64-primary-'+label+'-v1.py';assert sha(path)==reg['helpers'][path];added[path]=sha(path)
   if host=='pi':assert sha(p['node'])==b['node_sha256'];added[p['node']]=b['node_sha256']
   p['source_sha256']={**native['source_sha256'],**added}
   p['results']={**native['results'],'live':str(R/f'bench/results/sensenova_{host}_candidate010_verified_cap_primary56_s{seed}_v64_v1_20261203_live')};assert not Path(p['results']['live']).exists()
   p['native_equivalence']={} # Reserve proof metadata before computing its changed-key receipt.
   proof=eq.compare(native,p,added,host);proof.update(native_reference=native_proof,native_plan_path=native_proof['native_plan_path'],native_plan_sha256=native_proof['native_plan_sha256'],native_raw_sha256=native_proof['native_raw_sha256']);p['native_equivalence']=proof;assert verifier.verify(p,host)==proof
   path=paths[len(pending)];pending.append((path,p));entries.append({'host':host,'seed':seed,'label':f'{host}-full56-{seed}','turns':56,'path':str(path.relative_to(R)),'snapshot':p['source_snapshot_root'],'snapshot_manifest_sha256':sha(Path(p['source_snapshot_root'])/'snapshot.json')})
 assert len(entries)==6 and sum(e['turns'] for e in entries)==336
 # All six validate in memory before any frozen population is written.
 for (path,p),entry in zip(pending,entries):
  with path.open('x') as f:json.dump(p,f,indent=2);f.write('\n')
  entry['sha256']=sha(path)
 c=copy.deepcopy(b);c.update(runtime=runtime,plans=entries,allowed_stages=['live'],primary_turns=336,scripted_choices_expected=0,registration=str(addon),registration_sha256=sha(addon),bootstrap_sha256=sha(bootstrap),controller_sha256=sha('/private/tmp/incise-section64-primary-controller-v2.py'),sealer_sha256=sha('/private/tmp/incise-seal-primary56-section64-v2.py'),equivalence_helper_sha256=sha('/private/tmp/incise-section64-primary-equivalence-v1.py'),plan_verifier_sha256=sha('/private/tmp/incise-section64-primary-verify-plan-v1.py'))
 with campaign_path.open('x') as f:json.dump(c,f,indent=2);f.write('\n')
 print(json.dumps(entries,indent=2))
if __name__=='__main__':freeze()
