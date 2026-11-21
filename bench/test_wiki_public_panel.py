"""Public workflow goldens, preservation, typing and host-boundary checks."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import incise_ops
import wiki_public_panel as panel

BINARY = panel.ROOT / 'target/debug/incise'


@unittest.skipUnless(BINARY.is_file(), 'Build the CLI first')
class PublicPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='incise-public-panel-test-')
        cls.work = Path(cls.temporary.name).resolve() / 'panel'
        cls.frozen = panel.population()
        cls.manifest = panel.prepare(cls.work, BINARY, '2026-11-21')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def text(self, number, key):
        return (self.work / f'goldens/public-{number:03d}/docs/{key}.md').read_text()

    def test_all_original_prompts_and_source_bytes_are_retained(self):
        self.assertEqual([t['prompt'] for t in self.manifest['tasks']], [t['prompt'] for t in self.frozen['tasks']])
        for key, (name, _) in panel.DOCUMENTS.items():
            self.assertEqual((self.work / f'snapshot/docs/{key}.md').read_bytes(),
                             (panel.ROOT / 'bench/synthetic/lfm3-fresh-v1' / name).read_bytes())
        self.assertEqual(panel.population(), self.frozen)

    def test_exact_body_and_heading_promotion_keep_stamp_outside_notes(self):
        text = self.text(11, 'fern')
        self.assertEqual(text.split('## Notes\n', 1)[1].strip(), 'Keep the rollback record for sixty days.')
        self.assertLess(text.index('<!-- updated '), text.index('## Releases'))
        promoted = self.text(13, 'fern')
        self.assertIn('\n# Notes\n', promoted)
        self.assertLess(promoted.index('<!-- updated '), promoted.index('# Notes'))

    def test_metadata_goldens_preserve_yaml_types_visible_heading_and_escapes(self):
        self.assertIn('\nreview_count: 2\n', self.text(15, 'atlas'))
        self.assertIn('\ndraft: true\n', self.text(16, 'atlas'))
        # YAML's empty scalar is null; the key must survive the clear operation.
        self.assertIn('\ntitle:\n', self.text(17, 'atlas'))
        for number, key, expected_type in [(15, 'review_count', 'integer'), (16, 'draft', 'boolean'), (17, 'title', 'null')]:
            report = incise_ops.frontmatter_get(self.text(number, 'atlas'), key)
            self.assertEqual(report['keys'][0]['type'], expected_type)
        for number in range(14, 19):
            text = self.text(number, 'atlas')
            self.assertIn('\n# Atlas service registry\n', text)
            self.assertIn(r'east \| west', text)
            self.assertIn(r'C:\cache\atlas', text)
            self.assertIn('Historical owner: Rafi.', text)
        self.assertNotIn('\nmaintainer:', self.text(18, 'atlas'))

    def test_nested_checklist_literal_data_and_multifile_scope(self):
        self.assertIn('- [ ] Archive note: `$(printf keep)`', self.text(5, 'cedar'))
        self.assertIn('- [x] notify on-call\n  - [ ] capture smoke log', self.text(7, 'cedar'))
        self.assertEqual(self.manifest['tasks'][18]['changed_files'], ['docs/atlas.md', 'docs/cedar.md'])
        for key in ['atlas', 'cedar']:
            self.assertEqual(self.text(19, key).count('<!-- updated 2026-11-21 -->'), 1)
        self.assertEqual(self.manifest['tasks'][19]['expected_files'], self.manifest['baseline_files'])
        self.assertEqual(self.manifest['tasks'][19]['changed_files'], [])

    def test_scripts_keep_goldens_out_of_calls_and_cover_each_operation(self):
        for task in self.manifest['tasks']:
            before = copy.deepcopy(task)
            for condition in ['control', 'focus']:
                calls = panel.calls_for(task, condition)
                self.assertEqual(calls[0], panel.call('read', path='INDEX.md'))
                self.assertEqual(calls[1], panel.call('read', path='docs/AGENTS.md'))
                self.assertLess(len(calls), 24)
                self.assertTrue(all(set(c) == {'name', 'arguments'} for c in calls))
                if task['operations']:
                    self.assertEqual(calls[2]['name'], 'date')
                else:
                    self.assertFalse(any(c['name'].startswith('focus_') or c['name'].endswith('_edit') for c in calls))
            self.assertEqual(task, before)

    def test_oracle_disagreement_is_fatal_and_work_is_never_overwritten(self):
        path = self.work / 'disagreement.md'
        shutil.copyfile(self.work / 'snapshot/docs/atlas.md', path)
        with patch.object(incise_ops, 'apply_op', return_value=('wrong\n', None)):
            with self.assertRaisesRegex(RuntimeError, 'CLI/oracle mismatch'):
                panel.semantic(BINARY, path, 'frontmatter-set', {'key': 'draft', 'value': True})
        with self.assertRaises(FileExistsError):
            panel.prepare(self.work, BINARY, '2026-11-21')
        with self.assertRaisesRegex(RuntimeError, 'temporary directory'):
            panel.prepare(panel.ROOT / 'bench/do-not-create', BINARY, '2026-11-21')


if __name__ == '__main__':
    unittest.main()
