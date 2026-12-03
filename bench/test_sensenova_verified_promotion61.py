"""Actual temporary-file CLI edits back narrowly scoped generated report facts."""
import copy
import importlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sensenova_test_plugin_v1 import BINARY, load_plugin


class PromotionReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='incise-promotion-report-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'doc.md'
        self.path.write_bytes(b'# Document\n\n## Reference\n\n### API\n\n#### Endpoints\n\n##### Authentication\n\nPreserve.  \n')
        self.plugin = load_plugin()
        self.module = importlib.import_module(self.plugin.__name__+'.prepared_report')
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',
            standard_tools=['section_edit', 'md_outline'], serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='promotion', task_id='task', turn_id='one',
            model='sensenova-loop-9b-q8', base_url='http://127.0.0.1:8081/v1', api_mode='chat_completions')
        env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': '',
                                     'INCISE_HERMES_VERIFIED_REPORT': '1'})
        env.start()
        self.addCleanup(env.stop)
        self.prompt = 'In doc.md.\n\nPromote the API heading under Reference to a second-level heading, moving its subsections with it.'
        self.prepare()

    def prepare(self, prompt=None):
        with patch.object(self.adapter, '_cwd', return_value=str(self.root)):
            self.adapter.pre_llm_call(user_message=prompt or self.prompt, **self.ctx)
        self.state = self.adapter._states[('promotion', 'task')]
        self.final()

    def request(self):
        return {'model': self.ctx['model'], 'messages': [{'role': 'system', 'content': 'Operator'}],
                'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                          for name in ['terminal', 'read_file', 'md_outline', 'section_edit']],
                'max_tokens': 4096, 'parallel_tool_calls': False,
                'extra_body': {'chat_template_kwargs': {'enable_thinking': False},
                               'parallel_tool_calls': False, 'temperature': .42}}

    def final(self):
        return self.adapter.llm_request(request=self.request(), **self.ctx)['request']

    def execute(self):
        result = self.adapter.tool_execution('section_set_level_target', args={},
            next_call=lambda args: self.adapter.execute('section_set_level_target', args, **self.ctx), **self.ctx)
        return json.loads(result) if isinstance(result, str) else result

    def report(self, request):
        grammar = request.get('extra_body', {}).get('grammar')
        if grammar is None:
            return None
        self.assertTrue(grammar.startswith('root ::= '))
        return json.loads(json.loads(grammar.removeprefix('root ::= ').rstrip('\n')))

    def direct(self, request=None, **context):
        return self.module.constraint(self.adapter, self.state, self.request() if request is None else request,
                                      **{**self.ctx, **context})

    def test_real_write_and_current_check_supply_report_without_invented_outline(self):
        self.assertIsNotNone(self.state.promotion_scope)
        self.assertIsNone(self.report(self.final()))
        native = self.execute()
        self.assertTrue(native['changed'])
        before = self.path.read_bytes()
        request = self.final()
        report = self.report(request)
        self.assertEqual(report, {'status': 'applied', 'file': str(self.path.resolve()),
            'operation': 'section-set-level', 'resolved_input': native['resolvedArguments'],
            'structural_check': {'status': 'clean', 'finding_count': 0, 'findings': []}})
        self.assertEqual(report['resolved_input'], {'section': 'Document > Reference > API', 'level': 2, 'subtree': True})
        self.assertIn(b'## Reference\n\n## API\n\n### Endpoints\n\n#### Authentication', before)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(request['tool_choice'], 'none')
        self.assertFalse(request['extra_body']['grammar_lazy'])
        self.assertEqual([t['function']['name'] for t in request['tools']],
                         ['terminal', 'read_file', 'section_set_level_target'])
        self.assertEqual(request['extra_body']['temperature'], .42)
        self.assertNotIn('descendants', report)
        self.assertNotIn('hash', report)

    def test_whole_prompt_scope_declines_extra_work_and_unsupported_wrappers(self):
        scope = self.state.promotion_scope
        for prompt in [self.prompt+' Also explain the resulting hierarchy.',
                       self.prompt+'\n\nRead doc.md afterwards.',
                       'First run pwd.\n\n'+self.prompt,
                       'Read guide.md first. '+self.prompt,
                       self.prompt+' Reply in YAML.',
                       self.prompt.replace('Promote', 'Do not promote'),
                       self.prompt.replace('doc.md', 'other.md'),
                       self.prompt.replace('second-level', 'third-level'),
                       self.prompt.replace('Reference', 'Elsewhere')]:
            with self.subTest(prompt=prompt):
                normalized = self.plugin.safe_routed.sensenova_routing_prompt(prompt)
                self.assertIsNone(self.module.scope_for_request(normalized, str(self.root), scope.spec, self.ctx['model']))

    def test_case_and_file_wrappers_preserve_the_complete_request(self):
        spec = self.state.spec
        for prompt in [self.prompt, self.prompt.replace('In doc.md.\n\n', 'In @doc.md, '),
                       self.prompt.replace('In doc.md.\n\n', 'In `doc.md`, '), self.prompt.upper()]:
            with self.subTest(prompt=prompt):
                # Heading addresses must retain actual case, even with a
                # case-insensitive command grammar.
                expected = prompt != self.prompt.upper()
                value = self.module.scope_for_request(self.plugin.safe_routed.sensenova_routing_prompt(prompt),
                                                     str(self.root), spec, self.ctx['model'])
                self.assertEqual(value is not None, expected)

    def test_refused_or_missing_actual_success_cannot_mint_report(self):
        self.assertIsNone(self.direct())
        self.assertIsNone(self.state.completed_promotion)
        self.execute()
        valid = self.state.completed_promotion
        native = {'exitCode': 0, 'changed': True, 'validated': True, 'route': self.state.spec.kind,
                  'resolvedArguments': copy.deepcopy(valid.scope.resolved_input), 'path': valid.scope.path,
                  'hash': valid.check['hash']}
        for key, value in [('exitCode', 1), ('changed', False), ('validated', False), ('route', 'other'),
                           ('resolvedArguments', {}), ('path', str(self.root/'other.md')), ('hash', '0'*64)]:
            with self.subTest(key=key):
                bad = {**native, key: value}
                self.module.capture(self.adapter, self.state, 'section_set_level_target', bad,
                                    self.ctx['session_id'], self.ctx['task_id'], self.ctx['turn_id'])
                self.assertIsNone(self.state.completed_promotion)
                self.state.completed_promotion = valid

    def test_caller_constraints_and_transport_identity_decline(self):
        self.execute()
        for key, value in [('grammar', ''), ('grammar_lazy', False), ('json_schema', {}),
                           ('response_format', {}), ('stop', ['end']), ('logit_bias', {'1': 1}),
                           ('n', 2), ('parallel_tool_calls', True), ('max_tokens', 10),
                           ('max_tokens', True), ('tool_choice', 'required'),
                           ('tool_choice', {'type': 'function', 'function': {'name': 'terminal'}})]:
            for location in ('root', 'extra_body'):
                with self.subTest(key=key, location=location):
                    request = self.request()
                    part = request if location == 'root' else request['extra_body']
                    part[key] = value
                    before = copy.deepcopy(request)
                    self.assertIsNone(self.direct(request))
                    self.assertEqual(request, before)
        for context in [{'model': 'other'}, {'base_url': 'https://example.com/v1'},
                        {'api_mode': 'responses'}, {'turn_id': 'other'}, {'session_id': ''}, {'task_id': ''}]:
            with self.subTest(context=context):
                self.assertIsNone(self.direct(**context))

    def test_current_bytes_state_and_snapshot_identity_are_required(self):
        self.execute()
        completed = self.state.completed_promotion
        for field in ('completed_check', 'promotion_scope', 'spec'):
            with self.subTest(field=field):
                original = getattr(self.state, field)
                setattr(self.state, field, copy.deepcopy(original))
                self.assertIsNone(self.direct())
                setattr(self.state, field, original)
        completed.check['status'] = 'warning'
        self.assertIsNone(self.direct())
        completed.check['status'] = 'clean'
        self.assertIsNotNone(self.direct())
        # Prose inside an existing paragraph is an allowed raw Markdown edit.
        self.path.write_bytes(self.path.read_bytes().replace(b'Preserve.', b'Externally changed.'))
        self.assertIsNone(self.direct())
        self.adapter.on_session_end(session_id=self.ctx['session_id'])
        self.assertIsNone(self.direct())

    def test_flag_off_does_not_capture_or_constrain(self):
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '0'}):
            self.prepare()
            self.assertIsNone(self.state.promotion_scope)
            self.execute()
            self.assertIsNone(self.state.completed_promotion)
            self.assertIsNone(self.report(self.final()))

    def test_all_levels_and_literal_json_escaping(self):
        spec = copy.copy(self.state.spec)
        for level, word in enumerate(['first', 'second', 'third', 'fourth', 'fifth', 'sixth'], 1):
            spec.arguments = lambda args, level=level: {'section': 'Document > Reference > API', 'level': level, 'subtree': True}
            prompt = self.prompt.replace('second-level', word+'-level')
            scope = self.module.scope_for_request(self.plugin.safe_routed.sensenova_routing_prompt(prompt),
                                                  str(self.root), spec, self.ctx['model'])
            self.assertEqual(scope.resolved_input['level'], level)
        renamed = self.path.rename(self.root/'café "quoted".md')
        self.path = renamed
        self.prompt = self.prompt.replace('doc.md', '`café "quoted".md`')
        self.prepare()
        self.execute()
        report = self.report(self.final())
        self.assertEqual(report['file'], str(renamed.resolve()))

    def test_other_checker_statuses_and_kinds_are_never_called_clean(self):
        native = self.execute()
        for status, severity in [('info', 'info'), ('warning', 'warning'), ('error', 'error')]:
            # Synthetic matching report shapes exercise classification; this
            # does not claim the unchanged test document has these findings.
            check = copy.deepcopy(self.state.completed_check)
            check.update(status=status, finding_count=2, findings=[{
                'code': 'example.finding', 'severity': severity, 'repair_class': 'manual', 'count': 2}])
            self.state.completed_check = check
            value = copy.deepcopy(native)
            value['verification']['report'].update(status=status, findings=[{
                'code': 'example.finding', 'severity': severity, 'repair_class': 'manual'} for _ in range(2)])
            self.module.capture(self.adapter, self.state, 'section_set_level_target', value,
                self.ctx['session_id'], self.ctx['task_id'], self.ctx['turn_id'])
            report = self.report(self.direct())
            self.assertEqual(report['structural_check'], {key: check[key]
                for key in ('status', 'finding_count', 'findings')})

    def test_report_budget_size_and_foreign_calls_cannot_expand_scope(self):
        native = self.execute()
        completed = self.state.completed_promotion
        self.module.capture(self.adapter, self.state, 'other_tool', native,
                            self.ctx['session_id'], self.ctx['task_id'], self.ctx['turn_id'])
        self.assertIs(self.state.completed_promotion, completed)
        completed.report['descendants'] = ['Prelude', 'Coda']
        self.assertIsNone(self.direct())
        completed.report.pop('descendants')
        completed.scope.resolved_input['section'] += 'x'*3000
        completed.report['resolved_input'] = copy.deepcopy(completed.scope.resolved_input)
        self.assertIsNone(self.direct())
