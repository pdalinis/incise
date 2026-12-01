"""Replay a stopped diagnostic without turning runtime failures into passes."""
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request
from sensenova_hermes_everyday_v4 import ROOT, expected, sha
from sensenova_hermes_everyday_grade_v1 import document_matches
from sensenova_hermes_qualify_audit_v1 import decode_response


def audit(pool):
    plan = json.loads((pool/'plan.json').read_text())
    for file, digest in {**plan['source_sha256'], **plan['host_sha256'], **plan['fixture_sha256']}.items():
        assert sha(ROOT/file) == digest, file
    assert sha(plan['binary']) == plan['binary_sha256']
    assert json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props')) == plan['runtime']
    rows = [json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
    order = [(c['id'], i) for c in plan['cases'] for i in range(1, len(c['turns'])+1)]
    assert [(r['case_id'], r['turn']) for r in rows] == order[:len(rows)]
    observations, requests = [], []
    for r in rows:
        case = next(c for c in plan['cases'] if c['id'] == r['case_id'])
        step = case['turns'][r['turn']-1]
        if r['turn'] == 1:
            previous = {name:(ROOT/plan['fixture_root']/name).read_text() for name in plan['documents']}
        assert r['initial_documents'] == previous
        golden = expected(previous, step['operations'])
        correct = not r['unexpected_changes'] and all(document_matches(previous[n], golden[n], r['documents'][n], [op for op in step['operations'] if op['file']==n]) for n in golden)
        assert (r['mechanical_outcome'] == 'correct') == correct
        assert r['exact_oracle_mismatches'] == [n for n in golden if golden[n] != r['documents'][n]]
        previous = r['documents']
        deviations, fallback_requests = [], 0
        for q in r['provider_requests']:
            requests.append(q)
            expected_wire = {'model':plan['model'], 'seed':plan['seed'], 'max_tokens':4096, 'parallel_tool_calls':False, **plan['sampling']}
            missing = [k for k,v in expected_wire.items() if q['payload'].get(k) != v]
            assert q['response']['status'] == 200
            if missing:
                deviations.append({'index':q['index'], 'fields':missing})
            if any(line.startswith('data: ') for line in q['response']['body'].splitlines()):
                decode_response(q['response'])
            else:
                fallback_requests += 1
                assert set(missing) == {'seed', 'max_tokens', 'parallel_tool_calls'}
                assert q is r['provider_requests'][-1]
                body = json.loads(q['response']['body'])
                assert body['choices'][0]['message']['content'] == r['final_content']
        assert r['wire_ok'] == (not deviations)
        assert r['session_continuity'] and r['prior_prompt_preserved'] and r['project_guidance_seen'] and r['session_store_ok']
        traced = len([t for t in r['trace'] if t.get('event')=='request'])
        assert len(r['provider_requests']) - traced == fallback_requests
        for name, report in r['checks'].items():
            base = json.loads(subprocess.check_output([plan['binary'],'check',str(ROOT/plan['fixture_root']/name),'--json']))
            normalize = lambda value:[{k:v for k,v in f.items() if k!='span'} for f in value['findings']]
            assert normalize(report) == normalize(base) and not report['written']
            assert report['hash'] == hashlib.sha256(r['documents'][name].encode()).hexdigest()
        observations.append({'case_id':r['case_id'],'turn':r['turn'],'document_correct':correct,'cli_exit_code':r['exit_code'],'wire_ok':r['wire_ok'],'wire_deviations':deviations,'provider_requests':len(r['provider_requests']),'plugin_traced_requests':traced,'untraced_nonstream_fallback_requests':fallback_requests})
    assert requests == [json.loads(line) for line in (pool/'responses.jsonl').read_text().splitlines()]
    return {'recorded_turns':len(rows),'unattempted_turns':len(order)-len(rows),'document_correct_turns':sum(o['document_correct'] for o in observations),'clean_runtime_and_wire_turns':sum(o['cli_exit_code']==0 and o['wire_ok'] for o in observations),'provider_requests':len(requests),'observations':observations,'raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha(__file__),'promotion':'Held. Correct documents do not erase CLI/protocol or instruction failures.','scope':'Replay/source/transport verification of a stopped diagnostic; not a successful qualification. Zero new model requests.'}


if __name__ == '__main__':
    pool = ROOT/'bench/results/sensenova_hermes_everyday_v4_20261201_live'
    out = pool/'failure_audit_v1.json'
    assert not out.exists()
    result = audit(pool)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
