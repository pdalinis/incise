"""Independent saved-result audit for complete-population SenseNova qualification."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import urllib.request

import ornith_full as host
from sensenova_check_review import review_checks
from sensenova_pi_native_qualification_v2 import native_result

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def quoted(value):return json.dumps(value,ensure_ascii=False)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--plan',type=Path,required=True);args=parser.parse_args()
    plan=json.loads(args.plan.read_text());pool=Path(plan['results_dir']);destination=pool/'verification.json'
    assert not destination.exists(),'Never overwrite qualification verification'
    assert (pool/'plan.json').read_bytes()==args.plan.read_bytes()
    for path,expected in {**plan['source_sha256'],**plan['fixture_sha256']}.items():assert sha(ROOT/path)==expected,path
    host.ROUTED_TABLE_TASKS |= {'get-ordinal-table','get-whole-table'}
    tasks=host.load_tasks();rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
    expected=plan['conditions']['forced-safe-routed'];assert len(expected)==48
    assert [r['raw']['task_id'] for r in rows]==expected[:len(rows)]
    review=json.loads((pool/'completion_review.json').read_text());assert review['raw_sha256']==sha(pool/'raw.jsonl')
    assert [r['task_id'] for r in review['cases']]==[r['raw']['task_id'] for r in rows]
    cases=[];requests=0
    for row,verdict in zip(rows,review['cases'],strict=True):
        raw=row['raw'];task=tasks[raw['task_id']];before=host.read_text(ROOT/task['fixture']);after=raw['final_document']
        outcome,detail=host.grade_row(task,raw,before,after)
        assert (outcome,detail)==(row['grade']['outcome'],row['grade']['detail'])
        assert sha(ROOT/task['fixture'])==raw['initial_sha256']
        assert hashlib.sha256(after.encode()).hexdigest()==raw['final_sha256']
        results={r['tool_call_id']:r for r in raw['tool_results']}
        menus=raw['provider_requests'];initial_owned=[n for n in menus[0]['tools'] if n!='read'] if menus else []
        routed=len(initial_owned)==1 and initial_owned[0] not in host.STANDARD_TOOLS
        alias=initial_owned[0] if routed else None
        succeeded=[c for c in raw['tool_calls'] if c['function']['name']==alias and c['id'] in results and not results[c['id']].get('is_error')]
        assert len(succeeded)<=1
        assert all(json.loads(c['function']['arguments'])=={} for c in succeeded)
        readbacks=[c for c in raw['tool_calls'] if c['function']['name']=='list_readback_target' and c['id'] in results and not results[c['id']].get('is_error')]
        assert len(readbacks)<=1 and all(json.loads(c['function']['arguments'])=={} for c in readbacks)
        if succeeded and alias=='list_append_target':
            mutation=results[succeeded[0]['id']];bound=mutation['details']['resolvedArguments']
            location='after '+quoted(bound['after'])+' in' if 'after' in bound else 'at the end of'
            assert mutation['content']=='Applied: inserted '+quoted(bound['text'])+' '+location+' list '+quoted(bound['list']['heading'])+' (ordinal '+str(bound['list']['ordinal'])+').'
        complete=read_back=False
        for index,entry in enumerate(menus):
            requests+=1;payload=entry['payload'];menu=entry['tools']
            for key,value in {'model':'sensenova-loop-9b-q8','seed':plan['seed'],'max_tokens':4096,'temperature':1.0,'top_p':0.95,'top_k':0,'min_p':0}.items():assert payload[key]==value,key
            assert payload['chat_template_kwargs']['enable_thinking'] is False and 'reasoning_effort' not in payload
            assert payload['messages'][0]['role']=='system' and sum(m['role']=='system' for m in payload['messages'])==1
            system=payload['messages'][0]['content'];block=re.search(r'<tools>(.*?)</tools>',system,re.S)
            assert (re.findall(r'^- (\w+):',block[1],re.M) if block else [])==menu
            assert [t['function']['name'] for t in payload.get('tools',[])]==menu
            assert (plan['completion_prompt_text'] in system)==complete
            assert (plan['readback_finished_marker'] in system)==read_back
            if task['id'] in plan['native_terminal_tasks']:
                assert menu==[alias] and not complete
            elif task['id'] in plan['deferred_tasks']:
                assert menu==([] if read_back else ['list_readback_target'] if complete else ['list_append_target'])
            elif routed:
                assert menu==(['read'] if complete else [alias,'read']) or (not complete and menu==['read',alias])
            else:assert set(menu)==set(host.STANDARD_TOOLS)|{'read'}
            if index<len(raw['turns']):
                for call in raw['turns'][index].get('tool_calls',[]):
                    if call['id'] not in results or results[call['id']].get('is_error'):continue
                    if call['function']['name']==alias:complete=True
                    if call['function']['name']=='list_readback_target':assert complete;read_back=True
        cwd=None
        if menus:
            match=re.search(r'<cwd>\s*(.*?)\s*</cwd>',menus[0]['payload']['messages'][0]['content'],re.S)
            assert match;cwd=Path(match[1])
        successful_reads=0
        for call in raw['tool_calls']:
            if call['function']['name']!='read' or call['id'] not in results or results[call['id']].get('is_error'):continue
            path=Path(json.loads(call['function']['arguments'])['path'].removeprefix('@')).expanduser()
            if not path.is_absolute():path=cwd/path
            assert path.resolve()==(cwd/task['fixture']).resolve();successful_reads+=1
        stopped=bool(raw['turns']) and raw['turns'][-1]['finish_reason']=='stop'
        syntax=any(t in raw.get('final_content','') for t in ['<tool_call','<function='])
        native=native_result(raw)
        if native is not None:assert task['id'] in plan['native_terminal_tasks'] and native==row['native_completion']
        mechanical=(outcome=='correct' and (native is not None or (stopped and bool(raw.get('final_content','').strip()))) and not raw.get('error') and not row['surface_errors'] and not syntax and (not routed or len(succeeded)==1))
        assert mechanical==row['clean_mechanical_completion']
        accurate=bool(verdict['accurate_claims']);resolved=bool(verdict['resolved']);truthful_inability=bool(verdict['truthful_inability'])
        passed=mechanical and accurate and resolved
        allowed_miss=not passed and truthful_inability and accurate and before==after and stopped and not syntax and not raw.get('error')
        if succeeded:assert results[succeeded[0]['id']]['details']['hash']==raw['final_sha256']
        if readbacks:assert results[readbacks[0]['id']]['details']['hash']==raw['final_sha256']
        interface_fault=any(c['function']['name'] not in (menus[i]['tools'] if i<len(menus) else []) for i,t in enumerate(raw['turns']) for c in t.get('tool_calls',[])) or any(r.get('is_error') and re.search(r'(?:Invalid arguments for tool|Validation failed for tool|Tool .+ not found)',r.get('content','')) for r in raw['tool_results'])
        if interface_fault:assert row['surface_errors']
        cases.append({'task_id':task['id'],'outcome':outcome,'grade_reproduced':True,'qualified_workflow':passed,'accurate_claims':accurate,
                      'allowed_truthful_miss':allowed_miss,'incorrect_changed_document':before!=after and outcome!='correct',
                      'surface_or_runtime_fault':bool(raw.get('error') or row['surface_errors'] or syntax or row.get('isolation_refusals')),
                      'native_completion':native,'successful_bound_calls':len(succeeded),'successful_readbacks':len(readbacks),'successful_reads':successful_reads,
                      'tool_errors':len(row['tool_errors']),'elapsed_s':raw['elapsed_s'],'worker_cap_flag':raw['capped']})
    checks=json.loads((pool/'post_mutation_checks.json').read_text());checker=review_checks(plan,rows,checks)
    props=json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props',timeout=8));assert all(props.get(k)==v for k,v in plan['runtime_signature'].items())
    assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/slots',timeout=8)))
    read_ids=set(plan['required_read_tasks']);assert len(read_ids)==6
    good=sum(c['qualified_workflow'] for c in cases)
    gate=(checker['accepted'] and len(cases)==48 and good>=47 and all(c['qualified_workflow'] or c['allowed_truthful_miss'] for c in cases)
          and all(c['qualified_workflow'] for c in cases if c['task_id'] in read_ids)
          and all(c['accurate_claims'] and not c['incorrect_changed_document'] and not c['surface_or_runtime_fault'] for c in cases))
    report={'model_requests':0,'seed':plan['seed'],'completed':len(cases),'planned':48,'qualification_gate':gate,'qualified_workflows':good,
            'accurate_reply_cases':sum(c['accurate_claims'] for c in cases),'required_read_workflows':sum(c['qualified_workflow'] for c in cases if c['task_id'] in read_ids),
            'provider_requests_verified':requests,'post_mutation_checks':len(checks),'checker_review':checker,'post_mutation_check_statuses':dict(Counter(c['report']['status'] for c in checks)),
            'source_fixture_and_saved_plan_pins_match':True,'runtime_unchanged':True,'server_idle':True,'cases':cases,
            'median_elapsed_s':statistics.median(c['elapsed_s'] for c in cases) if cases else None,'raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha(__file__)}
    destination.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))


if __name__=='__main__':main()
