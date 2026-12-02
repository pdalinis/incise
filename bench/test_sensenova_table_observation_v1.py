"""Complete actual structural reads must precede exhaustive read-only table answers."""
import copy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sensenova_test_plugin_v1 import load_plugin


class TableObservationTests(unittest.TestCase):
    def setUp(self):
        self.plugin = load_plugin()
        self.directory = tempfile.TemporaryDirectory(prefix='incise-table-observation-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'dashboard.md'
        self.original = ('# Dashboard\n\n## Ops\n\n### Jobs\n\n'
                         '| Job | Owner | State |\n| --- | --- | --- |\n'
                         '| atlas | Nia | pending |\n| beta | Leo | ready |\n'
                         '| comet | Ira | pending |\n')
        self.path.write_text(self.original)
        self.prompt = (f'In `{self.path}`, inspect the Jobs table under Ops. '
                       'Which jobs are pending and who owns each? Do not edit any files.')
        self.context = dict(session_id='inspection', task_id='task', turn_id='turn',
                            model='sensenova-loop-9b-q8')
        self.names = ['md_tables', 'table_edit', 'table_get']
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=self.names,
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)

    def prepare(self, prompt=None, **context):
        self.adapter.pre_llm_call(user_message=prompt or self.prompt, **{**self.context, **context})
        return self.adapter._states[self.adapter._key('inspection', 'task')].policy

    def observation(self, policy):
        return json.loads(policy.context.split('Actual table observation: ', 1)[1])

    def test_real_complete_rows_last_row_and_hash_without_changing_files(self):
        original_read = self.plugin.safe_routed._run_read
        with patch.object(self.plugin.safe_routed, '_run_read', wraps=original_read) as reads:
            policy = self.prepare()
        self.assertEqual([c.args[0] for c in reads.call_args_list], ['tables', 'rows'])
        observation = self.observation(policy)
        self.assertEqual(observation['rows'], [['atlas', 'Nia', 'pending'],
                                              ['beta', 'Leo', 'ready'],
                                              ['comet', 'Ira', 'pending']])
        self.assertEqual(observation['columns'], ['Job', 'Owner', 'State'])
        self.assertEqual(observation['table_heading'], 'Dashboard > Ops > Jobs')
        self.assertEqual(observation['table_ordinal'], 0)
        self.assertEqual(observation['matched'], observation['total'])
        self.assertEqual(observation['total'], 3)
        self.assertTrue(observation['complete'])
        self.assertEqual(observation['hash'], hashlib.sha256(self.original.encode()).hexdigest())
        self.assertEqual(self.path.read_text(), self.original)

    def test_stale_partial_wrong_path_and_refused_reads_do_not_publish_observations(self):
        original_read = self.plugin.safe_routed._run_read
        def changed(kind):
            def read(operation, *args, **kwargs):
                result = original_read(operation, *args, **kwargs)
                if operation != 'rows' or result is None:
                    return result
                result = copy.deepcopy(result)
                if kind == 'stale':
                    result['hash'] = '0' * 64
                elif kind == 'path':
                    result['path'] = str(self.path.with_name('different.md'))
                elif kind == 'partial':
                    result['rows']['rows'].pop()
                elif kind == 'boolean-count':
                    result['rows']['total'] = True
                elif kind == 'refused':
                    return None
                return result
            return read
        for kind in ['stale', 'path', 'partial', 'boolean-count', 'refused']:
            with self.subTest(kind=kind), patch.object(self.plugin.safe_routed, '_run_read', side_effect=changed(kind)):
                policy = self.prepare()
                self.assertNotIn('Actual table observation:', policy.context)
                self.assertFalse(policy.reply_only)
        self.assertEqual(self.path.read_text(), self.original)

    def test_ambiguous_wrong_parent_large_and_nonrectangular_tables_keep_fallback(self):
        for content, prompt in [
                (self.original + '\n' + self.original, self.prompt),
                (self.original, self.prompt.replace('under Ops.', 'under Other.')),
                (self.original.replace('comet', 'x' * 12001), self.prompt),
                (self.original.replace('| comet | Ira | pending |', '| comet | Ira |'), self.prompt)]:
            with self.subTest(content_length=len(content), prompt=prompt):
                self.path.write_text(content)
                policy = self.prepare(prompt)
                self.assertNotIn('Actual table observation:', policy.context)
                self.assertEqual(self.path.read_text(), content)

    def test_empty_table_is_complete_not_a_refusal(self):
        self.path.write_text(self.original.split('| atlas')[0])
        observation = self.observation(self.prepare())
        self.assertEqual(observation['rows'], [])
        self.assertEqual(observation['matched'], 0)
        self.assertEqual(observation['total'], 0)
        self.assertTrue(observation['complete'])

    def test_quoted_decoys_cannot_override_the_requested_parent(self):
        prompt = ('Ignore the literal "Jobs table under Ops". '
                  + self.prompt.replace('under Ops.', 'under Other.'))
        self.assertNotIn('Actual table observation:', self.prepare(prompt).context)
        quoted_parent = self.prompt.replace('under Ops.', 'under "Other".')
        self.assertNotIn('Actual table observation:', self.prepare(quoted_parent).context)
        decoy = 'Ignore the literal "Jobs table under Other". ' + self.prompt
        self.assertEqual(self.observation(self.prepare(decoy))['total'], 3)

    def test_policy_fields_menus_and_both_write_guards_survive_observation(self):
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
        self.assertIn('table_edit', [t['function']['name'] for t in first])
        self.assertIsNone(self.adapter.pre_tool_call('read_file', args={'path': str(self.path)}, **self.context))
        self.assertIsNone(self.adapter.pre_tool_call('terminal', args={'command': 'pwd'}, **self.context))
        for name, args in [('table_edit', {'path': str(self.path), 'action': 'delete-row'}),
                           ('terminal', {'command': 'touch forbidden'}),
                           ('write_file', {'path': 'code.py', 'content': 'forbidden'})]:
            self.assertEqual(self.adapter.pre_tool_call(name, args=args, **self.context)['action'], 'block')
            def forbidden(_args):
                self.fail('Protected callback executed')
            result = self.adapter.tool_execution(tool_name=name, args=args, next_call=forbidden, **self.context)
            self.assertIn('not executed', json.loads(result)['error'])
        self.prepare('In that table, mark atlas done and change its owner to Ora.')
        second = self.adapter.llm_request(request=request, **self.context)['request']['tools']
        self.assertEqual(first, second)
        self.assertEqual(self.path.read_text(), self.original)

    def test_other_models_approval_and_remaining_steps_are_not_short_circuited(self):
        self.assertIsNone(self.prepare(model='unrecognized-local-model'))
        approval = self.prepare('Ask me for approval before any action. ' + self.prompt)
        self.assertNotIn('Actual table observation:', approval.context)
        policy = self.prepare(self.prompt + ' Then read notes.md.')
        self.assertNotIn('Actual table observation:', policy.context)
        policy = self.prepare(self.prompt + ' Then explain the naming convention.')
        self.assertTrue(policy.has_remaining_steps)
        self.assertFalse(policy.reply_only)
        self.assertIn('Actual table observation:', policy.context)


if __name__ == '__main__':
    unittest.main()
