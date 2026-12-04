"""Reject lost or invented history when replaying native direct-answer cache use."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_guarded_family_prefix_v2 import actual_final, audit, direct_reply_history


class DirectReplyHistoryTests(unittest.TestCase):
    def setUp(self):
        self.reply, self.followup = 'Actual observed answer.', 'Update the selected row.'
        context = 'Actual structural observation: three rows.'
        prefix = [{'role': 'system', 'content': 'Original system'},
                  {'role': 'user', 'content': 'Inspect without editing.\n\n' + context}]
        body = 'data: ' + json.dumps({'choices': [{'index': 0,
            'delta': {'content': self.reply}, 'finish_reason': 'stop'}]}) + '\n\ndata: [DONE]\n\n'
        self.first = {'payload': {'messages': prefix + [{'role': 'user', 'content': context}]},
                      'forwarded_to_model': True, 'response': {'status': 200, 'body': body}}
        self.resumed = {'payload': {'messages': copy.deepcopy(prefix) + [
            {'role': 'assistant', 'content': self.reply}, {'role': 'user', 'content': self.followup}]}}

    def test_exact_entire_persistent_transcript_with_actual_reply(self):
        self.assertEqual(actual_final(self.first), self.reply)
        self.assertTrue(direct_reply_history(self.first, self.resumed, self.reply, self.followup))
        self.assertNotEqual(self.first['payload']['messages'][:4], self.resumed['payload']['messages'][:4])

    def test_changed_or_extra_persistent_messages_fail(self):
        for index in range(4):
            changed = copy.deepcopy(self.resumed)
            changed['payload']['messages'][index]['content'] += ' altered'
            self.assertFalse(direct_reply_history(self.first, changed, self.reply, self.followup))
        for index in range(5):
            changed = copy.deepcopy(self.resumed)
            changed['payload']['messages'].insert(index, {'role': 'user', 'content': 'extra'})
            self.assertFalse(direct_reply_history(self.first, changed, self.reply, self.followup))

    def test_missing_or_wrong_role_history_fails(self):
        for index in range(4):
            changed = copy.deepcopy(self.resumed)
            changed['payload']['messages'].pop(index)
            self.assertFalse(direct_reply_history(self.first, changed, self.reply, self.followup))
        changed = copy.deepcopy(self.resumed)
        changed['payload']['messages'][2]['role'] = 'user'
        self.assertFalse(direct_reply_history(self.first, changed, self.reply, self.followup))

    def test_context_must_be_an_exact_duplicate_not_discarded_user_work(self):
        changed = copy.deepcopy(self.first)
        changed['payload']['messages'][2]['content'] = 'A different real user request'
        self.assertFalse(direct_reply_history(changed, self.resumed, self.reply, self.followup))

    def test_scripted_failed_or_invented_reply_is_rejected(self):
        for key, value in [('forwarded_to_model', False), ('response', {'status': 500, 'body': '{}'})]:
            changed = {**self.first, key: value}
            self.assertFalse(direct_reply_history(changed, self.resumed, self.reply, self.followup))
        self.assertFalse(direct_reply_history(self.first, self.resumed, 'invented', self.followup))
        self.assertFalse(direct_reply_history(self.first, self.resumed, self.reply, 'invented followup'))

    def test_tool_call_response_cannot_be_reclassified_as_direct_final(self):
        changed = copy.deepcopy(self.first)
        changed['response']['body'] = 'data: ' + json.dumps({'choices': [{'index': 0,
            'delta': {'content': self.reply, 'tool_calls': [{'id': 'actual-call'}]},
            'finish_reason': 'stop'}]})
        self.assertIsNone(actual_final(changed))
        self.assertFalse(direct_reply_history(changed, self.resumed, self.reply, self.followup))

    def fixture_pool(self, directory, mutate=None, legacy=False):
        records, rows = [], []
        for case in ['table-read-then-update', 'task-idempotence']:
            first, resumed = copy.deepcopy(self.first), copy.deepcopy(self.resumed)
            tools = [{'type': 'function', 'function': {'name': 'reader'}}]
            for record in [first, resumed]:
                record['payload']['tools'] = copy.deepcopy(tools)
            first.update(case=case, turn=1, index=len(records))
            resumed.update(case=case, turn=2, index=len(records) + 1, forwarded_to_model=True,
                           response={'status': 200, 'body': 'data: ' + json.dumps({'timings': {'cache_n': 5000}})})
            if legacy:
                first['payload']['messages'] = first['payload']['messages'][:2] + [
                    {'role': 'assistant', 'tool_calls': [{'id': 'reader-call'}]},
                    {'role': 'tool', 'content': 'Actual read result', 'tool_call_id': 'reader-call'}]
                resumed['payload']['messages'] = copy.deepcopy(first['payload']['messages']) + [
                    {'role': 'assistant', 'content': self.reply}, {'role': 'user', 'content': self.followup}]
            if mutate:
                mutate(first, resumed)
            records.extend([first, resumed])
            for turn in [1, 2]:
                rows.append({'case_id': case, 'turn': turn, 'tool_calls': ([{'id': 'reader-call'}] if legacy and turn == 1 else []),
                             'final_content': self.reply, 'prompt': self.followup if turn == 2 else 'Inspect without editing.'})
        pool = Path(directory)
        (pool / 'responses.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in records))
        (pool / 'raw.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        (pool / 'summary.json').write_text(json.dumps({'stage': 'live', 'stopped': None, 'recorded_turns': 4}))
        return pool

    def test_full_audit_preserves_legacy_rule_and_validates_direct_native_shape(self):
        for legacy in [False, True]:
            with self.subTest(legacy=legacy), tempfile.TemporaryDirectory() as directory:
                result = audit(self.fixture_pool(directory, legacy=legacy))
                self.assertEqual(result['errors'], [])
                self.assertEqual(result['legacy_decision'], 'PASS native guarded family prefix' if legacy else 'FAIL native guarded family prefix')

    def test_full_audit_rejects_changed_tools_low_cache_and_scripted_resume(self):
        def tools(_first, resumed):
            resumed['payload']['tools'] = []
        def low_cache(_first, resumed):
            resumed['response']['body'] = 'data: ' + json.dumps({'timings': {'cache_n': 3999}})
        def scripted(_first, resumed):
            resumed['forwarded_to_model'] = False
        for mutate in [tools, low_cache, scripted]:
            with self.subTest(mutate=mutate.__name__), tempfile.TemporaryDirectory() as directory:
                result = audit(self.fixture_pool(directory, mutate=mutate))
                self.assertTrue(result['errors'])

    def test_extra_raw_turn_is_rejected_even_if_summary_claims_four(self):
        with tempfile.TemporaryDirectory() as directory:
            pool = self.fixture_pool(directory)
            with (pool / 'raw.jsonl').open('a') as output:
                output.write(json.dumps({'case_id': 'unexpected', 'turn': 1}) + '\n')
            self.assertIn('Require complete four-turn live pool', audit(pool)['errors'])


if __name__ == '__main__':
    unittest.main()
