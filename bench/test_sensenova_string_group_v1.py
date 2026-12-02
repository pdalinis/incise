"""Exercise guarded string-group creation through the real CLI and adapter."""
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


class StringGroupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='incise-string-group-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'handbook.md'
        self.body = '# Handbook\n\nKeep café and escaped \\| exactly.  \n\n- old item\n'
        self.path.write_bytes(self.body.encode())
        self.plugin = load_plugin()
        self.context = dict(session_id='strings', task_id='task', turn_id='turn',
                            model='sensenova-loop-9b-q8')
        names = [s['name'] for s in self.plugin.schema_cache.edit_tools()
                 + self.plugin.schema_cache.structural_tools()]
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=names,
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': ''})
        env.start()
        self.addCleanup(env.stop)

    def prompt(self, pairs=None):
        pairs = pairs or [('channel', 'false'), ('display_name', 'Mira "Q" | C:\\tmp')]
        values = ' and '.join(k + ' (string ' + json.dumps(v, ensure_ascii=False) + ')'
                              for k, v in pairs)
        return f'In `{self.path}`, add frontmatter keys {values}. Preserve the existing document body exactly.'

    def prepare(self, prompt=None, **extra):
        self.adapter.pre_llm_call(user_message=prompt or self.prompt(), **{**self.context, **extra})
        self.adapter.llm_request(request={
            'messages': [{'role': 'system', 'content': 'Operator'}],
            'tools': [{'type': 'function', 'function': {'name': 'terminal', 'parameters': {}}}],
        }, **{**self.context, **extra})
        return self.adapter._states[self.adapter._key('strings', 'task')]

    def execute(self, state, params=None):
        name = state.spec.schema['name']
        result = self.adapter.tool_execution(name, args=params or {},
            next_call=lambda args: self.adapter.execute(name, args, **self.context), **self.context)
        return json.loads(result) if isinstance(result, str) else result

    def test_actual_group_preserves_lf_crlf_bodies_exact_values_and_final_check(self):
        pairs = [('channel', 'false'), ('display_name', 'Mira "Q" | C:\\tmp')]
        for newline in ['\n', '\r\n']:
            with self.subTest(newline=newline):
                original = self.body.replace('\n', newline)
                self.path.write_bytes(original.encode())
                state = self.prepare(self.prompt(pairs))
                self.assertEqual(state.spec.schema['name'], 'frontmatter_create_target')
                self.assertEqual(state.spec.hash, hashlib.sha256(original.encode()).hexdigest())
                self.assertEqual(self.path.read_bytes(), original.encode())
                expected = original
                for key, value in pairs:
                    expected, error = incise_ops.apply_op(expected, 'frontmatter-set',
                        {'key': key, 'value': value, 'must_absent': True})
                    self.assertIsNone(error)
                result = self.execute(state, {'path': '/tmp/ignored.md', 'value': 'ignored'})
                self.assertTrue(result['changed'])
                self.assertEqual(self.path.read_bytes(), expected.encode())
                self.assertTrue(self.path.read_bytes().endswith(original.encode()))
                self.assertEqual(result['resolvedArguments']['updates'], [
                    {'key': k, 'value': v, 'must_absent': True} for k, v in pairs])
                self.assertTrue(result['verification']['verified'])
                self.assertEqual(result['verification']['report']['hash'], hashlib.sha256(self.path.read_bytes()).hexdigest())
                final = self.path.read_bytes()
                self.assertIn('already', self.execute(state)['error'])
                self.assertEqual(self.path.read_bytes(), final)

    def test_unqualified_requests_keep_existing_fallback_without_writes(self):
        prompts = [self.prompt([('one', 'x')]),
                   self.prompt([(f'key{i}', 'x') for i in range(9)]),
                   self.prompt([('nested.name', 'x'), ('other', 'y')]),
                   self.prompt([('same', 'x'), ('same', 'y')]),
                   self.prompt([('one', 'line\nbreak'), ('two', 'y')]),
                   self.prompt([('one', 'x' * 9000), ('two', 'y')]),
                   self.prompt().replace('add frontmatter', 'set frontmatter'),
                   self.prompt().replace('add frontmatter', 'update frontmatter'),
                   self.prompt().replace('Preserve the existing document body exactly.', 'Preserve the body and run pwd.'),
                   self.prompt().replace('(string "false")', '(boolean false)'),
                   self.prompt() + ' Also inspect other.md.']
        original = self.path.read_bytes()
        for prompt in prompts:
            with self.subTest(prompt=prompt[:120]):
                self.assertIsNone(self.plugin.safe_routed.sensenova_string_group_route(prompt, self.tmp.name))
        self.assertEqual(self.path.read_bytes(), original)

    def test_existing_or_empty_yaml_and_toml_are_not_reinterpreted(self):
        for prefix in ['---\n---\n', '---\nchannel: existing\n---\n', '+++\nchannel = "old"\n+++\n']:
            self.path.write_text(prefix + self.body)
            before = self.path.read_bytes()
            self.assertIsNone(self.plugin.safe_routed.sensenova_string_group_route(self.prompt(), self.tmp.name))
            self.assertEqual(self.path.read_bytes(), before)

    def test_malformed_refused_and_wrong_path_inspections_do_not_bind(self):
        original = self.plugin.safe_routed._run_read
        for kind in ['refused', 'hash', 'path', 'state', 'format', 'keys']:
            def changed(*args, **kwargs):
                value = copy.deepcopy(original(*args, **kwargs))
                if kind == 'refused': return None
                if kind == 'hash': value['hash'] = 'invalid'
                if kind == 'path': value['path'] = str(self.path.with_name('other.md'))
                if kind == 'state': value['frontmatter']['state'] = 'present'
                if kind == 'format': value['frontmatter']['format'] = 'toml'
                if kind == 'keys': value['frontmatter']['keys'] = [{'path': 'channel'}]
                return value
            with self.subTest(kind=kind), patch.object(self.plugin.safe_routed, '_run_read', side_effect=changed):
                self.assertIsNone(self.plugin.safe_routed.sensenova_string_group_route(self.prompt(), self.tmp.name))

    def test_actual_stale_guard_preserves_external_update(self):
        state = self.prepare()
        external = self.path.read_bytes() + b'\nExternal update.\n'
        self.path.write_bytes(external)
        result = self.execute(state)
        self.assertIn('error', result)
        self.assertTrue(result.get('stale'))
        self.assertEqual(self.path.read_bytes(), external)
        self.assertFalse(state.completed)

    def test_actual_second_operation_failure_rolls_back_whole_group(self):
        state = self.prepare()
        before = self.path.read_bytes()
        original = self.plugin.runner.invoke
        count = 0
        def fail_second(argv):
            nonlocal count
            if argv[0] == 'frontmatter-set':
                count += 1
                if count == 2: return 2, {'ok': False, 'error': 'Injected second-operation refusal'}, ''
            return original(argv)
        with patch.object(self.plugin.runner, 'invoke', side_effect=fail_second):
            result = self.execute(state)
        self.assertIn('Injected', result['error'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(state.completed)

    def test_policy_and_other_models_never_reach_new_resolver(self):
        with patch.object(self.plugin.safe_routed, 'sensenova_string_group_route', side_effect=AssertionError('unexpected route')):
            for model in ['gemma-4-26b', 'inkling-2-mini', 'unknown']:
                self.prepare(model=model)
            for suffix in [' Ask me for approval before editing.', ' Do not edit any files.']:
                state = self.prepare(self.prompt() + suffix)
                self.assertIsNotNone(state.policy)
                result = self.adapter.execute('frontmatter_create_target', {}, **self.context)
                self.assertIn('error', json.loads(result) if isinstance(result, str) else result)


if __name__ == '__main__':
    unittest.main()
