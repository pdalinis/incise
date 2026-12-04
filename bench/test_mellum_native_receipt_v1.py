import copy
import unittest
from mellum_native_receipt_v1 import native_receipt


def example():
    text = 'Applied. Incise check: info; 1 finding.'
    details = {'changed': True, 'validated': True, 'hash': 'final',
               'verification': {'verified': True, 'report': {'schema_version': 1, 'hash': 'final', 'status': 'info', 'findings': [{}]}}}
    return {'final_sha256': 'final', 'provider_requests': [{}],
            'tool_results': [{'name': 'section_append_target', 'tool_call_id': 'actual', 'content': text, 'details': details}],
            'tool_execution_events': [{'name': 'section_append_target', 'tool_call_id': 'actual',
                'provider_request_count': 1, 'result': {'terminate': True, 'content': [{'type': 'text', 'text': text}]}}]}


class ReceiptTests(unittest.TestCase):
    def test_real_receipt_retains_literal_findings(self):
        self.assertEqual(native_receipt(example())['check_status'], 'info')

    def test_rendered_text_cannot_manufacture_sdk_termination(self):
        row = example()
        row['tool_execution_events'] = []
        row['final_content'] = 'Applied. Incise check: info; 1 finding.'
        self.assertIsNone(native_receipt(row))

    def test_later_request_stale_file_error_and_cap_invalidate_receipt(self):
        for change in [lambda r: r['provider_requests'].append({}),
                       lambda r: r.update(final_sha256='changed'),
                       lambda r: r.update(capped=True),
                       lambda r: r['tool_results'][0].update(is_error=True),
                       lambda r: r['tool_execution_events'][0]['result'].update(terminate=False)]:
            row = copy.deepcopy(example())
            change(row)
            self.assertIsNone(native_receipt(row))


if __name__ == '__main__':
    unittest.main()
