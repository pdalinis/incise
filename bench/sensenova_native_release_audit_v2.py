"""Aggregate all frozen full-population seeds without hiding retries or failed turns."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import urllib.request
from sensenova_check_review import review_checks
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',type=Path,default=ROOT/'bench/sensenova_loop_9b_q8_native_qualification_manifest_v2_20261130.json');args=ap.parse_args()
    manifest_path=args.manifest
    manifest=json.loads(manifest_path.read_text());assert [p['seed'] for p in manifest['plans']]==[79,97,113]
    destination=ROOT/'bench/results/sensenova_loop_9b_q8_native_qualification_summary_v2_20261130.json';assert not destination.exists()
    seeds=[];all_rows=[];native=0;checks=0;natural_cap_flags=0;runtime_faults=[]
    for entry in manifest['plans']:
        file=ROOT/entry['plan'];assert sha(file)==entry['sha256'];plan=json.loads(file.read_text());pool=ROOT/plan['results_dir']
        assert (pool/'plan.json').read_bytes()==file.read_bytes()
        for f,h in {**plan['source_sha256'],**plan['fixture_sha256']}.items():assert sha(ROOT/f)==h,f
        assert sha(plan['binary'])==plan['binary_sha256']
        verified=json.loads((pool/'verification.json').read_text());assert verified['qualification_gate'] and verified['completed']==48
        assert verified['raw_sha256']==sha(pool/'raw.jsonl')
        review=json.loads((pool/'completion_review.json').read_text());assert review['raw_sha256']==verified['raw_sha256']
        rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert len(rows)==48
        assert [r['raw']['task_id'] for r in rows]==plan['conditions']['forced-safe-routed']
        assert [c['task_id'] for c in review['cases']]==plan['conditions']['forced-safe-routed']
        for row in rows:
            raw=row['raw'];task=raw['task_id'];fault=[]
            if raw.get('error'):fault.append('session_error')
            if any(t.get('error') or t['finish_reason'] in ['error','aborted'] for t in raw['turns']):fault.append('failed_or_aborted_provider_turn')
            if len(raw['provider_requests'])!=len(raw['turns']):fault.append('unexplained_provider_retry_or_missing_turn')
            for i,t in enumerate(raw['turns']):
                menu=raw['provider_requests'][i]['tools'] if i<len(raw['provider_requests']) else []
                if any(c['function']['name'] not in menu for c in t.get('tool_calls',[])):fault.append('inactive_tool_call')
            if any(r.get('is_error') and re.search(r'(?:Invalid arguments for tool|Validation failed for tool|Tool .+ not found)',r.get('content','')) for r in raw['tool_results']):fault.append('sdk_argument_or_tool_interface_fault')
            if row['surface_errors'] or row.get('isolation_refusals'):fault.append('surface_or_isolation_fault')
            if fault:runtime_faults.append({'seed':entry['seed'],'task_id':task,'faults':fault})
            if row.get('native_completion'):native+=1
            if raw.get('capped'):
                assert raw['turns'][-1]['finish_reason']=='stop' and not raw.get('error') and len(raw['turns'])<=6
                natural_cap_flags+=1
        all_rows.extend(rows)
        post=json.loads((pool/'post_mutation_checks.json').read_text());checker=review_checks(plan,rows,post);assert checker['accepted'];checks+=len(post)
        seeds.append({'seed':entry['seed'],'completed':48,'qualified_workflows':verified['qualified_workflows'],'required_read_workflows':verified['required_read_workflows'],
                      'qualification_gate':True,'checker_clean':checker['clean'],'preserved_info_reports':len(checker['preserved_informational_reports']),'raw_sha256':verified['raw_sha256'],'verification_sha256':sha(pool/'verification.json'),'review_sha256':sha(pool/'completion_review.json')})
    gate=not runtime_faults and all(s['qualification_gate'] and s['qualified_workflows']>=47 and s['required_read_workflows']==6 for s in seeds)
    assert len(all_rows)==144
    times=[r['raw']['elapsed_s'] for r in all_rows]
    props=json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props'));assert all(props.get(k)==v for k,v in plan['runtime_signature'].items())
    assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/slots')))
    summary={'model_requests':0,'release_version':'0.8.0','release_gate':gate,'completed':144,'qualified_workflows':sum(s['qualified_workflows'] for s in seeds),
             'required_read_workflows':sum(s['required_read_workflows'] for s in seeds),'genuine_native_completions':native,'post_mutation_checks':checks,'clean_check_reports':sum(s['checker_clean'] for s in seeds),'preserved_explicit_information_reports':sum(s['preserved_info_reports'] for s in seeds),
             'failed_turn_or_retry_audit':runtime_faults,'natural_stop_cap_flags':natural_cap_flags,'source_fixture_binary_and_all_frozen_plan_pins_match':True,
             'runtime_unchanged':True,'server_idle':True,'seeds':seeds,'median_elapsed_s':statistics.median(times),'min_elapsed_s':min(times),'max_elapsed_s':max(times),
             'scope':'Same48 frozen tasks across three fresh seeds. Actual native executor results are distinct from model-written summary accuracy. ExactSenseNova Q8/Pi1.7 explicit safe-routed, restricted fixture/tool composition. Auto, unrestricted contexts, other model identities and Hermes remain unqualified. Single unblinded human factual reviewer; independent mechanical audits are not independent human adjudication.',
             'manifest_sha256':sha(manifest_path),'auditor_sha256':sha(__file__)}
    destination.write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
