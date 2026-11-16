import copy
import unittest
import lfm3_release_instruction as control


class ReleaseInstructionTests(unittest.TestCase):
    def test_only_release_task_and_new_seeds_are_selected(self):
        self.assertEqual([t['id'] for t in control.load_tasks()], ['release-bump'])
        self.assertEqual(control.SEEDS, (810, 811))

    def test_both_conditions_keep_native_writes_hidden(self):
        task = control.load_tasks()[0]
        for condition in control.CONDITIONS:
            p = {'model': control.d.original.MODEL_ID, 'seed': 810, 'max_tokens': 8192,
                 **control.sampling.settings('original'),
                 'messages': [{'role': 'user', 'content': control.d.original.prompt_for(task)}],
                 'tools': [{'function': {'name': name}} for name in ['read', 'frontmatter_release_target']]}
            m = {'capsules': {control.capsule_key(task['id'], condition): {'first_request': copy.deepcopy(p)}}}
            self.assertEqual(control.verify_requests([p], task, condition, 810, m), [])
            p['tools'].append({'function': {'name': 'write'}})
            self.assertTrue(control.verify_requests([p], task, condition, 810, m))


if __name__ == '__main__':
    unittest.main()
