import copy,json,unittest
from mellum_hermes_wire_receipts_v1 import recover
from pathlib import Path

class ReceiptRecoveryTests(unittest.TestCase):
    def test_audit_keeps_nonreceipt_failures_and_raw_rows(self):
        from mellum_hermes_normal_audit_v4 import audit_row as old_audit
        from mellum_hermes_normal_audit_v5 import audit_row as new_audit
        plan = json.loads(Path('bench/mellum_hermes_normal_independent2_v4_20261204_plan.json').read_text())
        rows = [json.loads(line) for line in Path(plan['results']['cpu'], 'raw.jsonl').read_text().splitlines()]
        for original in rows:
            row = copy.deepcopy(original)
            case = next(c for c in plan['cases'] if c['id'] == row['case_id'])
            before = old_audit(row, case, case['turns'][0])
            after = new_audit(row, case, case['turns'][0])
            self.assertEqual(row, original)
            if after['recovered_child_receipts']:
                self.assertEqual(before['failures'], ['missing_actual_child_final_check'])
                self.assertTrue(after['pass'])
                row['exit_code'] = 1
                failed = new_audit(row, case, case['turns'][0])
                self.assertIn('host_exit', failed['failures'])
                self.assertFalse(failed['pass'])
            else:
                self.assertEqual(before, {k: v for k, v in after.items() if k != 'recovered_child_receipts'})

    def test_actual_captures_and_faults(self):
        pool=Path('bench/results/mellum_hermes_normal_independent2_v4_20261204_cpu')
        rows={r['case_id']:r for r in map(json.loads,(pool/'raw.jsonl').read_text().splitlines())}
        checks=[]

        def mutate_wire(row, action):
            event=next(e for e in row['tool_results'] if e['name']=='list_edit')
            prefix=event['content'][:-3]
            texts=[m['content'] for q in row['provider_requests'] for m in q['payload']['messages']
                   if m.get('role')=='tool' and str(m.get('content','')).startswith(prefix)]
            assert len(set(texts))==1
            old=texts[0];new=action(old)
            event['content']=new[:5000]+'...'
            for q in row['provider_requests']:
                for m in q['payload']['messages']:
                    if m.get('role')=='tool' and m.get('content')==old:m['content']=new

        def exercise(name, original, mutation, expected=0):
            row=copy.deepcopy(original);mutation(row);before=copy.deepcopy(row)
            actual=recover(row);assert len(actual)==expected,(name,len(actual));assert row==before,name
            checks.append(name)

        for case in ['errand-prepend--s0','errand-after-child--s0']:
            row=rows[case];exercise(case+' actual complete matched receipt',row,lambda r:None,1)
            event=next(e for e in row['tool_results'] if e['name']=='list_edit')
            wire=next(m for q in row['provider_requests'] for m in q['payload']['messages']
                      if m.get('role')=='tool' and str(m.get('content','')).startswith(event['content'][:-3]))
            call_id=wire['tool_call_id'];hash_value=row['checks']['commons.md']['hash']
            exercise(case+' missing wire',row,lambda r:r.update(provider_requests=[]))
            exercise(case+' wrong native tool',row,lambda r:next(e for e in r['tool_results'] if e['name']=='list_edit').update(name='section_edit'))
            def wrong_args(r):
                call=next(c for c in r['tool_calls'] if c['function']['name']=='list_edit')
                args=json.loads(call['function']['arguments']);args['text']='Wrong item';call['function']['arguments']=json.dumps(args)
            exercise(case+' wrong native arguments',row,wrong_args)
            def wrong_pair(r):
                for q in r['provider_requests']:
                    for m in q['payload']['messages']:
                        if m.get('role')=='tool' and m.get('tool_call_id')==call_id:m['tool_call_id']='missing-call'
            exercise(case+' wrong call/result id',row,wrong_pair)
            def origin_mutation(r,kind):
                for q in r['provider_requests']:
                    if call_id in q['response']['body']:
                        if kind=='status':q['response']['status']=500
                        elif kind=='done':q['response']['body']=q['response']['body'].replace('data: [DONE]','')
                        elif kind=='name':q['response']['body']=q['response']['body'].replace('"name": "tool_call"','"name": "frontmatter_edit"')
                        elif kind=='finish':q['response']['body']=q['response']['body'].replace('"finish_reason": "tool_calls"','"finish_reason": "stop"')
            for kind in ['status','done','name','finish']:
                exercise(case+' invalid origin '+kind,row,lambda r,k=kind:origin_mutation(r,k))
            exercise(case+' wrong check hash',row,lambda r:mutate_wire(r,lambda t:t.replace(hash_value,'f'*64)))
            exercise(case+' missing actual CLI write',row,lambda r:r.update(incise_cli=[]))
            def read_only_cli(r):
                for w in r['incise_cli']:
                    if w.get('check'):w['argv'][0]='check'
            exercise(case+' reader cannot establish mutation',row,read_only_cli)
            def dry_run_cli(r):
                for w in r['incise_cli']:
                    if w.get('check'):w['argv'].append('--dry-run')
            exercise(case+' dry run cannot establish mutation',row,dry_run_cli)
            exercise(case+' mismatched parent status',row,lambda r:r['checks']['commons.md'].update(status='clean'))
            exercise(case+' mismatched parent findings',row,lambda r:r['checks']['commons.md'].update(findings=[]))
            exercise(case+' wrong file path',row,lambda r:mutate_wire(r,lambda t:t.replace('project/commons.md','project/missing.md')))
            exercise(case+' false changed receipt',row,lambda r:mutate_wire(r,lambda t:t.replace('"changed": true','"changed": false')))
            exercise(case+' error event',row,lambda r:next(e for e in r['tool_results'] if e['name']=='list_edit').update(is_error=True))
            exercise(case+' duplicate native result id',row,lambda r:r['tool_calls'].append(copy.deepcopy(next(c for c in r['tool_calls'] if c['function']['name']=='list_edit'))))
            def ambiguous(r):
                origin=next(copy.deepcopy(q) for q in r['provider_requests'] if call_id in q['response']['body'])
                new_id=call_id+'-ambiguous';origin['response']['body']=origin['response']['body'].replace(call_id,new_id)
                r['provider_requests'].insert(-1,origin)
                messages=r['provider_requests'][-1]['payload']['messages']
                assistant=next(copy.deepcopy(m) for m in messages if m.get('role')=='assistant'
                               and any(c.get('id')==call_id for c in m.get('tool_calls',[])))
                for c in assistant['tool_calls']:
                    if c['id']==call_id:c['id']=new_id
                reply=copy.deepcopy(next(m for m in messages if m.get('role')=='tool' and m.get('tool_call_id')==call_id))
                reply['tool_call_id']=new_id;messages.extend([assistant,reply])
            exercise(case+' ambiguous second wire call',row,ambiguous)
            def fragmented(r):
                for q in r['provider_requests']:
                    if call_id not in q['response']['body']:continue
                    frames=q['response']['body'].split('\n\n');chunk=json.loads(frames[0][6:])
                    call=chunk['choices'][0]['delta']['tool_calls'][0];value=call['function']['arguments'];middle=len(value)//2
                    call['function']['arguments']=value[:middle]
                    continuation={'choices':[{'index':0,'delta':{'tool_calls':[{'index':0,'function':{'arguments':value[middle:]}}]},'finish_reason':None}]}
                    q['response']['body']='\n\n'.join(['data: '+json.dumps(chunk),'data: '+json.dumps(continuation),*frames[1:]])
            exercise(case+' fragmented argument stream',row,fragmented,1)
            def post_finish(r):
                for q in r['provider_requests']:
                    if call_id not in q['response']['body']:
                        continue
                    extra = {'choices': [{'index': 0, 'delta': {'tool_calls': [
                        {'index': 0, 'function': {'arguments': ' '}}]}, 'finish_reason': None}]}
                    q['response']['body'] = q['response']['body'].replace(
                        'data: [DONE]', 'data: ' + json.dumps(extra) + '\n\ndata: [DONE]')
            exercise(case+' rejects tool fragments after finish',row,post_finish)

        self.assertEqual(len(checks), 44)


if __name__ == "__main__":
    unittest.main()
