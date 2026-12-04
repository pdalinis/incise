"""Do not turn a genuine interrupted operation into a completed workflow."""
import unittest

from mellum_kb_audit_v1 import final_reply_at_limit


class FinalTurnAudit(unittest.TestCase):
    def test_complete_last_turn_is_distinct_from_continuing_tool_call(self):
        row = {'capped': True, 'turns': [{}, {'finish_reason': 'stop', 'content': 'Done.', 'tool_calls': []}],
               'final_content': 'Done.'}
        self.assertTrue(final_reply_at_limit(row, 2))
        row['turns'][-1] = {'finish_reason': 'tool_calls', 'content': 'Done.',
                            'tool_calls': [{'name': 'section_edit'}]}
        self.assertFalse(final_reply_at_limit(row, 2))

    def test_partial_or_failed_response_cannot_satisfy_completion(self):
        for last, final in [({'finish_reason': 'length', 'content': 'Almost'}, 'Almost'),
                            ({'finish_reason': 'stop', 'content': ''}, ''),
                            ({'finish_reason': 'stop', 'content': 'Done.'}, 'Different.')]:
            row = {'capped': True, 'turns': [last], 'final_content': final}
            self.assertFalse(final_reply_at_limit(row, 1))
        row = {'capped': True, 'turns': [{'finish_reason': 'stop', 'content': 'Done.'}],
               'final_content': 'Done.', 'error': 'provider disconnected'}
        self.assertFalse(final_reply_at_limit(row, 1))


if __name__ == '__main__':
    unittest.main()
