"""Answer-source references are user-request metadata, never file evidence."""
import copy
from dataclasses import asdict
import json
import unittest
from unittest.mock import patch

import test_sensenova_execution_receipt_v1 as existing


MARKER = 'Actual user-request answer scope: '


class AnswerScopeTests(unittest.TestCase):
    setUp = existing.ExecutionReceiptTests.setUp
    prepare = existing.ExecutionReceiptTests.prepare
    read_result = existing.ExecutionReceiptTests.read_result
    run_tool = existing.ExecutionReceiptTests.run_tool

    def question(self):
        return self.prompt + ' After completing every read, report the exact release versions in both documents.'

    def scope(self, state):
        return json.loads(state.policy.context.split(MARKER, 1)[1])

    def test_final_group_is_separate_from_preliminary_read(self):
        state = self.prepare(self.question())
        self.assertEqual(self.scope(state), {
            'schema_version': 1, 'source': 'user-request',
            'answer_source_files': ['handbook.md', 'appendix.md'],
            'other_read_steps': ['guide one.md']})
        before = asdict(self.plugin.request_policy.classify(self.question()))
        after = asdict(state.policy)
        before.pop('context'); after.pop('context')
        self.assertEqual(before, after)
        self.assertIn('not file inspection', state.policy.context)
        self.assertIn('Continue remaining requested steps', state.policy.context)

    def test_arbitrary_unicode_paths_and_files_reference(self):
        prompt = ('Read `source notes.md`, then read `手册.md` and `résumé.md` individually. '
                  'Give the requested values from these two files. Do not edit any files.')
        state = self.prepare(prompt)
        self.assertEqual(self.scope(state)['answer_source_files'], ['手册.md', 'résumé.md'])
        self.assertEqual(self.scope(state)['other_read_steps'], ['source notes.md'])

    def test_metadata_needs_no_inspection_and_contains_no_answer_values(self):
        with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('No source read')):
            state = self.prepare(self.question())
        self.assertEqual(state.read_progress.observations, [])
        value = self.scope(state)
        self.assertEqual(set(value), {'schema_version', 'source', 'answer_source_files', 'other_read_steps'})
        original = self.read_result()
        original['content'] = '1|Package 7.2 adds support.\n2|The previous release was 7.1.'
        before = copy.deepcopy(original)
        result = self.run_tool('read_file', {'path': 'guide one.md'}, original)
        self.assertEqual({k: v for k, v in result.items() if k != existing.KEY}, before)
        self.assertNotIn('incomplete_reply_contract', result[existing.KEY])
        self.assertNotIn('7.2', json.dumps(result[existing.KEY]))
        self.assertNotIn('7.1', json.dumps(value))

    def test_ambiguity_decoys_revisions_and_explicit_new_paths_keep_fallback(self):
        endings = [
            ' Quote "report the versions in both documents".',
            ' Report the versions in both documents, including guide.md.',
            ' Report both documents, but skip the second.',
            ' Report both files and both documents.',
            ' Report both documents if the build passes.',
            ' Both documents should stay unchanged. Then report the result.',
            ' Report both documents. Instead, discuss the earlier source.',
            ' Report both documents and then tell me their names.',
        ]
        for end in endings:
            with self.subTest(end=end):
                state = self.prepare(self.prompt + end)
                self.assertNotIn(MARKER, state.policy.context if state.policy else '')
        duplicate = self.question().replace('appendix.md', './handbook.md')
        self.assertNotIn(MARKER, self.prepare(duplicate).policy.context)

    def test_other_models_single_pair_and_approval_remain_unchanged(self):
        for prompt, model in [
                (self.question(), 'gemma'),
                ('Read handbook.md and appendix.md. Report both documents. Do not edit any files.', self.ctx['model']),
                ('Ask me for approval before any action. ' + self.question(), self.ctx['model'])]:
            with self.subTest(prompt=prompt, model=model):
                state = self.prepare(prompt, model=model)
                self.assertNotIn(MARKER, state.policy.context if state.policy else '')

    def test_scope_preserves_read_permissions_and_write_veto(self):
        self.prepare(self.question())
        self.assertIsNone(self.adapter.pre_tool_call('read_file', args={'path': 'handbook.md'}, **self.ctx))
        self.assertIsNone(self.adapter.pre_tool_call('terminal', args={'command': 'pwd'}, **self.ctx))
        self.assertEqual(self.adapter.pre_tool_call(
            'terminal', args={'command': 'touch forbidden'}, **self.ctx)['action'], 'block')
        self.assertEqual(self.adapter.pre_tool_call(
            'frontmatter_edit', args={'path': 'handbook.md', 'action': 'set'}, **self.ctx)['action'], 'block')


if __name__ == '__main__':
    unittest.main()
