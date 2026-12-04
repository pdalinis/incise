"""Actual row readbacks distinguish compound intent from a partial edit."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import incise_ops
from sensenova_test_plugin_v1 import BINARY, load_plugin

KEY = 'incise_edit_progress'


class TableProgressTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='incise-table-progress-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'handbook.md'
        self.body = ('# Operations\n\nKeep café and escaped \\| exactly.  \n\n## Jobs\n\n'
                     '| Key    | Owner | State  |\n| ------ | ----- | ------ |\n'
                     '| atlas  | Mira  | queued |\n| boreal | Noah  | ready  |\n\nTail.\n')
        self.path.write_bytes(self.body.encode())
        self.plugin = load_plugin()
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['table_edit'],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='table', task_id='task', turn_id='one', model='sensenova-loop-9b-q8')
        env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': ''})
        env.start(); self.addCleanup(env.stop)
        self.prompt = 'In that table, mark atlas shipped and change its owner to `Mira Q`. Preserve every other cell and document.'
        self.prepare()

    def prepare(self, prompt=None, **extra):
        ctx = {**self.ctx, **extra}
        with patch.object(self.adapter, '_cwd', return_value=self.tmp.name):
            self.adapter.pre_llm_call(user_message=prompt or self.prompt, **ctx)
        self.adapter.llm_request(request={'messages': [{'role': 'system', 'content': 'Operator'}],
            'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                      for name in ['terminal', 'read_file', 'table_edit']]}, **ctx)
        self.state = self.adapter._states[self.adapter._key(ctx['session_id'], ctx['task_id'])]
        return self.state

    def args(self, column='Owner', value='Mira Q'):
        return dict(action='update-cell', path=str(self.path),
                    table={'heading': 'Operations > Jobs', 'ordinal': 0},
                    where={'Key': 'atlas'}, column=column, value=value)

    def edit(self, column='Owner', value='Mira Q', extra=None, after=None):
        calls = []; original = []
        def native(args):
            calls.append(copy.deepcopy(args))
            result = json.loads(self.plugin._handle_edit('table_edit', args))
            result.update(extra or {})
            original.append(copy.deepcopy(result))
            if after: after()
            return json.dumps(result, ensure_ascii=False)
        args = self.args(column, value)
        result = self.adapter.tool_execution('table_edit', args=args, next_call=native, **self.ctx)
        self.assertEqual(calls, [args])
        decoded = json.loads(result)
        for key, item in original[0].items():
            self.assertEqual(decoded[key], item)
        return decoded

    def oracle(self, text, column, value):
        args = {k: v for k, v in self.args(column, value).items() if k not in ['path', 'action']}
        expected, error = incise_ops.apply_op(text, 'table-update-cell', args)
        self.assertIsNone(error)
        return expected

    def test_partial_then_complete_actual_readbacks_and_exact_oracle_lf_crlf(self):
        for newline in ['\n', '\r\n']:
            with self.subTest(newline=newline):
                original = self.body.replace('\n', newline)
                self.path.write_bytes(original.encode()); self.prepare()
                self.assertIsNotNone(self.state.table_progress)
                self.assertIsNone(self.state.spec); self.assertIsNone(self.state.policy)
                first = self.edit(extra={'opaque': {'kept': [None, True, 'café']}})
                expected = self.oracle(original, 'Owner', 'Mira Q')
                self.assertEqual(self.path.read_bytes(), expected.encode())
                receipt = first[KEY]
                self.assertEqual(receipt['observed_values'], {'State': 'queued', 'Owner': 'Mira Q'})
                self.assertEqual(receipt['requested_values'], {'State': 'shipped', 'Owner': 'Mira Q'})
                self.assertEqual(receipt['remaining'], [{'column': 'State', 'value': 'shipped'}])
                self.assertFalse(receipt['complete'])
                self.assertEqual(receipt['hash'], hashlib.sha256(expected.encode()).hexdigest())
                second = self.edit('State', 'shipped')
                expected = self.oracle(expected, 'State', 'shipped')
                self.assertEqual(self.path.read_bytes(), expected.encode())
                self.assertTrue(second[KEY]['complete']); self.assertEqual(second[KEY]['remaining'], [])
                self.assertEqual(second['verification']['report']['hash'], second[KEY]['hash'])
                self.assertEqual(second['verification']['report']['status'], 'clean')
                self.assertEqual(second['verification']['report']['findings'], [])
                self.assertFalse(self.state.completed, 'Observation must not invent a prepared completion latch')

    def test_one_native_write_only_and_original_wrapped_fields_equal(self):
        invoke = self.plugin.runner.invoke; operations = []
        def record(argv):
            operations.append(argv[0]); return invoke(argv)
        with patch.object(self.plugin.runner, 'invoke', side_effect=record):
            current = self.edit()
        self.assertEqual(operations.count('table-update-cell'), 1)
        self.assertEqual(operations.count('tables'), 1)
        self.assertEqual(operations.count('rows'), 2)
        self.assertEqual(operations.count('check'), 1)
        self.path.write_bytes(self.body.encode()); self.prepare()
        with patch.object(self.adapter, '_table_progress_receipt', side_effect=lambda state, name, args, value, *rest: value):
            baseline = self.edit()
        self.assertEqual({k: v for k, v in current.items() if k != KEY}, baseline)

    def test_arbitrary_quoted_unicode_values_and_status_header(self):
        self.path.write_bytes(self.body.replace('atlas', 'café').replace('State', 'Status').encode())
        self.prepare('In this table, mark `café` "verified" and change its owner to "Zoë X".')
        args = self.args(); args.update(where={'Key': 'café'}, value='Zoë X')
        out = self.adapter.tool_execution('table_edit', args=args,
            next_call=lambda value: self.plugin._handle_edit('table_edit', value), **self.ctx)
        receipt = json.loads(out)[KEY]
        self.assertEqual(receipt['requested_values'], {'Status': 'verified', 'Owner': 'Zoë X'})
        self.assertEqual(receipt['observed_values'], {'Status': 'queued', 'Owner': 'Zoë X'})

    def test_narrow_grammar_rejects_extra_intent_quotes_fences_and_controls(self):
        cls = self.plugin.safe_routed.TableProgress
        for prompt in [self.prompt + ' Also run pwd.', self.prompt + ' Change boreal too.',
                       '"' + self.prompt + '"', '```\n' + self.prompt + '\n```',
                       self.prompt.replace('In that table,', 'Only if approved, in that table,'),
                       self.prompt.replace('atlas', '""'), self.prompt.replace('`Mira Q`', '"Mira\nQ"'),
                       self.prompt.replace('`Mira Q`', '"Mira\tQ"'), '\ud800', 'x' * 5000]:
            with self.subTest(prompt=repr(prompt[:70])):
                self.assertIsNone(cls.for_request(prompt))

    def test_bad_or_stale_readbacks_do_not_add_claim_or_rewrite_native_results(self):
        real = self.plugin.safe_routed._run_read
        for kind in ['missing', 'hash', 'path', 'columns', 'matched', 'boolean-total', 'row', 'exception']:
            self.path.write_bytes(self.body.encode()); self.prepare()
            def corrupt(*args, **kwargs):
                if kind == 'missing': return None
                if kind == 'exception': raise OSError('Synthetic read failure')
                value = copy.deepcopy(real(*args, **kwargs))
                if kind == 'hash': value['hash'] = 'f' * 64
                if kind == 'path': value['path'] = str(self.path.with_name('other.md'))
                if kind == 'columns': value['rows']['columns'][0] = 'wrong'
                if kind == 'matched': value['rows']['matched'] = 1
                if kind == 'boolean-total': value['rows']['total'] = True
                if kind == 'row': value['rows']['rows'].append(value['rows']['rows'][0]); value['rows']['matched'] = value['rows']['total'] = 3
                return value
            with self.subTest(kind=kind), patch.object(self.plugin.safe_routed, '_run_read', side_effect=corrupt):
                out = self.edit(extra={'opaque': ['unchanged', None]})
            self.assertNotIn(KEY, out)
            self.assertEqual(self.path.read_bytes(), self.oracle(self.body, 'Owner', 'Mira Q').encode())

    def test_ambiguous_status_or_identifier_and_no_change_are_not_completed(self):
        ambiguous = self.body.replace('| Key    | Owner | State  |', '| Key    | Owner | State  | Status |')
        ambiguous = ambiguous.replace('| ------ | ----- | ------ |', '| ------ | ----- | ------ | ------ |')
        ambiguous = ambiguous.replace('| atlas  | Mira  | queued |', '| atlas  | Mira  | queued | queued |')
        ambiguous = ambiguous.replace('| boreal | Noah  | ready  |', '| boreal | Noah  | ready  | ready  |')
        for body in [ambiguous,
                     self.body.replace('| boreal | Noah  | ready  |', '| atlas  | Noah  | ready  |')]:
            self.path.write_bytes(body.encode()); self.prepare()
            out = self.edit()
            self.assertNotIn(KEY, out)
        self.path.write_bytes(self.body.encode()); self.prepare()
        self.edit('Owner', 'Mira')  # Establish the core's canonical table padding.
        self.prepare()
        out = self.edit('Owner', 'Mira')
        self.assertFalse(out['changed']); self.assertNotIn(KEY, out)

    def test_stale_turn_collision_and_other_models_cannot_borrow_progress(self):
        with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('No stale read')):
            out = self.edit(after=lambda: self.prepare('Just inspect nothing.', turn_id='new'))
        self.assertNotIn(KEY, out)
        self.path.write_bytes(self.body.encode()); self.prepare()
        with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('No collision read')):
            self.assertEqual(self.edit(extra={KEY: {'native': 'reserved'}})[KEY], {'native': 'reserved'})
        with patch.object(self.plugin.safe_routed.TableProgress, 'for_request', side_effect=AssertionError('Wrong model')):
            self.assertIsNone(self.prepare(model='another-model').table_progress)
        self.assertIsNone(self.prepare('First read first.md then read second.md. Do not edit any files.').table_progress)


if __name__ == '__main__':
    unittest.main()
