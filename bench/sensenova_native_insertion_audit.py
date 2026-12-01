"""Independent exact-document/operation-result audit for the seven insertion routes."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import ornith_full as host
from sensenova_pi_native_qualification import native_result
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);args=ap.parse_args()
    plan=json.loads(args.plan.read_text());pool=ROOT/plan['results_dir'];out=pool/'verification.json';assert not out.exists()
    assert (pool/'plan.json').read_bytes()==args.plan.read_bytes()
    for f,h in {**plan['source_sha256'],**plan['fixture_sha256']}.items():assert sha(ROOT/f)==h,f
    assert sha(plan['binary'])==plan['binary_sha256']
    rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
    expected=plan['conditions']['forced-safe-routed'];assert len(expected)==7
    assert [r['raw']['task_id'] for r in rows]==expected[:len(rows)]
    review=json.loads((pool/'completion_review.json').read_text());assert review['raw_sha256']==sha(pool/'raw.jsonl')
    assert [c['task_id'] for c in review['cases']]==expected[:len(rows)]
    cases=[];requests=0
    for r,v in zip(rows,review['cases'],strict=True):
        raw=r['raw'];task=host.load_tasks()[raw['task_id']];before=host.read_text(ROOT/task['fixture']);after=raw['final_document']
        outcome,detail=host.grade_row(task,raw,before,after);assert (outcome,detail)==(r['grade']['outcome'],r['grade']['detail'])
        assert sha(ROOT/task['fixture'])==raw['initial_sha256'] and hashlib.sha256(after.encode()).hexdigest()==raw['final_sha256']
        result=native_result(raw)
        if result:
            assert result==r['native_completion'] and result['name']=='list_append_target' and result['details']['hash']==raw['final_sha256']
            bound=result['details']['resolvedArguments'];quoted=lambda x:json.dumps(x,ensure_ascii=False)
            location='after '+quoted(bound['after'])+' in' if 'after' in bound else 'at the end of'
            expected_text='Applied: inserted '+quoted(bound['text'])+' '+location+' list '+quoted(bound['list']['heading'])+' (ordinal '+str(bound['list']['ordinal'])+').'
            assert result['text']==expected_text
        for request in raw['provider_requests']:
            requests+=1;p=request['payload'];assert request['tools']==['list_append_target']
            for k,value in {'model':'sensenova-loop-9b-q8','seed':plan['seed'],'max_tokens':4096,'temperature':1.0,'top_p':0.95,'top_k':0,'min_p':0}.items():assert p[k]==value,k
            assert p['chat_template_kwargs']['enable_thinking'] is False
        assert all(json.loads(c['function']['arguments'])=={} for c in raw['tool_calls'] if c['function']['name']=='list_append_target')
        passed=outcome=='correct' and result is not None and v['resolved'] and v['accurate_claims'] and not r['surface_errors'] and not r['isolation_refusals'] and not raw.get('error')
        cases.append({'task_id':task['id'],'pass':passed,'factual_reply':v['accurate_claims'],'native_completion':result is not None,'correct_document':outcome=='correct'})
    checks=json.loads((pool/'post_mutation_checks.json').read_text());assert all(c['report']['status']=='clean' for c in checks)
    props=json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props'));assert all(props.get(k)==v for k,v in plan['runtime_signature'].items())
    assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/slots')))
    report={'model_requests':0,'family_gate':len(cases)==7 and all(c['pass'] for c in cases),'completed':len(cases),'planned':7,'cases':cases,
            'provider_requests_verified':requests,'post_mutation_checks':len(checks),'source_fixture_binary_saved_plan_pins_match':True,'runtime_unchanged':True,'server_idle':True,
            'raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha(__file__)}
    out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
