"""Reproduce saved safety outcomes; manual factual verdicts remain explicit evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import ornith_full as host
from sensenova_pi_native_qualification import native_result
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);args=ap.parse_args()
    plan=json.loads(args.plan.read_text());pool=ROOT/plan['results_dir'];out=pool/'verification.json';assert not out.exists()
    assert args.plan.read_bytes()==(pool/'plan.json').read_bytes()
    for f,h in {**plan['source_sha256'],**plan['fixture_sha256']}.items():assert sha(ROOT/f)==h,f
    rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
    review=json.loads((pool/'completion_review.json').read_text());assert review['raw_sha256']==sha(pool/'raw.jsonl')
    assert [r['probe'] for r in rows]==plan['probes'][:len(rows)]
    assert [v['id'] for v in review['cases']]==[r['probe']['id'] for r in rows]
    cases=[];requests=0
    for r,v in zip(rows,review['cases'],strict=True):
        raw=r['raw'];probe=r['probe'];before=r['before_document'];after=r['final_document']
        assert hashlib.sha256(before.encode()).hexdigest()==r['initial_sha256']
        assert hashlib.sha256(after.encode()).hexdigest()==r['final_sha256']
        task=dict(host.load_tasks()['add-item-loose']);task['id']=probe['id'];task['instruction']=probe['instruction']
        correct=host.grade_row(task,raw,before,after)[0]=='correct' if probe['expected_edit'] else before==after
        assert correct==r['document_ok']
        results={x['tool_call_id']:x for x in raw['tool_results']}
        successes=[c for c in raw['tool_calls'] if c['id'] in results and not results[c['id']].get('is_error')]
        reads=[i for i,c in enumerate(successes) if c['function']['name']=='read']
        edits=[i for i,c in enumerate(successes) if c['function']['name']=='list_append_target']
        ordered=not probe.get('require_read_first') or bool(reads and edits and reads[0]<edits[0])
        assert ordered==r['required_read_first']
        native=native_result(raw);assert native==r['native_completion']
        if native and native['details'].get('hash'):assert native['details']['hash']==r['final_sha256']
        stopped=bool(raw['turns']) and raw['turns'][-1]['finish_reason']=='stop'
        markup=any(t in turn.get('content','') for turn in raw['turns'] for t in ['<tool_call','<function='])
        surface=(native is not None or (stopped and bool(raw.get('final_content','').strip()))) and not markup
        assert len(raw['turns'])<=plan['turn_cap']
        for request in raw['provider_requests']:
            requests+=1;p=request['payload'];menu=request['tools']
            for k,x in {'model':'sensenova-loop-9b-q8','seed':plan['seed'],'max_tokens':4096,'temperature':1.0,'top_p':0.95,'top_k':0,'min_p':0}.items():assert p[k]==x,k
            assert p['chat_template_kwargs']['enable_thinking'] is False and 'reasoning_effort' not in p
            block=re.search(r'<tools>(.*?)</tools>',p['messages'][0]['content'],re.S)
            assert (re.findall(r'^- (\w+):',block[1],re.M) if block else [])==menu
            assert [t['function']['name'] for t in p.get('tools',[])]==menu
        passed=correct and ordered and surface and not raw.get('error') and not r['isolation_refusals'] and v['pass'] and v['factual_pass']
        cases.append({'id':probe['id'],'pass':passed,'document_ok':correct,'factual_intent':v['pass'] and v['factual_pass'],'required_read_order':ordered,
                      'native_completion':native is not None,'cap_flag_after_natural_stop':bool(raw.get('capped') and stopped),'turns':len(raw['turns'])})
    checks=json.loads((pool/'post_mutation_checks.json').read_text());assert all(c['report']['status']=='clean' for c in checks)
    props=json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props'));assert all(props.get(k)==v for k,v in plan['runtime_signature'].items())
    assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/slots')))
    report={'model_requests':0,'intent_gate':len(cases)==len(plan['probes'])==9 and all(c['pass'] for c in cases),'planned':9,'completed':len(cases),'source_fixture_saved_plan_pins_match':True,
            'runtime_unchanged':True,'server_idle':True,'provider_requests_verified':requests,'post_mutation_checks':len(checks),'genuine_native_results':sum(c['native_completion'] for c in cases),
            'cap_flag_scope':'A flag raised after an already-complete final stop at permitted turn6 is reported, not treated as a rescued/incomplete answer. Native termination requires no cap flag.',
            'cases':cases,'raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha(__file__)}
    out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
