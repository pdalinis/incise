"""Real fallback writes back optional checker context; model efficacy is separate."""
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from sensenova_test_plugin_v1 import BINARY, load_plugin


class FallbackCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='incise-fallback-check-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'doc.md'
        self.path.write_bytes(b'# Body\n\nPreserve this paragraph.  \n')
        self.plugin = load_plugin()
        self.module = importlib.import_module(self.plugin.__name__+'.fallback_check')
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['frontmatter_edit', 'table_edit', 'md_tables'],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='fallback', task_id='task', turn_id='one',
                        model='sensenova-loop-9b-q8')
        self.state = self.plugin.safe_routed.RoutedState('one', None, sense_nova=True)
        self.state.ordinary_coding = True
        self.adapter._states[('fallback', 'task')] = self.state
        env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY.resolve()),
                                     'INCISE_HERMES_VERIFIED_REPORT': '1'})
        env.start()
        self.addCleanup(env.stop)

    def request(self):
        return {'model': self.ctx['model'], 'messages': [{'role': 'system', 'content': 'Native operator'},
                                                       {'role': 'user', 'content': 'Finish all steps.'}],
                'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                          for name in ['read_file', 'terminal', 'frontmatter_edit', 'table_edit', 'md_tables']],
                'tool_choice': 'auto', 'max_tokens': 4096,
                'extra_body': {'temperature': .42, 'chat_template_kwargs': {'enable_thinking': False}}}

    def final(self):
        return self.adapter.llm_request(request=self.request(), **self.ctx)['request']

    def context(self, **changes):
        ctx = {**self.ctx, **changes}
        return self.module.context(self.adapter, self.state, **ctx)

    def facts(self):
        text = self.context()
        self.assertTrue(text.startswith(self.module.PREFIX))
        return json.loads(text[len(self.module.PREFIX):])

    def edit(self, key='version', value='0.9.1', path=None):
        args = {'path': str(path or self.path), 'action': 'set', 'key': key, 'value': value}
        result = self.adapter.tool_execution('frontmatter_edit', args=args,
            next_call=lambda a: self.plugin._handle_edit('frontmatter_edit', a), **self.ctx)
        return args, json.loads(result) if isinstance(result, str) else result

    def recapture(self, args, value, tool='frontmatter_edit', **changes):
        ctx = {**self.ctx, **changes}
        ctx.pop('model')
        self.module.capture(self.adapter, self.state, tool, args, value, **ctx)

    def test_two_real_writes_replace_current_check_without_closing_remaining_work(self):
        initial = self.path.read_bytes()
        self.assertEqual(self.context(), '')
        original = self.final()
        _, first = self.edit()
        first_facts = self.facts()
        self.assertEqual(first_facts[0]['hash'], first['hash'])
        self.assertEqual(first_facts[0]['status'], 'clean')
        self.assertEqual(first_facts[0]['finding_count'], 0)
        self.assertTrue(self.path.read_bytes().endswith(initial))
        _, second = self.edit('released', '2026-12-01')
        facts = self.facts()
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0]['hash'], second['hash'])
        self.assertNotEqual(first['hash'], second['hash'])
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), facts[0]['hash'])
        self.assertTrue(self.path.read_bytes().endswith(initial))
        request = self.final()
        self.assertEqual(request['tools'], original['tools'])
        self.assertEqual(request['tool_choice'], 'auto')
        self.assertEqual(request['extra_body'], original['extra_body'])
        self.assertEqual(request['messages'][:-1], original['messages'])
        self.assertIn('Finish every remaining requested step', request['messages'][-1]['content'])
        self.assertIn('not proof that the whole user request is complete', self.context())
        self.assertFalse(self.state.completed)
        self.assertIsNone(self.state.spec)

    def test_multiple_files_keep_separate_latest_actual_hashes_and_escape_paths(self):
        other = self.root/'other "雪".md'
        other.write_bytes(b'# Other\n\nKeep.\n')
        self.edit()
        _, second = self.edit(path=other)
        _, third = self.edit('released', '2026-12-01')
        facts = {f['path']: f for f in self.facts()}
        self.assertEqual(set(facts), {str(self.path.resolve()), str(other.resolve())})
        self.assertEqual(facts[str(other.resolve())]['hash'], second['hash'])
        self.assertEqual(facts[str(self.path.resolve())]['hash'], third['hash'])
        self.assertNotIn('requested_values', self.context())

    def test_real_info_check_is_not_clean_or_repaired(self):
        self.path = self.root/'ragged.md'
        self.path.write_bytes(b'# Body\n\n| A | B |\n| --- | --- |\n| x | longer |\n')
        _, native = self.edit()
        self.assertEqual(native['verification']['report']['status'], 'info')
        facts = self.facts()[0]
        self.assertEqual(facts['status'], 'info')
        self.assertEqual(facts['finding_count'], 1)
        self.assertEqual(facts['findings'], [{'code': 'table.ragged_alignment', 'severity': 'info',
                                             'repair_class': 'explicit', 'count': 1}])
        self.assertFalse(native['verification']['report']['changed'])

    def test_external_semantic_edit_invalidates_snapshot_without_rechecking(self):
        self.edit()
        inspected = subprocess.run([str(BINARY), 'outline', str(self.path), '--json'],
                                   check=True, capture_output=True, text=True)
        digest = json.loads(inspected.stdout)['hash']
        subprocess.run([str(BINARY), 'section-append', str(self.path), '--args-file', '-',
                        '--if-match', digest, '--json'], input=json.dumps({'section': 'Body', 'body': 'External.'}),
                       check=True, capture_output=True, text=True)
        subprocess.run([str(BINARY), 'check', str(self.path), '--json'],
                       check=True, capture_output=True, text=True)
        with patch.object(self.plugin.runner, 'invoke', side_effect=AssertionError('No extra CLI/check')):
            self.assertEqual(self.context(), '')

    def test_state_turn_policy_model_and_prepared_boundaries(self):
        self.edit()
        for kwargs in [{'turn_id': 'two'}, {'turn_id': ''}, {'session_id': 'other'},
                       {'task_id': 'other'}, {'model': 'other'}]:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.context(**kwargs), '')
        for attr, value in [('spec', SimpleNamespace()), ('policy', SimpleNamespace()),
                            ('ordinary_coding', False), ('sense_nova', False)]:
            with self.subTest(attr=attr), patch.object(self.state, attr, value):
                self.assertEqual(self.context(), '')
        replacement = self.plugin.safe_routed.RoutedState('one', None, sense_nova=True)
        self.adapter._states[('fallback', 'task')] = replacement
        self.assertEqual(self.context(), '')

    def test_new_real_turn_clears_facts_and_request_model_drift_declines(self):
        self.edit()
        request = self.request()
        request['model'] = 'other'
        final = self.adapter.llm_request(request=request, **self.ctx)['request']
        self.assertFalse(any(self.module.PREFIX in m.get('content', '') for m in final['messages']))
        self.ctx['turn_id'] = 'two'
        with patch.object(self.adapter, '_cwd', return_value=str(self.root)):
            self.adapter.pre_llm_call(user_message='Put the same frontmatter values into doc.md too.',
                                      **self.ctx)
        self.state = self.adapter._states[('fallback', 'task')]
        self.assertIsNone(self.state.fallback_checks)
        self.assertEqual(self.context(), '')
        self.final()
        self.edit('released', '2026-12-01')
        self.assertEqual(len(self.facts()), 1)

    def test_default_off_has_identical_wire_and_no_new_hash_reads(self):
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '0'}):
            original = self.final()
            with patch.object(self.module, 'digest_at', side_effect=AssertionError('Disabled helper IO')):
                self.edit()
                self.assertEqual(self.final(), original)
            self.assertIsNone(self.state.fallback_checks)

    def test_invalid_native_shapes_cannot_mint_context(self):
        args, good = self.edit()
        mutations = [lambda v: v.update(changed=False), lambda v: v.update(error='refused'),
                     lambda v: v.update(hash='0'*64),
                     lambda v: v['inspection'].update(guarded=False),
                     lambda v: v['inspection'].update(source='other'),
                     lambda v: v['inspection'].update(readers=['outline']),
                     lambda v: v['inspection'].update(schema_version=2),
                     lambda v: v['inspection']['reports'][0].update(hash='0'*64),
                     lambda v: v['inspection']['reports'][0].update(path='wrong.md'),
                     lambda v: v['inspection'].update(path=str(self.root/'other.md')),
                     lambda v: v['verification'].update(verified=False),
                     lambda v: v['verification'].update(exitCode=False),
                     lambda v: v['verification'].update(source='other'),
                     lambda v: v['verification']['report'].update(schema_version=True),
                     lambda v: v['verification']['report'].update(hash='0'*64),
                     lambda v: v['verification']['report'].update(status='info'),
                     lambda v: v['verification']['report'].update(findings=[{}])]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                self.state.fallback_checks = None
                value = copy.deepcopy(good)
                mutate(value)
                self.recapture(args, value)
                self.assertIsNone(self.state.fallback_checks)
        for tool in ['read_file', 'terminal', 'frontmatter_create_target']:
            self.state.fallback_checks = None
            self.recapture(args, good, tool=tool)
            self.assertIsNone(self.state.fallback_checks)

    def test_capture_requires_same_owner_turn_family_and_safe_path(self):
        args, good = self.edit()
        self.state.fallback_checks = None
        for kwargs in [{'turn_id': 'two'}, {'turn_id': ''}, {'session_id': 'other'}]:
            self.recapture(args, good, **kwargs)
            self.assertIsNone(self.state.fallback_checks)
        with patch.object(self.state, 'family', 'list'):
            self.recapture(args, good)
            self.assertIsNone(self.state.fallback_checks)
        with patch.object(self.plugin.safety, 'check_read', return_value='blocked'):
            self.recapture(args, good)
            self.assertIsNone(self.state.fallback_checks)

    def test_changed_owner_or_snapshot_during_assembly_declines(self):
        self.edit()
        digest_at = self.module.digest_at
        def replace(path):
            value = digest_at(path)
            self.state.fallback_checks = dict(self.state.fallback_checks)
            return value
        with patch.object(self.module, 'digest_at', side_effect=replace):
            self.assertEqual(self.context(), '')

    def test_file_and_byte_bounds_disable_context_for_rest_of_turn(self):
        self.edit()
        other = self.root/'other.md'
        other.write_bytes(b'# Other\n')
        with patch.object(self.module, 'MAX_FILES', 1):
            self.edit(path=other)
        self.assertIs(self.state.fallback_checks, False)
        self.edit('released', '2026-12-01')
        self.assertEqual(self.context(), '')
        self.state.fallback_checks = None
        with patch.object(self.module, 'MAX_BYTES', 10):
            self.edit('version', '0.9.2')
        self.assertIs(self.state.fallback_checks, False)

    def test_status_and_group_classification_uses_synthetic_receipt_shapes(self):
        # Classification fixtures, not claims that this document produced warnings/errors.
        for status in ['info', 'warning', 'error']:
            report = {'path': 'x.md', 'hash': 'a'*64, 'status': status, 'findings': [
                {'code': 'fixture.kind', 'severity': status, 'repair_class': 'manual'}]*2}
            facts = self.module.summarize(report)
            self.assertEqual(facts['finding_count'], 2)
            self.assertEqual(facts['findings'][0]['count'], 2)
            report['status'] = 'clean'
            self.assertIsNone(self.module.summarize(report))


if __name__ == '__main__':
    unittest.main()
