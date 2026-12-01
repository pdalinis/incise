"""Actual Hermes readback binding must fail closed without repeating a write."""
from importlib import import_module
import json
import unittest
from unittest.mock import patch
from sensenova_test_plugin_v1 import load_plugin


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        self.plugin = load_plugin()
        self.reader = import_module(self.plugin.__name__ + '.workflow_readback')
        self.inspection = import_module(self.plugin.__name__ + '.workflow_inspection')
        self.path = '/private/tmp/incise-readback-unit.md'
        self.target = {'heading': 'Root > Tasks', 'ordinal': 0}
        self.report = {'ok': True, 'path': self.path, 'hash': 'a' * 64,
                       'text': 'actual CLI report',
                       'list': {**self.target, 'items': [{'text': 'old', 'checked': False},
                                                       {'text': 'new', 'checked': False}]}}

    def test_success_keeps_actual_report_and_names_the_after_edit_phase(self):
        calls = []
        def invoke(args):
            calls.append(args)
            return 0, self.report, ''
        value = self.reader.list_snapshot(self.path, self.target, 'a' * 64, invoke, lambda _: None)
        self.assertTrue(value['bound_to_edit'])
        self.assertEqual(value['phase'], 'after_edit')
        self.assertIs(value['report'], self.report)
        self.assertEqual(calls[0][:3], ['items', self.path, '--args'])
        self.assertEqual(json.loads(calls[0][3]), {'list': self.target})
        self.assertEqual(len(calls), 1)

    def test_unbound_failed_or_wrong_target_report_does_not_expose_contents(self):
        variants = [(1, self.report), (0, {**self.report, 'hash': 'b' * 64}),
                    (0, {**self.report, 'path': '/private/tmp/other.md'}),
                    (0, {**self.report, 'list': {**self.report['list'], 'heading': 'Other'}}),
                    (0, {**self.report, 'list': {**self.target, 'items': None}})]
        for code, report in variants:
            with self.subTest(code=code, report=report):
                value = self.reader.list_snapshot(self.path, self.target, 'a' * 64,
                                                  lambda _: (code, report, ''), lambda _: None)
                self.assertFalse(value['bound_to_edit'])
                self.assertNotIn('report', value)
                self.assertIn('Do not repeat', value['error'])

    def test_denial_exception_and_invalid_hash_never_claim_a_bound_read(self):
        calls = []
        def invoke(args):
            calls.append(args)
            raise OSError('unavailable')
        value = self.reader.list_snapshot(self.path, self.target, 'a' * 64, invoke, lambda _: 'denied')
        self.assertFalse(value['bound_to_edit'])
        self.assertEqual(calls, [])
        value = self.reader.list_snapshot(self.path, self.target, 'invalid', invoke, lambda _: None)
        self.assertFalse(value['bound_to_edit'])
        self.assertEqual(calls, [])
        value = self.reader.list_snapshot(self.path, self.target, 'a' * 64, invoke, lambda _: None)
        self.assertFalse(value['bound_to_edit'])
        self.assertEqual(len(calls), 1)

    def test_native_middleware_resolves_leaf_address_and_separates_before_after_and_check(self):
        adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['list_edit'],
            serialize_write=self.plugin._serialize_write, tool_error=self.plugin.tool_error,
            tool_result=self.plugin.tool_result)
        state = self.plugin.safe_routed.RoutedState('turn', None, sense_nova=True)
        state.ordinary_coding = True
        adapter._states[('session', 'task')] = state
        before_report = {'ok': True, 'path': self.path, 'hash': 'b' * 64,
                         'text': '  heading "Root > Tasks"  ordinal 0\n    bullet list, marker "-", 1 items, tight, 1 task checkboxes'}
        inspection = {'schema_version': 1, 'source': 'incise', 'path': self.path,
                      'hash': 'b' * 64, 'readers': ['lists'], 'reports': [before_report]}
        check = {'schema_version': 1, 'hash': 'a' * 64, 'status': 'clean', 'findings': []}
        writes, reads = [], []
        args = {'path': self.path, 'action': 'add-item', 'list': {'heading': 'Tasks'}, 'text': 'new'}
        def next_call(value):
            writes.append(value)
            return json.dumps({'changed': True, 'path': self.path, 'hash': 'a' * 64})
        def invoke(value):
            reads.append(value)
            return (0, self.report, '') if value[0] == 'items' else (0, check, '')
        with patch.object(self.inspection, 'inspect_before_edit', return_value=inspection), \
             patch.object(self.plugin.runner, 'invoke', side_effect=invoke):
            value = json.loads(adapter.tool_execution(tool_name='list_edit', args=args,
                               next_call=next_call, session_id='session', task_id='task'))
        self.assertEqual(writes, [args])
        self.assertEqual([v[0] for v in reads], ['items', 'check'])
        self.assertEqual(value['inspection']['phase'], 'before_edit')
        self.assertEqual(value['inspection']['reports'][0], before_report)
        self.assertEqual(value['inspection']['hash'], 'b' * 64)
        self.assertTrue(value['readback']['bound_to_edit'])
        self.assertEqual(value['readback']['hash'], 'a' * 64)
        self.assertEqual(value['readback']['report']['list']['items'][-1]['text'], 'new')
        self.assertTrue(value['verification']['verified'])

    def test_remove_does_not_read_a_possibly_shifted_list_ordinal(self):
        adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['list_edit'],
            serialize_write=self.plugin._serialize_write, tool_error=self.plugin.tool_error,
            tool_result=self.plugin.tool_result)
        state = self.plugin.safe_routed.RoutedState('turn', None, sense_nova=True)
        state.ordinary_coding = True
        adapter._states[('session', 'task')] = state
        inspection = {'schema_version': 1, 'source': 'incise', 'path': self.path,
                      'hash': 'b' * 64, 'readers': ['lists'], 'reports': [{'text': ''}]}
        calls = []
        def invoke(args):
            calls.append(args)
            return 0, {'schema_version': 1, 'hash': 'a' * 64, 'status': 'clean', 'findings': []}, ''
        with patch.object(self.inspection, 'inspect_before_edit', return_value=inspection), \
             patch.object(self.plugin.runner, 'invoke', side_effect=invoke):
            value = json.loads(adapter.tool_execution(
                tool_name='list_edit', args={'path': self.path, 'action': 'remove-item', 'list': self.target, 'match': 'old'},
                next_call=lambda _: json.dumps({'changed': True, 'path': self.path, 'hash': 'a' * 64}),
                session_id='session', task_id='task'))
        self.assertEqual([args[0] for args in calls], ['check'])
        self.assertNotIn('readback', value)


if __name__ == '__main__':
    unittest.main()
