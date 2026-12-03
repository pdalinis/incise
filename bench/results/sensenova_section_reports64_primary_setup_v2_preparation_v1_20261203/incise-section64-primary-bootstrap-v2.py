"""Prepare original336 only after candidate64 broader25 closes and restores.

No service switch or inference. Fresh model digest is taken only after all
prerequisites and the current original-service idle guard pass.
"""
import hashlib,importlib.util,json,subprocess,time,urllib.request
from pathlib import Path
R=Path('/Users/peter/projects/fastmd')
load=lambda p:json.loads(Path(p).read_text())
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def module(name,path,digest):
 assert sha(path)==digest,(name,'helper drift')
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def package_bytes(manifest,execution_roots=()):
 for host in ['hermes','pi']:
  h=manifest['hosts'][host]
  roots={Path(h['plugin_package']),*(Path(root) for label,root in execution_roots if label==host)}
  for root in roots:
   observed={str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc'}
   assert observed==h['package_sha256'],('Extracted package drift',host,str(root))
  assert sha(h['plugin_archive'])==h['plugin_archive_sha256']
 for key in ['binary','cli_archive','native_archive']:assert sha(manifest[key])==manifest[key+'_sha256']

def execution_packages():
 # Pi actual recipes intentionally retain their byte-identical native54 paths.
 return sorted({('pi',load(R/f'bench/sensenova_pi_candidate010_documented_full56_s{seed}_v54_v1_20261203_plan.json')['plugin_package']) for seed in [307,331,353]})

def prerequisites():
 close_path=R/'bench/results/sensenova_section_reports64_broader25_v3_closeout_v1_20261203/result.json'
 close=load(close_path)
 assert close['decision']=='PASS candidate64 actual broader25 closed via retainednegative5 and freshpositive20; original runtime restored idle'
 assert close['controller_session_id']==48728 and close['controller_terminal_exit']==0 and close['recorded_turns']==25 and close['scripted_choices']==2
 assert close['restored'] is close['launch_agent_unchanged'] is True and close['bootstrap_returncode']==close['temporary_server_exit_code']==0
 closer=module('broader64_closer','/private/tmp/incise-seal-section64-broader25-v3-closeout-v1.py','f9895560975d307d628a02b88f8b9aa469dd6158cf2a4977f26f84bc0444fe53')
 assert closer.verify(close['terminal_receipt'])==close,'Broader closeout drift'
 source=R/'bench/sensenova_section_reports64_positive20_v3_actual_campaign_v1_20261203.json'
 assert sha(source)=='0d1097a71a62cdadb65ceab582a6edae83c7e27fc880a8ab2d6eb218260cffd4'
 base=load(source);manifest_path=Path(base['candidate_manifest'])
 assert sha(manifest_path)==base['candidate_manifest_sha256']=='c74b100014b0af6f5355e177971e7f414d52d42044242dccfe07dde0e6391f67'
 manifest=load(manifest_path);assert manifest['source_commit']==base['package_source_commit']=='ddd6354b1ad57e9bda01e03ba81017d1ab64c141'
 package_bytes(manifest,execution_packages())
 native=load(base['native_closeout']);assert sha(base['native_closeout'])==base['native_closeout_sha256']=='b8865513e8869189bda3b41ef37f0cb006ff83f9d7dc81e6484760fb09c0aaa6'
 assert native['decision']=='PASS candidate64 native195 closed via21replay plus174new; original runtime restored idle'
 assert native['native_turns']==195 and native['completed_write_probes']==145 and native['section_reports']==53 and native['actual_model_requests']==0 and native['controller_terminal_exit']==0
 assert native['restored'] is native['launch_agent_unchanged'] is True
 reference=module('primary64_reference','/private/tmp/incise-section64-primary-native-reference-v1.py','871b56609a88d99d4a318785328d4d0933d995b1c63d49120e88d5484dadd520')
 for seed in [307,331,353]:
  for host in ['hermes','pi']:reference.reference(host,seed)
 focus=load(base['focus_closeout']);assert sha(base['focus_closeout'])==base['focus_closeout_sha256']=='5eacfcc8131120619540b3775091d65db1e1d4395b4d70b868a4c38c61a8cbf1'
 assert focus['actual_turns']==8 and focus['actual_model_requests']==19 and focus['scripted_choices']==0 and focus['controller_terminal_exit']==0 and focus['original_service_restored_idle'] and focus['launch_agent_unchanged']
 engineering=R/'bench/results/sensenova_section_reports64_engineering_v1_20261203/result.json';e=load(engineering)
 assert sha(engineering)=='065e8a0f15db377c9e9ab49cc19c46164d5d6ef1563099004272c2bb094331f5'
 assert e['decision'].startswith('PASS deterministic section-report engineering checks') and all(v.startswith('PASS') for v in e['checks'].values()) and len(e['checks'])==11
 for name,digest in e['source_sha256'].items():assert sha(R/name)==digest
 audit=R/'bench/results/sensenova_section_reports64_audit_v2_checks_v1_20261203/result.json';a=load(audit)
 assert sha(audit)=='5c425579c005c3852148f9a26aa3f9bd866fabec2d0037b1cdf7ae8b4ac1bd84'
 assert a['decision']=='PASS independent audit-v2 and prefix-guard tests; no model-facing change' and a['tests']['complete_sensenova_suite']=='395PASS exit0 observed session3795'
 for name,digest in a['source_sha256'].items():assert sha(R/'bench'/name)==digest
 pi_native=R/'bench/results/sensenova_pi_native54_to64_reach_v1_20261203/result.json';pi_negative=R/'bench/results/sensenova_pi_negative54_to64_reach_v1_20261203/result.json';pn=load(pi_native);ps=load(pi_negative)
 assert sha(pi_negative)=='3b47d9fc52f5fe561847d5dad7574c98837bc6d24bea7917edb159d7cb7997b4'
 assert sha(pi_native)=='c75de5f46d09ad726be8f5b4eba7f2b04b3b225fe8486b821ede7a10ee9912fb' and ps['decision'].startswith('PASS scoped unchanged Pi negative5')
 for entry in pn['records']+ps['proofs']:assert sha(R/entry['pool']/'raw.jsonl')==entry['raw_sha256']
 node=pn['records'][0]['current_node'];assert sha(node['path'])==node['sha256']=='a9bd0630891c2dcdee70de88270fee2cc0c4a9e76495039dd3b4f91c5e6b71df'
 assert subprocess.check_output([node['path'],'--version'],text=True).strip()==node['version']
 assert sha(R/'bench/sensenova_verified_promotion_audit_v1.py')=='c559e58b2c992e78cfbeda8a4897b9e177c19a904425a0670ba2389264329576'
 for key in ['fallback_audit','section_audit','launch_agent','server_binary']:assert sha(base[key])==base[key+'_sha256']
 for name,digest in base['server_artifacts'].items():assert sha(Path(base['server_binary']).parent/name)==digest
 transition=Path(close['transition_result']);assert sha(transition)==close['transition_result_sha256']
 with urllib.request.urlopen('http://127.0.0.1:8081/props',timeout=5) as f:props=json.load(f)
 with urllib.request.urlopen('http://127.0.0.1:8081/slots',timeout=5) as f:assert all(not s['is_processing'] for s in json.load(f))
 assert props==load(transition.parent/'original-restored.json') and props['build_info']=='b12866-c5d9ad576'
 return base,close_path,pi_native,pi_negative,node,props,engineering,audit

def prepare():
 b,close_path,pn,ps,node,props,engineering,audit=prerequisites()
 cp=Path('/private/tmp/incise-section64-primary-checkpoint-v1.json');out=Path('/private/tmp/incise-section64-primary-bootstrap-v1.json');assert not cp.exists() and not out.exists()
 model=Path(load(b['checkpoint_record'])['path']);before=model.stat();start=time.time();digest=sha(model);after=model.stat()
 assert (before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino) and digest=='8fde4d37bba2b664000e652044efb437d4decd43d996ffc3aec29fd580a2cd88'
 cp.write_text(json.dumps({'path':str(model),'bytes':before.st_size,'mtime_ns':before.st_mtime_ns,'inode':before.st_ino,'sha256':digest,'elapsed_s':time.time()-start,'scope':'Fresh same-checkpoint identity after candidate64 broader25 PASS/terminal/restoration before original336.'},indent=2)+'\n')
 keep=['server_binary','server_binary_sha256','server_artifacts','launch_agent','launch_agent_sha256','reference_runtime','candidate_manifest','candidate_manifest_sha256','package_source_commit','native_closeout','native_closeout_sha256','focus_closeout','focus_closeout_sha256','fallback_audit','fallback_audit_sha256','section_audit','section_audit_sha256','package_restoration','package_restoration_sha256']
 result={k:b[k] for k in keep};result.update(promotion_audit=str(R/'bench/sensenova_verified_promotion_audit_v1.py'),promotion_audit_sha256='c559e58b2c992e78cfbeda8a4897b9e177c19a904425a0670ba2389264329576');native_campaign=R/'bench/sensenova_section_reports64_native174_v2_campaign_v1_20261203.json'
 result.update(broader_closeout=str(close_path),broader_closeout_sha256=sha(close_path),native_campaign=str(native_campaign),native_campaign_sha256=sha(native_campaign),pi_carry=str(pn),pi_carry_sha256=sha(pn),pi_negative_carry=str(ps),pi_negative_carry_sha256=sha(ps),engineering=str(engineering),engineering_sha256=sha(engineering),audit_checks=str(audit),audit_checks_sha256=sha(audit),checkpoint_record=str(cp),checkpoint_record_sha256=sha(cp),node=node['path'],node_sha256=node['sha256'],node_version=node['version'],original_runtime=props,deadline_unix=time.time()+16*3600,scope='Prospective16h process safety bound only; all original336/six full56/inclusive median90/p95240 and every factual/current-check/safety/release gate unchanged.')
 out.write_text(json.dumps(result,indent=2)+'\n');print('Prepared primary bootstrap after verified candidate64 prerequisites; no service/model changes')
if __name__=='__main__':prepare()
