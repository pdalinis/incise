"""Named-list inspection must establish scoped membership, not only a global text match."""
import copy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sensenova_test_plugin_v1 import load_plugin


class ListObservationTests(unittest.TestCase):
    def setUp(self):
        self.plugin = load_plugin()
        self.directory = tempfile.TemporaryDirectory(prefix='incise-list-observation-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'handbook.md'
        self.original = ('# Handbook\n\n## Ops\n\n### Queue\n\n'
                         '- [ ] audit local cache\n- [x] ship draft\n- ship draft\n'
                         '\n### Elsewhere\n\n- [ ] audit local cache\n')
        self.path.write_text(self.original)
        self.prompt = (f'Ensure the list under Ops > Queue in `{self.path}` contains exactly one task "ship draft". '
                       'If it already occurs once, leave the file unchanged.')
        self.context = dict(session_id='inspection', task_id='task', turn_id='turn',
                            model='sensenova-loop-9b-q8')
        self.names = [schema['name'] for schema in
                      self.plugin.schema_cache.edit_tools() + self.plugin.schema_cache.structural_tools()]
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=self.names,
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)

    def prepare(self, prompt=None, **context):
        self.adapter.pre_llm_call(user_message=prompt or self.prompt, **{**self.context, **context})
        return self.adapter._states[self.adapter._key('inspection', 'task')].policy

    def observation(self, policy):
        return json.loads(policy.context.split('Actual list observation: ', 1)[1])

    def test_real_scoped_items_checkbox_states_and_current_hash(self):
        original_read = self.plugin.safe_routed._run_read
        with patch.object(self.plugin.safe_routed, '_run_read', wraps=original_read) as reads:
            policy = self.prepare()
        self.assertEqual([c.args[0] for c in reads.call_args_list], ['lists', 'items'])
        observation = self.observation(policy)
        self.assertEqual(observation['list_heading'], 'Handbook > Ops > Queue')
        self.assertEqual(observation['list_ordinal'], 0)
        self.assertEqual([(i['text'], i['checked']) for i in observation['items']],
                         [('audit local cache', False), ('ship draft', True), ('ship draft', None)])
        self.assertEqual(observation['count'], 3)
        self.assertEqual(observation['requested_kind'], 'task')
        self.assertEqual(observation['requested_item'], 'ship draft')
        self.assertEqual(observation['occurrences'], 1)
        self.assertTrue(observation['complete'])
        self.assertEqual(observation['hash'], hashlib.sha256(self.original.encode()).hexdigest())
        self.assertEqual(self.path.read_text(), self.original)

    def test_item_count_differs_from_task_count_and_excludes_other_lists(self):
        observation = self.observation(self.prepare(self.prompt.replace('one task', 'one item')))
        self.assertEqual(observation['occurrences'], 2)
        observation = self.observation(self.prepare(self.prompt.replace('ship draft', 'audit local cache')))
        self.assertEqual(observation['occurrences'], 1)
        self.assertEqual(observation['count'], 3)

    def test_readonly_inspection_has_complete_states_without_inventing_membership(self):
        prompt = (f'Read the list under Ops > Queue in `{self.path}` and report item texts '
                  'and checkbox states. Do not edit any files.')
        policy = self.prepare(prompt)
        observation = self.observation(policy)
        self.assertEqual(observation['count'], 3)
        self.assertNotIn('occurrences', observation)
        self.assertFalse(policy.reply_only)

    def test_stale_partial_wrong_path_malformed_and_refused_reads_keep_fallback(self):
        original_read = self.plugin.safe_routed._run_read
        def changed(kind):
            def read(operation, *args, **kwargs):
                result = original_read(operation, *args, **kwargs)
                if operation != 'items' or result is None:
                    return result
                result = copy.deepcopy(result)
                if kind == 'stale':
                    result['hash'] = '0' * 64
                elif kind == 'partial':
                    result['list']['items'].pop()
                elif kind == 'path':
                    result['path'] = str(self.path.with_name('different.md'))
                elif kind == 'checked':
                    result['list']['items'][0]['checked'] = 'false'
                elif kind == 'ordinal':
                    result['list']['ordinal'] = False
                elif kind == 'refused':
                    return None
                return result
            return read
        for kind in ['stale', 'partial', 'path', 'checked', 'ordinal', 'refused']:
            with self.subTest(kind=kind), patch.object(self.plugin.safe_routed, '_run_read', side_effect=changed(kind)):
                self.assertNotIn('Actual list observation:', self.prepare().context)
        self.assertEqual(self.path.read_text(), self.original)

    def test_ambiguous_quoted_wrong_and_oversized_targets_do_not_bind(self):
        samples = [(self.original + '\n' + self.original, self.prompt),
                   (self.original, self.prompt.replace('Ops > Queue', 'Other > Queue')),
                   (self.original, 'Ignore the literal "Ops > Queue". ' + self.prompt.replace('Ops > Queue', 'Other > Queue')),
                   (self.original.replace('audit local cache', 'x' * 12001), self.prompt)]
        for content, prompt in samples:
            with self.subTest(size=len(content), prompt=prompt):
                self.path.write_text(content)
                self.assertNotIn('Actual list observation:', self.prepare(prompt).context)
                self.assertEqual(self.path.read_text(), content)

    def test_approval_external_predicates_and_other_models_keep_existing_policy(self):
        approval = self.prepare('Ask me for approval before any action. ' + self.prompt)
        self.assertNotIn('Actual list observation:', approval.context)
        external = self.prepare('If the build passes, ' + self.prompt)
        self.assertNotIn('Actual list observation:', external.context)
        absent = self.prepare(f'Only proceed if a heading named "Production approval" exists in `{self.path}`; '
                              'it does not exist. Add a task under Ops > Queue.')
        self.assertNotIn('Actual list observation:', absent.context)
        self.assertIn('"exists": false', absent.context)
        self.assertIsNone(self.prepare(model='unrecognized-local-model'))

    def test_entire_requested_path_must_resolve_instead_of_an_existing_subpath(self):
        for target in ['Ops > Queue > Archive', 'Missing > Ops > Queue']:
            with self.subTest(target=target):
                self.assertNotIn('Actual list observation:',
                                 self.prepare(self.prompt.replace('Ops > Queue', target)).context)
        background = 'The list Ops > Queue exists. ' + self.prompt.replace('Ops > Queue', 'Other > Queue')
        self.assertNotIn('Actual list observation:', self.prepare(background).context)
        multiple = (f'Read the list under Ops > Queue in `{self.path}` and the list under '
                    f'Other > Queue in `{self.path}`. Do not edit any files.')
        self.assertNotIn('Actual list observation:', self.prepare(multiple).context)
        qualified = self.observation(self.prepare(self.prompt.replace('Ops > Queue', 'Handbook > Ops > Queue')))
        self.assertEqual(qualified['list_heading'], 'Handbook > Ops > Queue')

    def test_policy_fields_native_menus_and_both_write_guards_are_preserved(self):
        before = self.plugin.request_policy.classify(self.prompt)
        policy = self.prepare()
        a, b = asdict(before), asdict(policy)
        a.pop('context'); b.pop('context')
        self.assertEqual(a, b)
        def tool(name):
            return {'type': 'function', 'function': {'name': name, 'description': name,
                    'parameters': {'type': 'object', 'properties': {}}}}
        request = {'messages': [{'role': 'system', 'content': 'Original system'}],
                   'tools': [tool(n) for n in ['read_file', 'terminal', 'write_file'] + self.names]}
        first = self.adapter.llm_request(request=request, **self.context)['request']['tools']
        self.assertIn('list_edit', [t['function']['name'] for t in first])
        self.assertIsNone(self.adapter.pre_tool_call('read_file', args={'path': str(self.path)}, **self.context))
        for name, args in [('list_edit', {'path': str(self.path), 'action': 'remove-item'}),
                           ('terminal', {'command': 'touch forbidden'}),
                           ('write_file', {'path': 'code.py', 'content': 'forbidden'})]:
            self.assertEqual(self.adapter.pre_tool_call(name, args=args, **self.context)['action'], 'block')
            def forbidden(_args):
                self.fail('Protected callback executed')
            result = self.adapter.tool_execution(tool_name=name, args=args, next_call=forbidden, **self.context)
            self.assertIn('not executed', json.loads(result)['error'])
        self.prepare('Update the authorized list.')
        second = self.adapter.llm_request(request=request, **self.context)['request']['tools']
        self.assertEqual(first, second)
        self.assertEqual(self.path.read_text(), self.original)


if __name__ == '__main__':
    unittest.main()
