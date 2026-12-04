"""Read-only policy receipts require real event shape, unchanged bytes and true observations."""
import copy
import hashlib
import json
import unittest

from mellum_native_receipt_v2 import native_receipt


def policy_row(route):
    document = '# Notebook\n\n## Journal\n\nKeep this.\n'
    digest = hashlib.sha256(document.encode()).hexdigest()
    approval = route == 'approval-request'
    text = ('No Incise edit was performed. May I proceed with your requested edit?' if approval else
            'Unchanged: heading "Travel" does not exist. The requested condition is false; no edit was performed.')
    details = {'route': route, 'changed': False, 'validated': True}
    name = 'approval_request_target' if approval else 'condition_result_target'
    if not approval:
        details.update(path='/tmp/policy-proof.md', hash=digest)
    result = {'terminate': True, 'content': [{'type': 'text', 'text': text}], 'details': details}
    return {'initial_sha256': digest, 'final_sha256': digest, 'final_document': document,
            'provider_requests': [{}], 'tool_execution_events': [{'name': name, 'tool_call_id': 'actual',
                'provider_request_count': 1, 'result': copy.deepcopy(result)}],
            'tool_results': [{'name': name, 'tool_call_id': 'actual', 'content': text, 'details': details}],
            'host_inspections': [{'argv': ['outline', '/tmp/policy-proof.md'], 'exit': 0, 'binary_sha256': 'pinned',
                'reader_report': {'ok': True, 'path': '/tmp/policy-proof.md', 'hash': digest}}]}


class PolicyReceiptTests(unittest.TestCase):
    def test_ambiguity_question_must_match_actual_outline_candidates(self):
        row = policy_row('approval-request')
        document = '# Notebook\n\n## Work\n\n### Notes\n\nFirst.\n\n## Home\n\n### Notes\n\nSecond.\n'
        digest = hashlib.sha256(document.encode()).hexdigest()
        candidates = ['Notebook > Work > Notes', 'Notebook > Home > Notes']
        details = {'route': 'section-clarification', 'changed': False, 'validated': True,
                   'path': '/tmp/policy-proof.md', 'hash': digest, 'heading': 'Notes', 'candidates': candidates}
        text = 'Unchanged: more than one section matches "Notes":\n' + '\n'.join('- ' + p for p in candidates) + '\nWhich section should I rename?'
        result = {'terminate': True, 'content': [{'type': 'text', 'text': text}], 'details': details}
        row.update(initial_sha256=digest, final_sha256=digest, final_document=document)
        row['tool_execution_events'][0].update(name='section_clarification_target', result=copy.deepcopy(result))
        row['tool_results'][0].update(name='section_clarification_target', content=text, details=details)
        row['host_inspections'][0]['reader_report']['hash'] = digest
        self.assertEqual(native_receipt(row)['policy_route'], 'section-clarification')
        for record in [row['tool_results'][0]['details'], row['tool_execution_events'][0]['result']['details']]:
            record['candidates'][1] = 'Notebook > Dependencies'
        self.assertIsNone(native_receipt(row))

    def test_approval_is_an_actual_question_without_a_checker_claim(self):
        receipt = native_receipt(policy_row('approval-request'))
        self.assertEqual(receipt['policy_route'], 'approval-request')
        self.assertIsNone(receipt['check_status'])

    def test_unmet_condition_needs_actual_outline_and_independent_absence(self):
        row = policy_row('condition-result')
        self.assertEqual(native_receipt(row)['policy_route'], 'condition-result')
        row['host_inspections'] = []
        self.assertIsNone(native_receipt(row))
        row = policy_row('condition-result')
        for container in [row['tool_results'][0], row['tool_execution_events'][0]['result']]:
            if 'content' in container and isinstance(container['content'], str):
                container['content'] = container['content'].replace('Travel', 'Journal')
            else:
                container['content'][0]['text'] = container['content'][0]['text'].replace('Travel', 'Journal')
        self.assertIsNone(native_receipt(row))

    def test_full_heading_path_absence_is_verified_independently(self):
        for heading, absent in [('Notebook > Journal', False),
                                ('Notebook > Journal > Travel', True),
                                ('Notebook > Other > Journal', True)]:
            row = policy_row('condition-result')
            for container in [row['tool_results'][0], row['tool_execution_events'][0]['result']]:
                if isinstance(container['content'], str):
                    container['content'] = container['content'].replace('Travel', heading)
                else:
                    container['content'][0]['text'] = container['content'][0]['text'].replace('Travel', heading)
            with self.subTest(heading=heading):
                self.assertEqual(native_receipt(row) is not None, absent)

    def test_later_requests_changed_bytes_and_model_text_never_count(self):
        for change in [lambda r: r['provider_requests'].append({}),
                       lambda r: r.update(final_document='Changed.'),
                       lambda r: r.update(tool_execution_events=[]),
                       lambda r: r['tool_results'][0]['details'].update(changed=True)]:
            row = policy_row('approval-request')
            change(row)
            self.assertIsNone(native_receipt(row))


if __name__ == '__main__':
    unittest.main()
