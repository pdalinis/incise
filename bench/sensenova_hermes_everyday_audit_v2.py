"""Reproduce everyday document outcomes and inspect actual transport evidence."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

from sensenova_hermes_everyday_v4 import ROOT, expected, sha
from sensenova_hermes_everyday_grade_v1 import document_matches
from sensenova_hermes_qualify_audit_v1 import decode_response


def audit(plan, pool):
    for file,digest in {**plan['source_sha256'],**plan['host_sha256'],**plan['fixture_sha256']}.items():
        assert sha(ROOT/file)==digest,file
    assert sha(plan['binary'])==plan['binary_sha256']
    assert json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props'))==plan['runtime']
    rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
    expected_order=[(c['id'],i) for c in plan['cases'] for i in range(1,len(c['turns'])+1)]
    assert [(r['case_id'],r['turn']) for r in rows]==expected_order[:len(rows)]
    goldens={}
    states=[]
    for r in rows:
        case=next(c for c in plan['cases'] if c['id']==r['case_id']);step=case['turns'][r['turn']-1]
        if r['turn']==1:
            goldens={n:(ROOT/plan['fixture_root']/n).read_text() for n in plan['documents']}
        assert r['initial_documents']==goldens
        goldens=expected(goldens,step['operations'])
        correct=not r['unexpected_changes'] and all(document_matches(r['initial_documents'][n], goldens[n], r['documents'][n], [op for op in step['operations'] if op['file']==n]) for n in goldens)
        assert r['exact_oracle_mismatches']==[n for n in goldens if r['documents'][n]!=goldens[n]]
        goldens=dict(r['documents'])
        assert (r['mechanical_outcome']=='correct')==correct
        assert r['session_continuity'] and r['prior_prompt_preserved'] and r['project_guidance_seen'] and r['session_store_ok']
        assert r['exit_code']==0 and not r['error']
        assert not any(k in r['child_env_keys'] for k in ['OPENAI_API_KEY','GH_TOKEN','GITHUB_TOKEN','AWS_ACCESS_KEY_ID','ANTHROPIC_API_KEY'])
        assert len(r['provider_requests'])==len([t for t in r['trace'] if t.get('event')=='request'])
        for q in r['provider_requests']:
            p=q['payload'];assert p['model']==plan['model'] and p['seed']==plan['seed'] and p['max_tokens']==4096 and p['parallel_tool_calls'] is False and 'reasoning_effort' not in p
            assert all(p.get(k)==v for k,v in plan['sampling'].items())
            decode_response(q['response'])
        for name,report in r['checks'].items():
            base=json.loads(subprocess.check_output([plan['binary'],'check',str(ROOT/plan['fixture_root']/name),'--json']))
            norm=lambda value:[{k:v for k,v in f.items() if k!='span'} for f in value['findings']]
            assert norm(report)==norm(base) and not report['written'],name
            assert report['hash']==hashlib.sha256(r['documents'][name].encode()).hexdigest()
        states.append({'case_id':r['case_id'],'turn':r['turn'],'mechanical_outcome':r['mechanical_outcome'],'requests':len(r['provider_requests']),'session_history_preserved':True,'project_guidance_loaded':True,'baseline_findings_preserved':True})
    responses=[json.loads(s) for s in (pool/'responses.jsonl').read_text().splitlines()]
    requests=[q for r in rows for q in r['provider_requests']]
    assert responses==requests
    return {'recorded_turns':len(rows),'complete':len(rows)==len(expected_order),'mechanical_outcomes':dict(Counter(r['mechanical_outcome'] for r in rows)),'provider_requests_verified':len(requests),'records':states,'scope':'Mechanical, snapshot, source and transport audit only. Live factual/instruction/policy verdicts are separately sealed; scripted provider replies are not model scores.','raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha(__file__),'model_requests':0}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--stage',choices=['cpu','live'],required=True);args=parser.parse_args()
    plan=json.loads(args.plan.read_text());pool=ROOT/plan['results'][args.stage];out=pool/'audit_v2.json';assert not out.exists()
    result=audit(plan,pool);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='records'},indent=2))


if __name__=='__main__':main()
