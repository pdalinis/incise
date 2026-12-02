"""An existing suffix list cannot satisfy a missing fully requested address."""
import copy
from dataclasses import asdict
import hashlib
import json
import unittest
from unittest.mock import patch

import test_sensenova_list_observation_v1 as existing


class AbsentListAddressTests(unittest.TestCase):
    setUp = existing.ListObservationTests.setUp
    prepare = existing.ListObservationTests.prepare

    def absent(self, policy):
        return json.loads(policy.context.split('Actual absent-list address observation: ', 1)[1])

    def test_there_once_has_the_same_scoped_presence_data(self):
        original = self.prepare()
        there = self.prepare(self.prompt.replace('already occurs once', 'is already there once'))
        self.assertEqual(original.context, there.context)

    def test_missing_ancestor_and_descendant_are_actual_absent_addresses(self):
        for target in ['Unknown > Ops > Queue', 'Ops > Queue > Archived']:
            with self.subTest(target=target):
                prompt = self.prompt.replace('Ops > Queue', target).replace(
                    'already occurs once', 'is already there once')
                policy = self.prepare(prompt)
                observation = self.absent(policy)
                self.assertEqual(observation['requested_heading'], target)
                self.assertIs(observation['requested_list_exists'], False)
                self.assertIs(observation['requested_heading_exists'], False)
                self.assertEqual(observation['readers'], ['lists', 'outline'])
                self.assertEqual(observation['hash'], hashlib.sha256(self.original.encode()).hexdigest())
                self.assertNotIn('occurrences', observation)
                self.assertNotIn('items', observation)
                self.assertTrue(policy.reply_only)
                self.assertEqual(policy.kind, 'absent-list')
                self.assertNotIn('outline', observation)
                self.assertEqual(self.path.read_text(), self.original)

    def test_existing_heading_without_list_is_not_a_missing_heading_claim(self):
        self.path.write_text(self.original + '\n### Empty\n\nNo list yet.\n')
        observation = self.absent(self.prepare(self.prompt.replace('Ops > Queue', 'Ops > Empty')))
        self.assertTrue(observation['requested_heading_exists'])
        self.assertFalse(observation['requested_list_exists'])

    def test_projection_flags_cannot_name_the_existing_parent(self):
        prompt = self.prompt.replace('Ops > Queue', 'Ops > Queue > Archived')
        policy = self.prepare(prompt)
        value = self.absent(policy)
        self.assertEqual(value['schema_version'], 2)
        self.assertEqual(value['requested_heading'], 'Ops > Queue > Archived')
        self.assertNotIn('exists', value)
        self.assertNotIn('heading_exists', value)
        self.assertFalse(value['requested_list_exists'])
        self.assertFalse(value['requested_heading_exists'])
        self.assertIn('These fields say nothing about whether shorter parent paths exist.', policy.context)
        summary = self.plugin.safe_routed._run_read('lists', str(self.path))
        source = self.plugin.safe_routed.absent_list_observation(
            str(self.path), value['requested_heading'], summary)
        self.assertEqual(source['schema_version'], 1)
        self.assertIn('Queue', source['outline'])
        self.assertEqual(source['hash'], value['hash'])
        self.assertFalse(source['exists'])
        self.assertFalse(source['heading_exists'])
        self.assertNotIn('outline', value)

    def test_absent_observation_requires_complete_matching_outline_and_inventory(self):
        read = self.plugin.safe_routed._run_read
        prompt = self.prompt.replace('Ops > Queue', 'Unknown > Ops > Queue')
        for kind in ['stale', 'path', 'refused', 'malformed', 'partial', 'header-only', 'inventory']:
            def changed(operation, *args, **kwargs):
                result = read(operation, *args, **kwargs)
                if result is None:
                    return result
                result = copy.deepcopy(result)
                if kind == 'inventory' and operation == 'lists':
                    result['text'] += '\nmalformed inventory line'
                if operation != 'outline':
                    return result
                if kind == 'stale':
                    result['hash'] = '0' * 64
                elif kind == 'path':
                    result['path'] = str(self.path.with_name('wrong.md'))
                elif kind == 'refused':
                    return None
                elif kind == 'malformed':
                    result['text'] = 'not a complete outline'
                elif kind == 'partial':
                    result['text'] = '\n'.join(result['text'].splitlines()[:-1])
                elif kind == 'header-only':
                    result['text'] = result['text'].splitlines()[0]
                return result
            with self.subTest(kind=kind), patch.object(self.plugin.safe_routed, '_run_read', side_effect=changed):
                self.assertNotIn('Actual absent-list address observation:', self.prepare(prompt).context)

    def test_absence_preserves_policy_fields_and_both_write_vetoes(self):
        prompt = self.prompt.replace('Ops > Queue', 'Unknown > Ops > Queue')
        before = asdict(self.plugin.request_policy.classify(prompt))
        after = asdict(self.prepare(prompt))
        for field in ['context', 'kind', 'reply_only']:
            before.pop(field); after.pop(field)
        self.assertEqual(before, after)
        for name, args in [('list_edit', {'path': str(self.path), 'action': 'add-item'}),
                           ('terminal', {'command': 'touch forbidden'})]:
            self.assertEqual(self.adapter.pre_tool_call(name, args=args, **self.context)['action'], 'block')
            def forbidden(_args):
                self.fail('A write callback executed for an absent guarded target')
            result = self.adapter.tool_execution(tool_name=name, args=args, next_call=forbidden, **self.context)
            self.assertIn('not executed', json.loads(result)['error'])
        self.assertEqual(self.path.read_text(), self.original)

    def test_terminal_absence_requests_actual_final_with_foreign_tools_retained(self):
        prompt = self.prompt.replace('Ops > Queue', 'Unknown > Ops > Queue')
        policy = self.prepare(prompt)
        schemas = self.plugin.schema_cache.edit_tools() + self.plugin.schema_cache.structural_tools()
        tools = [{'type': 'function', 'function': schema} for schema in schemas]
        tools += [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                  for name in ['read_file', 'terminal', 'search_files']]
        request = {'messages': [{'role': 'system', 'content': 'Native Hermes system'},
                                {'role': 'user', 'content': prompt}], 'tools': tools,
                   'tool_choice': 'auto'}
        result = self.adapter.llm_request(request=request, **self.context)['request']
        self.assertEqual([tool['function']['name'] for tool in result['tools']],
                         ['read_file', 'terminal', 'search_files'])
        self.assertEqual(result['tool_choice'], 'none')
        self.assertEqual(result['messages'][-1]['content'], policy.context)
        self.assertNotIn('Handbook > Ops > Queue', policy.context)
        self.assertEqual(self.path.read_text(), self.original)
        for choice in ['none', 'required', {'type': 'function', 'function': {'name': 'read_file'}}]:
            with self.subTest(choice=choice):
                request['tool_choice'] = choice
                output = self.adapter.llm_request(request=request, **self.context)['request']
                self.assertEqual(output['tool_choice'], choice)
        request.pop('tool_choice')
        output = self.adapter.llm_request(request=request, **self.context)['request']
        self.assertEqual(output['tool_choice'], 'none')

    def test_stale_turn_cannot_select_absence_final_mode(self):
        self.prepare(self.prompt.replace('Ops > Queue', 'Unknown > Ops > Queue'))
        request = {'messages': [{'role': 'system', 'content': 'Native Hermes system'}],
                   'tools': [{'type': 'function', 'function': {'name': 'read_file', 'parameters': {}}}]}
        result = self.adapter.llm_request(request=request, **{**self.context, 'turn_id': 'stale'})
        self.assertNotEqual((result['request'] if result else request).get('tool_choice'), 'none')

    def test_additional_inspection_retains_tools_and_write_veto(self):
        prompt = self.prompt.replace('Ops > Queue', 'Unknown > Ops > Queue')
        prompt = 'Read the release notes. ' + prompt
        policy = self.prepare(prompt)
        self.assertTrue(policy.has_remaining_steps)
        self.assertFalse(policy.reply_only)
        self.assertEqual(policy.kind, 'absent-list')
        tools = [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                 for name in ['read_file', 'terminal', 'search_files', 'md_lists']]
        result = self.adapter.llm_request(
            request={'messages': [{'role': 'system', 'content': 'Native Hermes system'},
                                   {'role': 'user', 'content': prompt}], 'tools': tools},
            **self.context)['request']
        self.assertEqual(result['tools'], tools)
        self.assertNotEqual(result.get('tool_choice'), 'none')
        self.assertEqual(self.adapter.pre_tool_call(
            'list_edit', args={'path': str(self.path), 'action': 'add-item'},
            **self.context)['action'], 'block')

    def test_external_predicates_and_quoted_decoys_do_not_gain_absence_claims(self):
        prompt = self.prompt.replace('Ops > Queue', 'Unknown > Ops > Queue')
        for text in ['If the build passes, ' + prompt,
                     'Ask me for approval before any action. ' + prompt,
                     'Quote this request: "' + prompt.replace('"ship draft"', '`ship draft`') + '"']:
            with self.subTest(text=text):
                policy = self.prepare(text)
                self.assertNotIn('Actual absent-list address observation:', policy.context if policy else '')


if __name__ == '__main__':
    unittest.main()
