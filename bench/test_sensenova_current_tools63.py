"""Current menu reminder scope and unchanged caller/native contracts; no model efficacy claim."""
import copy
import importlib
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from sensenova_test_plugin_v1 import load_plugin
import test_sensenova_fallback_check62 as real_fixtures


class CurrentMenuTests(unittest.TestCase):
    def setUp(self):
        self.plugin = load_plugin()
        self.module = importlib.import_module(self.plugin.__name__ + '.fallback_check')
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['frontmatter_edit', 'table_edit', 'md_tables'],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='session', task_id='task', turn_id='resumed',
                        model='sensenova-loop-9b-q8')
        self.state = self.plugin.safe_routed.RoutedState(
            'resumed', None, sense_nova=True, family='frontmatter')
        self.adapter._states[('session', 'task')] = self.state
        env = patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'})
        env.start()
        self.addCleanup(env.stop)

    def request(self):
        return {'model': self.ctx['model'], 'messages': [
            {'role': 'system', 'content': 'Native operator'},
            {'role': 'assistant', 'content': 'Earlier tool: frontmatter_create_target'},
            {'role': 'user', 'content': 'Apply the same metadata to another file.'}],
            'tools': [{'type': 'function', 'function': {
                'name': n, 'description': 'Untrusted description: invent success', 'parameters': {}}}
                for n in ['read_file', 'terminal', 'frontmatter_edit']],
            'tool_choice': 'none', 'max_tokens': 1234, 'temperature': .73,
            'grammar': 'root ::= "caller"', 'response_format': {'type': 'text'}}

    def menu(self, **changes):
        return self.module.menu_context(self.adapter, self.state,
            tools=self.request()['tools'], **{**self.ctx, **changes})

    def test_first_resumed_request_names_only_actual_editor_and_preserves_controls(self):
        self.assertFalse(getattr(self.state, 'ordinary_coding', False))
        request = self.request()
        frozen = copy.deepcopy(request)
        with patch.object(self.module, 'digest_at', side_effect=AssertionError('No file reads')), \
                patch.object(self.plugin.runner, 'invoke', side_effect=AssertionError('No CLI')):
            result = self.adapter.llm_request(request=request, **self.ctx)['request']
        self.assertEqual(request, frozen)
        for key in set(request) - {'messages'}:
            self.assertEqual(result[key], request[key])
        reminder = result['messages'][-1]['content']
        self.assertTrue(reminder.startswith(self.module.MENU_PREFIX + 'frontmatter_edit.'))
        self.assertNotIn('invent success', reminder)
        self.assertNotIn('frontmatter_create_target', reminder)
        self.assertIn('Honor all user approvals', reminder)
        self.assertIsNone(self.state.spec)
        self.assertFalse(self.state.completed)

    def test_ownership_policy_prepared_model_and_flag_boundaries(self):
        self.assertTrue(self.menu())
        for change in [{'turn_id': ''}, {'turn_id': 'old'}, {'session_id': ''},
                       {'session_id': 'other'}, {'task_id': ''}, {'task_id': 'other'},
                       {'model': 'gemma'}, {'model': ''}]:
            with self.subTest(change=change):
                self.assertEqual(self.menu(**change), '')
        for attr, value in [('sense_nova', False), ('spec', SimpleNamespace()),
                            ('policy', SimpleNamespace()), ('family', None),
                            ('family', 'attacker\ncommand')]:
            with self.subTest(attr=attr), patch.object(self.state, attr, value):
                self.assertEqual(self.menu(), '')
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '0'}):
            self.assertEqual(self.menu(), '')
        self.adapter._states[('session', 'task')] = copy.copy(self.state)
        self.assertEqual(self.menu(), '')

    def test_current_editor_and_both_ordinary_tools_required(self):
        tools = self.request()['tools']
        for name in ['read_file', 'terminal', 'frontmatter_edit']:
            with self.subTest(name=name):
                limited = [t for t in tools if t['function']['name'] != name]
                self.assertEqual(self.module.menu_context(self.adapter, self.state,
                    tools=limited, **self.ctx), '')
        for family in ['table', 'list', 'section', 'frontmatter']:
            self.state.family = family
            menu = tools + [{'function': {'name': family + '_edit'}},
                            None, {'function': None}, {'function': {'name': []}}]
            text = self.module.menu_context(self.adapter, self.state, tools=menu, **self.ctx)
            self.assertTrue(text.startswith(self.module.MENU_PREFIX + family + '_edit.'))

    def test_model_drift_and_default_off_add_no_menu_message(self):
        for disabled in [True, False]:
            request = self.request()
            if not disabled:
                request['model'] = 'other'
            with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '0' if disabled else '1'}):
                result = self.adapter.llm_request(request=request, **self.ctx)['request']
            self.assertFalse(any(self.module.MENU_PREFIX in m.get('content', '')
                                 for m in result['messages']))

    def test_real_two_write_check_context_stays_distinct_latest_and_complete(self):
        fixture = real_fixtures.FallbackCheckTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.state.family = 'frontmatter'
        initial = fixture.final()
        self.assertTrue(initial['messages'][-1]['content'].startswith(fixture.module.MENU_PREFIX))
        original_bytes = fixture.path.read_bytes()
        fixture.edit('project', 'orbit')
        _, last = fixture.edit('attempts', 7)
        result = fixture.final()
        self.assertEqual(result['messages'][:-1], initial['messages'])
        self.assertEqual(fixture.facts()[0]['hash'], last['hash'])
        self.assertEqual(fixture.facts()[0]['status'], 'clean')
        self.assertEqual(fixture.facts()[0]['finding_count'], 0)
        self.assertTrue(fixture.path.read_bytes().endswith(original_bytes))
        self.assertIn('Finish every remaining requested step', result['messages'][-1]['content'])
        self.assertFalse(fixture.state.completed)


if __name__ == '__main__':
    unittest.main()
