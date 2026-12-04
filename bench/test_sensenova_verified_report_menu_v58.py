"""Retained declarations never reopen execution or bypass the report guards."""
import copy
import json
import os
import unittest
from unittest.mock import patch

import test_sensenova_verified_report_v57 as fixture


class VerifiedReportMenuTests(unittest.TestCase):
    setUp = fixture.VerifiedReportTests.setUp
    request = fixture.VerifiedReportTests.request
    prepare = fixture.VerifiedReportTests.prepare
    summary = fixture.VerifiedReportTests.summary
    observe = fixture.VerifiedReportTests.observe
    execute = fixture.VerifiedReportTests.execute
    final = fixture.VerifiedReportTests.final
    decode = fixture.VerifiedReportTests.decode

    def test_pending_and_closed_report_keep_exact_declarations_but_not_execution(self):
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            self.observe()
            pending = self.final()
            self.assertEqual(pending['tool_choice'], 'required')
            self.assertNotIn('grammar', pending['extra_body'])
            result = self.execute()
            before = self.path.read_bytes()
            completed = self.final()
            self.assertEqual(completed['tools'], pending['tools'])
            self.assertEqual(completed['tool_choice'], 'none')
            self.assertIs(completed['extra_body']['grammar_lazy'], False)
            self.assertEqual(self.decode(completed)['observed_values'],
                             result['incise_edit_progress']['observed_values'])
            name = self.state.spec.schema['name']
            refusal = self.adapter.pre_tool_call(name, args={}, **self.ctx)
            self.assertEqual(refusal['action'], 'block')
            repeat = json.loads(self.adapter.execute(name, {}, **self.ctx))
            self.assertIn('already succeeded', repeat['error'])
            middleware_repeat = json.loads(self.adapter.tool_execution(name, args={},
                next_call=lambda args: self.adapter.execute(name, args, **self.ctx), **self.ctx))
            self.assertIn('already succeeded', middleware_repeat['error'])
            self.assertEqual(self.path.read_bytes(), before)
            after_refusals = self.final()
            self.assertEqual(after_refusals['tools'], completed['tools'])
            self.assertEqual(after_refusals['extra_body']['grammar'], completed['extra_body']['grammar'])

    def test_no_retained_action_when_the_verified_report_declines(self):
        self.observe(); self.execute()
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            for options in ({'tool_choice': 'required'}, {'stop': ['info']},
                            {'response_format': {'type': 'json_object'}}, {'max_tokens': 1}):
                with self.subTest(options=options):
                    request = self.final(**options)
                    self.assertNotIn('grammar', request['extra_body'])
                    self.assertNotIn('table_update_cell_target',
                                     [t['function']['name'] for t in request['tools']])
            with patch.object(self.plugin.safe_routed.safety, 'check_read', return_value='Denied'):
                self.assertNotIn('table_update_cell_target',
                    [t['function']['name'] for t in self.final()['tools']])
            self.path.write_bytes(self.path.read_bytes() + b'\nConcurrent edit.\n')
            self.assertNotIn('table_update_cell_target',
                [t['function']['name'] for t in self.final()['tools']])

    def test_default_removal_and_foreign_filter_are_preserved(self):
        self.observe(); self.execute()
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '0'}):
            default = self.final()
            self.assertNotIn('table_update_cell_target',
                [t['function']['name'] for t in default['tools']])
            self.assertNotIn('grammar', default['extra_body'])
        def filtered(request, **_):
            value = copy.deepcopy(request)
            value['tools'] = [t for t in value['tools'] if t['function']['name'] != 'read_file']
            return {'request': value}
        self.adapter.request_filter = filtered
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            forwarded = self.final()
            self.assertEqual([t['function']['name'] for t in forwarded['tools']],
                             ['terminal', 'table_update_cell_target'])
            self.decode(forwarded)


if __name__ == '__main__':
    unittest.main()
