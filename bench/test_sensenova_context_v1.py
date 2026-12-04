"""A standalone file paragraph must reach existing SenseNova prepared routes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from sensenova_test_plugin_v1 import ROOT, BINARY, load_plugin


class ContextTests(unittest.TestCase):
    def test_context_normalization_keeps_body_and_constraints(self):
        normalize = load_plugin().safe_routed.sensenova_routing_prompt
        body = 'Add a sentence saying "first\n\nsecond".\nKeep other bytes.  '
        self.assertEqual(normalize('In docs/notes.md.\n\n' + body), 'In docs/notes.md, ' + body)
        self.assertEqual(normalize('In @`docs/My Notes.md`.\r\n\r\n' + body), 'In @`docs/My Notes.md`, ' + body)
        for prefix in ('In notes.md. Do not edit.', 'In one.md and two.md.', 'In source.rs.', 'Preview only:\nIn notes.md.'):
            prompt = prefix + '\n\n' + body
            self.assertEqual(normalize(prompt), prompt)

    def test_only_sensenova_uses_existing_prepared_append_and_keeps_children(self):
        with tempfile.TemporaryDirectory(prefix='incise-sensenova-context-') as tmp, patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': ''}):
            plugin = load_plugin()
            path = Path(tmp) / 'changes.md'
            shutil.copyfile(ROOT / 'corpus/documents/changelog.md', path)
            before = path.read_text()
            adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',
                standard_tools=['section_edit', 'md_outline'], serialize_write=plugin._serialize_write,
                tool_error=plugin.tool_error, tool_result=plugin.tool_result)
            context = dict(session_id='context', task_id='task', turn_id='turn')
            prompt = f'In {path}.\n\nAdd a sentence to the [1.4.2] release itself -- not to any of its subsections -- saying "This release is a hotfix."'
            adapter.pre_llm_call(user_message=prompt, model='gemma-4', **context)
            self.assertIsNone(adapter._states[adapter._key('context', 'task')].spec)
            adapter.pre_llm_call(user_message=prompt, model='sensenova-loop-9b-q8', **context)
            state = adapter._states[adapter._key('context', 'task')]
            self.assertEqual(state.spec.schema['name'], 'section_append_target')
            result = adapter.execute('section_append_target', {}, **context)
            self.assertTrue(json.loads(result)['changed'])
            heading = '## [1.4.2] - 2026-08-14\n\n'
            self.assertEqual(path.read_text(), before.replace(heading, heading + 'This release is a hotfix.\n\n', 1))
            report = json.loads(subprocess.check_output([BINARY, 'check', path, '--json']))
            self.assertEqual(report['status'], 'clean')


if __name__ == '__main__':
    unittest.main()
