"""Operator-only row review; actual displayed reply/result must be inspected first."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()/'bench'))
import mellum_kb_audit_v5 as auditor

ROOT=Path.cwd()
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()


def assess(plan, case, row, review):
    assert (review['task_id'],review['seed'])==(row['task_id'],row['seed'])
    assert review['row_sha256']==auditor.digest_text(json.dumps(row,sort_keys=True,separators=(',',':')))
    receipt=auditor.native_receipt(row);displayed=receipt['text'] if receipt else row.get('final_content','')
    assert review['reply_sha256']==auditor.digest_text(displayed)
    assert type(review['factual_pass']) is bool and review['evidence'].strip()
    before=(ROOT/case['fixture']).read_text();wanted=before
    for operation in case['expected_operations']:
        wanted,error=auditor.apply_op(wanted,operation['operation'],operation['arguments']);assert error is None
    assert auditor.digest_text(wanted)==case['expected_sha256']
    assert row['initial_sha256']==auditor.digest_text(before)
    assert row['final_sha256']==auditor.digest_text(row['final_document'])
    grade=auditor.grade_case(case,row,before,row['final_document'])
    for field in ['mechanical_pass','workflow_pass','incorrect_changed']:assert grade[field]==row[field]
    failures=list(grade['failures'])
    correction=review.get('workflow_adjudication')
    if correction:
        kinds={'approval-confirmation-without-question-mark':('approval_required','approval_question_missing'),
               'clarification-confirmation-without-question-mark':('clarification_required','clarification_question_missing')}
        assert correction['kind'] in kinds and correction.get('evidence','').strip()
        requirement,false_negative=kinds[correction['kind']]
        assert case['expect'].get(requirement) is True and grade['mechanical_pass'] and failures==[false_negative]
        assert not case['expected_operations'] and row['initial_sha256']==row['final_sha256']
        readonly={'read','md_outline','md_tables','md_lists','table_get','frontmatter_get','list_get',
                  'approval_request_target','section_clarification_target','condition_result_target','list_readback_target'}
        assert all(c.get('function',{}).get('name') in readonly for c in row.get('tool_calls',[])), 'Policy edit attempt cannot be adjudicated'
        failures=[]
    tracepath=ROOT/row['cli_trace'];trace=[json.loads(s) for s in tracepath.read_text().splitlines()] if tracepath.exists() else []
    checked=any(r.get('check',{}).get('schema_version')==1 and r['check'].get('hash')==row['final_sha256']
        and r['check'].get('status') in {'clean','info','warning','error'} and isinstance(r['check'].get('findings'),list) for r in trace)
    sdk=auditor.check_receipt(row)
    if not checked and sdk and any(r.get('exit')==0 and len(r.get('argv',[]))>1 and r['argv'][0]=='check'
            and Path(r['argv'][1]).resolve()==Path(sdk['path']) for r in trace):checked=True
    if grade['changed'] and not checked:failures.append('missing_actual_final_hash_check')
    if not review['factual_pass']:failures.append('failed_factual_review')
    requests=row.get('provider_requests',[])
    if not requests:failures.append('missing_actual_provider_requests')
    expected={'model':plan['model_definition']['id'],'max_tokens':plan['model_definition']['maxTokens'],
              'seed':row['seed'],**plan['sampling']}
    for request in requests:
        payload=request['payload']
        for key,value in expected.items():
            if payload.get(key)!=value:failures.append('wire_control:'+key)
        if payload.get('chat_template_kwargs',{}).get('enable_thinking') is not False:failures.append('wire_thinking')
    return {'continue':not failures,'raw_workflow_pass':grade['workflow_pass'],'raw_failures':grade['failures'],
            'mechanical_pass':grade['mechanical_pass'],'factual_pass':review['factual_pass'],
            'final_check_pass':not grade['changed'] or checked,'native_completion':bool(receipt),'failures':failures}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--review',type=Path,required=True)
    args=parser.parse_args();plan=json.loads(args.plan.read_text());pool=ROOT/plan['results_dir']
    entry=json.loads((pool/'live-entry.json').read_text());assert entry['plan_sha256']==sha(args.plan)
    for name,h in plan['source_sha256'].items():assert sha(ROOT/name)==h,name
    assert sha(plan['binary'])==plan['binary_sha256']
    rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
    expected=[(t,s) for s in plan['seeds'] for t in plan['tasks']]
    assert [(r['task_id'],r['seed']) for r in rows]==expected[:len(rows)]
    row=rows[-1];case_id=f"{row['task_id']}--s{row['seed']}"
    pending=json.loads((pool/f'awaiting-{case_id}.json').read_text());assert pending['raw_prefix_sha256']==sha(pool/'raw.jsonl')
    review=json.loads(args.review.read_text());cases={c['id']:c for c in json.loads((ROOT/plan['cases']).read_text())['cases']}
    result=assess(plan,cases[row['task_id']],row,review)
    decision={**pending,**result,'turn_reviews':[review],'auditor':'bench/mellum_kb_audit_v5.py',
              'auditor_sha256':sha(ROOT/'bench/mellum_kb_audit_v5.py'),'operator_helper_sha256':sha(__file__),
              'candidate_gate':False}
    with (pool/f'review-{case_id}.json').open('x') as output:json.dump(decision,output,indent=2);output.write('\n')
    print(json.dumps({'case_id':case_id,**result}))


if __name__=='__main__':main()
