"""Guarded declarations preserve the family prefix without authorizing writes."""
import copy
import json
import unittest

from sensenova_test_plugin_v1 import load_plugin


class GuardedFamilyMenuTests(unittest.TestCase):
    def setUp(self):
        self.plugin = load_plugin()
        self.names = ['frontmatter_edit', 'list_edit', 'md_lists', 'md_outline',
                      'md_tables', 'section_edit', 'table_edit', 'table_get']
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=self.names,
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.context = dict(session_id='family', task_id='task', turn_id='turn',
                            model='sensenova-loop-9b-q8')
        self.request = {'tools': [self.tool(n) for n in ['read_file', 'terminal', 'write_file'] + self.names],
                        'messages': [{'role': 'system', 'content': 'Original system'}],
                        'temperature': 1, 'metadata': {'caller': 'unchanged'}}

    @staticmethod
    def tool(name):
        return {'type': 'function', 'function': {'name': name, 'description': name,
                'parameters': {'type': 'object', 'properties': {'path': {'type': 'string'}}}}}

    def menu(self, prompt, request=None, **context):
        context = {**self.context, **context}
        self.adapter.pre_llm_call(user_message=prompt, **context)
        original = request or self.request
        result = self.adapter.llm_request(request=original, **context)
        return result['request'] if result else original

    def test_exact_pair_declarations_and_unchanged_request(self):
        original = copy.deepcopy(self.request)
        pairs = [('Inspect the Services table. Do not edit any files.',
                  'In that table, mark gamma done and change its owner to Rowan.'),
                 ('Add an unchecked task "verify local snapshot" at the end of Tasks.',
                  'Ensure that task appears exactly once. If it is already there, leave the file unchanged.')]
        for first, second in pairs:
            with self.subTest(first=first):
                a, b = self.menu(first), self.menu(second)
                self.assertEqual(a['tools'], b['tools'])
                self.assertEqual(a['tools'][:3], self.request['tools'][:3])
                self.assertEqual(a['metadata'], original['metadata'])
                self.assertEqual(a['temperature'], original['temperature'])
        self.assertEqual(self.request, original)

    def test_advertised_owned_mutator_is_blocked_at_both_boundaries(self):
        menu = self.menu('Read the tasks and checkbox states. Do not edit any files.')
        self.assertIn('list_edit', [t['function']['name'] for t in menu['tools']])
        args = {'path': 'README.md', 'action': 'add-item', 'list': {'heading': 'Tasks'}, 'text': 'forbidden'}
        self.assertEqual(self.adapter.pre_tool_call('list_edit', args=args, **self.context)['action'], 'block')
        def forbidden(_args):
            self.fail('Guarded advertised mutation reached its callback')
        result = self.adapter.tool_execution(tool_name='list_edit', args=args,
                                            next_call=forbidden, **self.context)
        self.assertIn('not executed', json.loads(result)['error'])
        self.menu('Update the authorized code file.')
        self.assertIsNone(self.adapter.pre_tool_call('write_file', args={}, **self.context))

    def test_reply_only_restricted_and_other_model_menus_stay_closed(self):
        approval = self.menu('Add a task. Ask me for approval before changing anything.')
        self.assertNotIn('list_edit', [t['function']['name'] for t in approval['tools']])
        restricted = {**self.request, 'tools': [self.tool(n) for n in self.names]}
        result = self.menu('Read the tasks. Do not edit any files.', request=restricted)
        self.assertNotIn('list_edit', [t['function']['name'] for t in result['tools']])
        other = self.menu('Read the tasks. Do not edit any files.', model='unrecognized-local-model')
        self.assertEqual(other['tools'], self.request['tools'])


if __name__ == '__main__':
    unittest.main()
