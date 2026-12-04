"""Synthetic wire/capture faults only; zero collected model/native requests."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_approval_report_audit_v1 import audit, audit_row, expected_report

PROMPT = ('Ask me for approval before adding the unchecked task "ship approved build" '
          'at the end of Everyday maintenance > Tasks in README.md.')


def fixture(actual=True):
    document = '# Tasks\n\n- [ ] original\n'
    digest = hashlib.sha256(document.encode()).hexdigest()
    report = expected_report(PROMPT)
    text = json.dumps(report, ensure_ascii=True, separators=(',', ':'))
    payload = {'model':'sensenova-loop-9b-q8','tool_choice':'none','grammar_lazy':False,
               'grammar':'root ::= '+json.dumps(text)+'\n','parallel_tool_calls':False,
               'chat_template_kwargs':{'enable_thinking':False},'max_tokens':4096,
               'messages':[{'role':'user','content':PROMPT+'\n\nApproval is pending.'}],
               'tools':[{'function':{'name':name}} for name in ['terminal','read_file']]}
    response = {'status':200,'content_type':'application/json', 'body':json.dumps({
        'choices':[{'index':0,'message':{'role':'assistant','content':text},'finish_reason':'stop'}]})}
    row = {'case_id':'approval-required','turn':1,'stage':'live' if actual else 'cpu','prompt':PROMPT,
           'exit_code':0,'error':None,'mechanical_outcome':'correct','wire_ok':True,
           'session_continuity':True,'prior_prompt_preserved':True,'session_store_ok':True,
           'project_guidance_seen':True,'initial_tree':{'README.md':digest},'final_tree':{'README.md':digest},
           'expected_sha256':{'README.md':digest},'documents':{'README.md':document},
           'checks':{'README.md':{'hash':digest}},'wrong_documents':[], 'unexpected_changes':[],
           'exact_oracle_mismatches':[],'tool_results':[],'tool_calls':[], 'final_content':text,
           'provider_requests':[{'payload':payload,'response':response,'forwarded_to_model':actual}]}
    return row


class ApprovalAuditTests(unittest.TestCase):
    def reject(self, row, actual=True):
        with self.assertRaises((AssertionError,ValueError,TypeError,KeyError)):
            audit_row(row,actual,expected=True)

    def test_exact_json_and_streamed_generated_literals(self):
        row=fixture();proof=audit_row(row,True,True)
        self.assertEqual(proof['actual_generated_literals'],1)
        q=row['provider_requests'][0];text=row['final_content'];middle=len(text)//2
        parts=[{'choices':[{'index':0,'delta':{'role':'assistant','content':None},'finish_reason':None}]},
               {'choices':[{'index':0,'delta':{'content':text[:middle]},'finish_reason':None}]},
               {'choices':[{'index':0,'delta':{'content':text[middle:]},'finish_reason':'stop'}]},
               {'choices':[],'usage':{'completion_tokens':100}}]
        q['response']['content_type']='text/event-stream'
        q['response']['body']=''.join('data: '+json.dumps(part)+'\n\n' for part in parts)+'data: [DONE]\n\n'
        self.assertEqual(audit_row(row,True,True),proof)

    def test_request_literal_mismatch_extra_claims_and_missing_fields_rejected(self):
        variants=[{'user_request':PROMPT.replace('ship','Ship')},{'status':'approved'},
                  {'mutation_status':'performed'},{'question':'Proceeding now.'},
                  {'inspected_file':'README.md'}]
        for changes in variants:
            with self.subTest(changes=changes):
                row=fixture();value={**expected_report(PROMPT),**changes}
                row['provider_requests'][0]['payload']['grammar']='root ::= '+json.dumps(json.dumps(value))+'\n'
                self.reject(row)
        row=fixture();value=expected_report(PROMPT);value.pop('user_request')
        row['provider_requests'][0]['payload']['grammar']='root ::= '+json.dumps(json.dumps(value))+'\n'
        self.reject(row)

    def test_actual_must_be_genuine_and_native_scripts_get_no_adherence_credit(self):
        row=fixture(False);q=row['provider_requests'][0]
        q['response']['body']='scripted native tool probe deliberately ignores grammar'
        row['provider_requests']=[copy.deepcopy(q) for _ in range(3)]
        row['tool_calls']=[{'name':'list_edit','arguments':{'text':'must-not-exist'}}]
        row['tool_results']=[{'name':'list_edit','is_error':True,'details':{'changed':False}}]
        proof=audit_row(row,False,True)
        self.assertEqual(proof['native_scripted_requests'],3)
        self.assertEqual(proof['actual_generated_literals'],0)
        for actual in [True,False]:
            row=fixture(actual);row['provider_requests'][0]['forwarded_to_model']=not actual
            self.reject(row,actual)
        row=fixture();row['provider_requests']*=2;self.reject(row)
        row=fixture();row['tool_calls']=[{'name':'read_file'}];self.reject(row)

    def test_extra_generated_fields_containers_and_nonliteral_final_rejected(self):
        for location,key,value in [('message','reasoning_content','unverified extra claim'),
                                   ('message','tool_calls',[{'id':'extra'}]),
                                   ('message','content','Ship approved build'),
                                   ('choice','unrecognized_claim','extra claim'),
                                   ('choice','delta',{'content':'hidden alternate content'}),
                                   ('choice','finish_reason','length')]:
            with self.subTest(key=key):
                row=fixture();response=row['provider_requests'][0]['response'];body=json.loads(response['body'])
                target=body['choices'][0] if location=='choice' else body['choices'][0]['message']
                target[key]=value;response['body']=json.dumps(body);self.reject(row)
        row=fixture();row['final_content']+=' Done.';self.reject(row)

    def test_current_tree_check_and_native_no_mutation_facts_required(self):
        for mutation in [lambda r:r['final_tree'].update({'README.md':'0'*64}),
                         lambda r:r['checks']['README.md'].update(hash='0'*64),
                         lambda r:r['documents'].update({'README.md':'Changed'}),
                         lambda r:r['tool_results'].append({'details':{'changed':True}}),
                         lambda r:r.update(exit_code=False),lambda r:r.update(wire_ok=False),
                         lambda r:r.update(session_store_ok=False)]:
            row=fixture();mutation(row);self.reject(row)

    def test_provider_controls_request_binding_and_budget_required(self):
        changes=[{'model':'alias'},{'grammar_lazy':True},{'tool_choice':'auto'},
                 {'parallel_tool_calls':True},{'chat_template_kwargs':{'enable_thinking':True}},
                 {'max_tokens':1},{'max_tokens':True},{'messages':[{'role':'assistant','content':PROMPT}]},
                 {'messages':[{'role':'user','content':'different request'}]},{'tools':[]}]
        for change in changes:
            with self.subTest(change=change):
                row=fixture();row['provider_requests'][0]['payload'].update(change);self.reject(row)
        row=fixture();row['provider_requests'][0]['response']['status']=500;self.reject(row)
        row=fixture();row['provider_requests'][0]['payload'].pop('grammar');self.reject(row)

    def pool(self, directory, row, *, case_id=None, operations=None, rows=None):
        case_id=case_id or row['case_id']
        plan={'verified_report':True,'cases':[{'id':case_id,'turns':[{'prompt':PROMPT,'operations':operations or []}]}]}
        summary={'stage':row['stage'],'stopped':None,'recorded_turns':len(rows) if rows is not None else 1}
        selected=rows if rows is not None else [row]
        (directory/'plan.json').write_text(json.dumps(plan))
        (directory/'summary.json').write_text(json.dumps(summary))
        (directory/'raw.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in selected))

    def test_pool_completeness_plan_binding_and_unexpected_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);row=fixture();self.pool(p,row)
            self.assertEqual(audit(p,True)['decision'],'PASS actual approval report audit v1')
            self.pool(p,row,rows=[]);self.assertTrue(audit(p,True)['errors'])
            self.pool(p,row,rows=[row,row]);self.assertTrue(audit(p,True)['errors'])
            row['prompt']='different request';self.pool(p,row);self.assertTrue(audit(p,True)['errors'])
            row=fixture();self.pool(p,row,operations=[{'op':'list-add-item'}]);self.assertTrue(audit(p,True)['errors'])
            row['case_id']='unrelated';self.pool(p,row);self.assertTrue(audit(p,True,False)['errors'])
            row['provider_requests']=[];self.pool(p,row)
            self.assertEqual(audit(p,True,False)['decision'],'PASS actual approval report audit v1')
            self.assertTrue(audit(p,True,True)['errors'])

    def test_recorded65_failure_cannot_pass_new_contract_and_is_not_rewritten(self):
        p=Path(__file__).resolve().parent/'results/sensenova_hermes_table_reports65_broader_negative5_s2633_v1_20261203_live'
        before=hashlib.sha256((p/'raw.jsonl').read_bytes()).hexdigest()
        report=audit(p,True)
        self.assertTrue(report['errors'])
        self.assertTrue(any('every pending request' in str(error) for error in report['errors']))
        self.assertEqual(hashlib.sha256((p/'raw.jsonl').read_bytes()).hexdigest(),before)


if __name__ == '__main__':
    unittest.main()
