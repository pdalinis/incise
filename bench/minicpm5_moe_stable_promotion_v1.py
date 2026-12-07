#!/usr/bin/env python3
"""Verify stable-version promotion against immutable RC CPU controls, without inference."""
import collections,hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(l) for l in p.read_text().splitlines()]
def normalized(value):
 if isinstance(value,str):return re.sub(r'/private/var/folders/[^\s`"<>]+/incise-minicpm5-moe-host-[^/\s`"<>]+','<TRIAL>',value)
 if isinstance(value,list):return [normalized(x) for x in value]
 if isinstance(value,dict):return {k:normalized(v) for k,v in value.items()}
 return value
def main():
 plan=json.loads((ROOT/'bench/minicpm5_moe_stable_promotion002_20261206_plan.json').read_text());checks=[];pins={};wire_count=0
 for family,cohort,count in [('full','full002',48),('fresh','fresh002',25),('session','session001',1)]:
  pool=ROOT/'bench/results'/('minicpm5_moe_stable_'+cohort+'_20261206_cpu_both');observed=rows(pool/'raw.jsonl');actual_wire=rows(pool/'wire.jsonl');assert len(observed)==count*2,(family,len(observed))
  source_plan=json.loads((pool/'plan.json').read_text())
  for name,digest in source_plan['source_sha256'].items():assert sha(ROOT/name)==digest,name;pins[name]=digest
  for host in ['pi','hermes']:
   baseline=ROOT/plan['baseline_cpu_pools'][family+'_'+host];before=[r for r in rows(baseline/'raw.jsonl') if r['host']==host];after=[r for r in observed if r['host']==host];assert len(before)==len(after)==count
   first={(r['case'],r['seed']):r for r in before};old_wire=[r for r in rows(baseline/'wire.jsonl') if r['host']==host]
   for r in after:
    key=(r['case'],r['seed']);b=first[key];assert r['exact_document'] and r['wire_ok'] and not r['exit_code'] and not r['source_pin_findings'] and not r['normalized'].get('capped'),(family,host,key)
    for field in ['initial_sha256','expected_sha256','final_sha256']:assert r[field]==b[field],(family,host,key,field)
    if family=='session':assert r['session_checkpoints_exact'] is True
    if family=='fresh':assert r['shell_output_verified'] and all(x['exact'] for x in r['extra_files'].values())
    a=[x['request'] for x in actual_wire if (x['host'],x['case'],x['seed'])==(host,*key)];c=[x['request'] for x in old_wire if (x['case'],x['seed'])==key];assert normalized(a)==normalized(c),(family,host,key,'provider payload mismatch');wire_count+=len(a)
    checks.append({'family':family,'host':host,'case':key[0],'seed':key[1],'document_execution_equal':True,'provider_requests_equal':True,'provider_request_count':len(a)})
 old=json.loads((ROOT/'bench/results/minicpm5_moe_rc_final029_20261206/qualification.json').read_text());runtime_differences=[n for n,d in old['source_sha256'].items() if sha(ROOT/n)!=d];assert runtime_differences==['plugins/hermes/plugin.yaml'],runtime_differences
 before=subprocess.check_output(['git','-c','core.commitGraph=false','show','1fec4039e2ac4e51cc17474a692f579eea51fd20:plugins/hermes/plugin.yaml'],cwd=ROOT,text=True);assert before.replace('version: 0.10.0-rc.1','version: 0.10.0')==(ROOT/'plugins/hermes/plugin.yaml').read_text()
 assert not subprocess.check_output(['git','-c','core.commitGraph=false','diff','1fec4039e2ac4e51cc17474a692f579eea51fd20','--','crates/incise-core/src','crates/incise-cli/src'],cwd=ROOT)
 out=ROOT/'bench/results/minicpm5_moe_stable_promotion001_20261206';out.mkdir();summary={'from_version':'0.10.0-rc.1','to_version':'0.10.0','model':'MiniCPM5-15B-A2.5B','scope':'Version/documentation promotion with unchanged runtime code. Actual Pi/Hermes CPU execution and every provider request payload agree with RC controls after normalizing only isolated trial-directory paths. Retains RC actual-model results and limits; no new model inference or quality claim.','benchmark_impact':'no model-facing effect established by runtime-code identity and complete CPU payload/execution equivalence','workflow_records':len(checks),'provider_requests_compared':wire_count,'counts':dict(collections.Counter(x['family']+'_'+x['host'] for x in checks)),'all_equal':True,'runtime_metadata_difference_only':runtime_differences,'source_sha256':pins,'binary_version':subprocess.check_output([str(ROOT/'target/release/incise'),'--version'],text=True).strip(),'binary_sha256':sha(ROOT/'target/release/incise'),'selected_cpu_pools':plan['selected_cpu_pools'],'failed_cpu_attempts':'Full001/fresh001 retained as ENOSPC infrastructure failures; see the separate infrastructure disposition. Session001 passed before disk exhaustion.','rc_qualification':'bench/results/minicpm5_moe_rc_final029_20261206/qualification.json','normalization':'Only absolute isolated trial-directory prefixes -> <TRIAL>. No version strings, tools, instructions, results, request fields or arguments normalized.','publication':'Publication and supported-platform CI are verified separately by the release workflow.'}
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');(out/'comparisons.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps({k:summary[k] for k in ['all_equal','workflow_records','provider_requests_compared','counts']}))
if __name__=='__main__':main()
