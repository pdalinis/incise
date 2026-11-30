"""Public synthetic histories only; no inference, files or executor simulation."""
import copy
import unittest

from lfm3_deferred_schema import DeferredSchemaHistory


def tool(name):
    return {'type': 'function', 'function': {'name': name, 'description': 'Public CPU fixture.',
                                          'parameters': {'type': 'object', 'properties': {}}}}


def history():
    first = {'tools': [tool('md_focus')], 'messages': [{'role': 'user', 'content': 'Public task.'}]}
    second = copy.deepcopy(first)
    second['tools'].append(tool('focus_list_check'))
    second['messages'] += [{'role': 'assistant', 'content': 'inspect'},
                           {'role': 'tool', 'content': 'Selected public target.'}]
    third = copy.deepcopy(second)
    third['tools'] = copy.deepcopy(first['tools'])
    third['messages'] += [{'role': 'assistant', 'content': 'edit'}, {'role': 'tool', 'content': 'Applied.'}]
    return first, second, third


class DeferredSchemaTests(unittest.TestCase):
    def test_declarations_move_and_prior_history_is_immutable(self):
        inputs = history()
        originals = copy.deepcopy(inputs)
        transformer = DeferredSchemaHistory()
        first, second, third = [transformer.append(value) for value in inputs]
        self.assertEqual(first, inputs[0])
        self.assertTrue(second['tools'][1]['function']['defer_loading'])
        self.assertIn('<additional_tools>', second['messages'][-1]['content'])
        self.assertIn('focus_list_check', second['messages'][-1]['content'])
        self.assertEqual(third['messages'][:len(second['messages'])], second['messages'])
        self.assertIn('<additional_tools>\n\n</additional_tools>', third['messages'][-1]['content'])
        self.assertEqual(third['tools'], first['tools'])
        self.assertEqual(inputs, originals)

    def test_rewrites_and_removed_static_tools_refuse(self):
        for mutate in (lambda r: r['tools'].pop(0),
                       lambda r: r['messages'][0].update(content='rewritten'),
                       lambda r: r['tools'][0]['function'].update(description='changed')):
            transformer = DeferredSchemaHistory()
            first, second, _ = history()
            transformer.append(first)
            mutate(second)
            with self.assertRaises(ValueError): transformer.append(second)

    def test_schema_transition_requires_new_text_tool_response_and_can_retry_validation(self):
        transformer = DeferredSchemaHistory()
        first, second, _ = history()
        transformer.append(first)
        invalid = copy.deepcopy(second)
        invalid['messages'][-1]['role'] = 'user'
        with self.assertRaisesRegex(ValueError, 'tool response'): transformer.append(invalid)
        result = transformer.append(second)
        self.assertTrue(result['tools'][-1]['function']['defer_loading'])

    def test_duplicate_and_predeferred_tools_refuse(self):
        first, _, _ = history()
        invalid = copy.deepcopy(first)
        invalid['tools'].append(copy.deepcopy(invalid['tools'][0]))
        with self.assertRaisesRegex(ValueError, 'uniquely'): DeferredSchemaHistory().append(invalid)
        first['tools'][0]['function']['defer_loading'] = True
        with self.assertRaisesRegex(ValueError, 'already defer'): DeferredSchemaHistory().append(first)


if __name__ == '__main__': unittest.main()
