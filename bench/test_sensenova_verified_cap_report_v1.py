"""Cap reports require native ownership and actual, separately typed observations."""
import copy
import importlib
import json
import os
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

import test_sensenova_execution_receipt_v1 as existing


class Annotation:
    def __init__(self, messages, **fields):
        self.messages = copy.deepcopy(messages)
        for key in ("instructions", "model", "params", "tools", "tool_choice", "api_specific", "extra"):
            setattr(self, key, copy.deepcopy(fields.get(key)))


class FakeCodec:
    def decode(self, request):
        body = request.content
        known = {"messages", "model", "tools", "tool_choice"}
        return Annotation(body["messages"], model=body.get("model"), tools=body.get("tools"),
                          tool_choice=body.get("tool_choice"),
                          extra={k: copy.deepcopy(v) for k, v in body.items() if k not in known})


class FakeRelay:
    AnnotatedLLMRequest = Annotation
    codecs = SimpleNamespace(OpenAIChatCodec=FakeCodec)

    def __init__(self):
        self.callbacks = {}
        self.handle = None
        self.intercepts = SimpleNamespace(register_llm_request=self.register,
                                          deregister_llm_request=self.deregister)
        self.scope = SimpleNamespace(get_handle=lambda: self.handle)

    @staticmethod
    def LLMRequestInterceptOutcome(request, annotated):
        return SimpleNamespace(request=request, annotated=annotated)

    def register(self, name, priority, break_chain, callback):
        assert name not in self.callbacks
        self.callbacks[name] = callback

    def deregister(self, name):
        return self.callbacks.pop(name, None) is not None


class CapReportTests(unittest.TestCase):
    setUpBase = existing.ExecutionReceiptTests.setUp
    prepare = existing.ExecutionReceiptTests.prepare
    read_result = existing.ExecutionReceiptTests.read_result

    def setUp(self):
        self.setUpBase()
        self.module = importlib.import_module(self.plugin.__name__ + '.relay_cap')
        self.environment = patch.dict(os.environ, {
            'INCISE_HERMES_VERIFIED_CAP_REPORT': '1', 'HERMES_NEMO_RELAY_PLUGINS_TOML': '/private/test.toml'})
        self.environment.start(); self.addCleanup(self.environment.stop)
        self.api = FakeRelay()
        self.imports = patch.dict('sys.modules', {'nemo_relay': self.api})
        self.imports.start(); self.addCleanup(self.imports.stop)
        self.cap = self.module.CapReportRelay(self.adapter)
        self.addCleanup(self.cap.close)
        self.parent = 'native-parent-a'
        self.runtime = 'native-runtime-a'
        self.question = self.prompt + ' After completing every read, report the exact release versions in both documents.'
        self.start()

    def start(self, **context):
        identity = {**self.ctx, **context}
        state = self.prepare(self.question, **context)
        self.cap.begin(user_message=self.question, **identity)
        return state

    def request(self):
        return {'model': self.ctx['model'], 'messages': [{'role': 'user', 'content': self.question}],
                'tools': [{'type': 'function', 'function': {'name': 'read_file'}}],
                'extra_body': {'chat_template_kwargs': {'enable_thinking': False},
                               'max_tokens': 4096, 'parallel_tool_calls': False, 'temperature': 1.0}}

    def scope(self, role, **overrides):
        value = dict(name='hermes.logical_llm_call', parent_uuid=self.parent,
                     metadata={'hermes.call_role': role, 'hermes.relay.schema_version': self.module.SCHEMA,
                               'hermes.relay.runtime_instance': self.runtime})
        value.update(overrides)
        return SimpleNamespace(**value)

    def intercept(self, body, role='iteration_summary', annotation=None, **scope):
        self.api.handle = self.scope(role, **scope)
        request = SimpleNamespace(content=copy.deepcopy(body), headers={'preserve': 'header'})
        annotation = annotation or FakeCodec().decode(request)
        return self.cap.intercept('openai.chat_completions', request, annotation)

    def bind(self, body=None, **context):
        request = self.request() if body is None else body
        identity = {**self.ctx, 'base_url': 'http://127.0.0.1:8081/v1',
                    'api_mode': 'chat_completions', 'api_request_id': 'api-1', **context}
        calls = []
        def forward(updated):
            calls.append(updated)
            return self.intercept(updated, role='primary')
        before = copy.deepcopy(request)
        outcome = self.cap.llm_execution(request=request, next_call=forward, **identity)
        self.assertEqual(len(calls), 1)
        self.assertEqual(request, before)
        return outcome

    def tool(self, name, args, value, **context):
        identity = {**self.ctx, **context}
        calls = []
        def actual(actual_args):
            calls.append(copy.deepcopy(actual_args)); return value
        def wrapped(actual_args):
            return self.cap.tool_execution(name, args=actual_args, next_call=actual, **identity)
        result = self.adapter.tool_execution(name, args=args, next_call=wrapped, **identity)
        self.assertEqual(calls, [args])
        return result

    def observed(self):
        self.tool('read_file', {'path': 'guide one.md'}, self.read_result())
        self.tool('terminal', {'command': 'pwd'}, {'exit_code': 0, 'output': '/private/actual', 'error': None})

    def report(self, body=None, **scope):
        result = self.intercept(self.request() if body is None else body, **scope)
        grammar = (result.annotated.extra or {}).get('extra_body', {}).get('grammar')
        if grammar is None:
            return None
        text = json.loads(grammar.removeprefix('root ::= ').rstrip('\n'))
        self.assertEqual(result.annotated.tool_choice, 'none')
        self.assertFalse(result.annotated.extra['extra_body']['grammar_lazy'])
        return json.loads(text)

    def test_actual_partial_read_and_command_are_separate_without_invented_counts_or_values(self):
        bound = self.bind()
        self.assertIn(self.module.HEADER, bound.request.content['extra_headers'])
        self.assertNotIn(self.module.HEADER, json.dumps(bound.request.content['messages']))
        self.observed()
        report = self.report()
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual(report['unread_answer_sources'], ['handbook.md', 'appendix.md'])
        read = report['observed_file_reads'][0]
        self.assertEqual((read['first_line'], read['last_line'], read['total_lines'], read['truncated']), (1, 2, 5, True))
        self.assertEqual(report['observed_commands'], [{'tool': 'terminal', 'command': 'pwd', 'exit_code': 0, 'error_reported': False}])
        self.assertEqual(report['requested_answers']['status'], 'not_established')
        for word in ['completed_read', 'hash', 'structural_check', '/private/actual', 'café']:
            self.assertNotIn(word, json.dumps(report))

    def test_annotation_and_body_are_unchanged_and_only_decoding_fields_differ(self):
        self.bind(); self.observed(); body = self.request()
        annotation = FakeCodec().decode(SimpleNamespace(content=body)); before = copy.deepcopy(vars(annotation))
        outcome = self.intercept(body, annotation=annotation)
        self.assertEqual(vars(annotation), before)
        self.assertEqual(outcome.request.content, body)
        self.assertEqual(outcome.request.headers, {'preserve': 'header'})
        self.assertEqual(outcome.annotated.messages, annotation.messages)
        self.assertEqual(outcome.annotated.tools, annotation.tools)
        extra = copy.deepcopy(outcome.annotated.extra)
        extra['extra_body'].pop('grammar'); extra['extra_body'].pop('grammar_lazy')
        self.assertEqual(extra, annotation.extra)

    def test_unknown_parent_role_schema_runtime_and_user_nudge_cannot_create_owner(self):
        self.bind(); self.observed()
        for change in [dict(parent_uuid='foreign'), dict(name='root'),
                       dict(metadata={'hermes.call_role': 'iteration_summary'}),
                       dict(metadata={**self.scope('iteration_summary').metadata, 'hermes.call_role': 'auxiliary:summary'}),
                       dict(metadata={**self.scope('iteration_summary').metadata, 'hermes.relay.runtime_instance': 'foreign'}),
                       dict(metadata={**self.scope('iteration_summary').metadata, 'hermes.relay.schema_version': 'future'})]:
            with self.subTest(change=change): self.assertIsNone(self.report(**change))
        self.assertIsNotNone(self.report())

    def test_no_token_binding_no_observations_disabled_receipt_or_missing_return_declines(self):
        self.observed(); self.assertIsNone(self.report())
        self.bind(); self.assertIsNotNone(self.report())
        owner = next(iter(self.cap.owners.values()))
        owner.returned_calls += 1; self.assertIsNone(self.report()); owner.returned_calls -= 1
        owner.state.read_progress.disabled = True; self.assertIsNone(self.report())

    def test_any_answer_source_read_even_partial_or_error_declines(self):
        for value in [self.read_result(), {'error': 'missing', 'not_found': True}]:
            with self.subTest(value=value):
                self.start(); self.bind(); self.observed()
                self.tool('read_file', {'path': 'handbook.md'}, value)
                self.assertIsNone(self.report())

    def test_untracked_tools_paths_commands_and_exception_decline(self):
        for name, args, value in [('md_outline', {'path': 'handbook.md'}, {'headings': []}),
                                  ('read_file', {'path': 'other.md'}, self.read_result()),
                                  ('terminal', {'command': 'cat handbook.md'}, {'exit_code': 0})]:
            with self.subTest(name=name, args=args):
                self.start(); self.bind(); self.observed()
                if name == 'terminal':
                    # Exercise an actually executed command directly; the
                    # existing read-only policy vetoes this command earlier.
                    self.cap.tool_execution(name, args=args, next_call=lambda actual: value, **self.ctx)
                else:
                    self.tool(name, args, value)
                self.assertIsNone(self.report())
        self.start(); self.bind(); self.observed(); error = RuntimeError('actual error'); calls = []
        def failing(args): calls.append(args); raise error
        with self.assertRaises(RuntimeError) as raised:
            self.cap.tool_execution('terminal', args={'command': 'pwd'}, next_call=failing, **self.ctx)
        self.assertIs(raised.exception, error); self.assertEqual(len(calls), 1); self.assertIsNone(self.report())

    def test_caller_constraints_and_budgets_preserved_at_cap(self):
        self.bind(); self.observed()
        changes = [('tool_choice', 'required'), ('tool_choice', {'type': 'function', 'function': {'name': 'x'}}),
                   ('grammar', ''), ('grammar_lazy', False), ('response_format', {'type': 'json_object'}),
                   ('json_schema', {}), ('stop', ['end']), ('logit_bias', {'1': 1}), ('n', 2), ('n', True),
                   ('parallel_tool_calls', True), ('max_tokens', 10), ('max_tokens', True),
                   ('chat_template_kwargs', {'enable_thinking': True}),
                   ('chat_template_kwargs', {'enable_thinking': False, 'incise_tool_only': True})]
        for key, value in changes:
            for target in ['root', 'extra']:
                body = self.request(); part = body if target == 'root' else body['extra_body']; part[key] = value
                with self.subTest(key=key, target=target):
                    before = copy.deepcopy(body)
                    original = FakeCodec().decode(SimpleNamespace(content=body))
                    self.assertIs(self.intercept(body, annotation=original).annotated, original)
                    self.assertEqual(body, before)

    def test_prior_annotated_interceptor_changes_decline_without_overwriting(self):
        self.bind(); self.observed()
        for key, value in [('tool_choice', 'required'), ('messages', []), ('model', 'other'),
                           ('params', {'max_tokens': 1}), ('extra', {'grammar': 'caller'}), ('tools', [])]:
            with self.subTest(key=key):
                body = self.request(); annotation = FakeCodec().decode(SimpleNamespace(content=body))
                setattr(annotation, key, value)
                outcome = self.intercept(body, annotation=annotation)
                self.assertIs(outcome.annotated, annotation); self.assertEqual(getattr(annotation, key), value)

    def test_wrong_context_endpoint_profile_model_and_collision_never_bind(self):
        for change in [dict(base_url='https://127.0.0.1:8081/v1'), dict(base_url='http://example.org/v1'),
                       dict(base_url='http://u:p@localhost/v1'), dict(base_url='http://localhost/v1?q=x'),
                       dict(base_url='http://localhost/other'), dict(api_mode='responses'),
                       dict(model='gemma'), dict(api_request_id=''), dict(turn_id='other')]:
            with self.subTest(change=change):
                self.start(); self.bind(**change); self.observed(); self.assertIsNone(self.report())
        self.start(); body = self.request(); body['extra_headers'] = {self.module.HEADER.lower(): 'caller'}
        outcome = self.bind(body); self.assertEqual(outcome.request.content['extra_headers'], body['extra_headers'])
        self.observed(); self.assertIsNone(self.report())

    def test_stale_replaced_state_session_end_and_explicit_close(self):
        self.bind(); self.observed(); self.start(turn_id='new')
        self.assertIsNone(self.report())
        self.start(); self.bind(); self.observed(); self.cap.end(session_id='s'); self.assertIsNone(self.report())
        self.start(); self.bind(); self.observed(); self.prepare(self.question)
        self.assertIsNone(self.report())
        self.start(); self.bind(); self.observed(); self.cap.close(); self.cap.close()
        self.assertFalse(self.cap.owners); self.assertFalse(self.cap.tokens); self.assertFalse(self.cap.parents)
        self.assertNotIn(self.cap.name, self.api.callbacks); self.assertIsNone(self.report())
        self.start(); self.assertFalse(self.cap.owners)

    def test_interleaved_sessions_cannot_borrow_native_parent(self):
        self.bind(); self.observed(); self.start(session_id='second')
        # A second owner presenting its valid token cannot steal the first parent.
        self.bind(session_id='second'); self.assertEqual(len(self.cap.parents), 1)
        self.assertIsNotNone(self.report())
        self.parent = 'second-parent'; self.bind(session_id='second')
        self.assertEqual(len(self.cap.parents), 2); self.assertIsNone(self.report())
        self.parent = 'native-parent-a'; self.assertIsNotNone(self.report())
        self.cap.end(session_id='second'); self.assertEqual(len(self.cap.parents), 1)

    def test_pending_tool_cannot_be_reported_as_returned(self):
        self.bind(); self.observed(); entered = threading.Event(); release = threading.Event(); errors = []
        def worker():
            try:
                def actual(args): entered.set(); release.wait(5); return {'exit_code': 0}
                self.cap.tool_execution('terminal', args={'command': 'pwd'}, next_call=actual, **self.ctx)
            except BaseException as error: errors.append(error)
        thread = threading.Thread(target=worker); thread.start()
        try:
            self.assertTrue(entered.wait(3)); self.assertIsNone(self.report())
        finally:
            release.set(); thread.join(5)
        self.assertFalse(thread.is_alive()); self.assertEqual(errors, [])
        # No matching Incise observation was appended by this direct wrapper call.
        self.assertIsNone(self.report())

    def test_default_off_or_no_selected_relay_does_not_register_or_attach(self):
        for change in [{'INCISE_HERMES_VERIFIED_CAP_REPORT': ''}, {'HERMES_NEMO_RELAY_PLUGINS_TOML': ''}]:
            with patch.dict(os.environ, change):
                self.assertIsNone(self.module.attach(object(), self.adapter))
                self.assertIsNone(self.report())
        self.assertIsNone(self.module.attach(object(), self.adapter))

    def test_profile_or_family_change_declines_and_no_native_import_when_disabled(self):
        self.bind(); self.observed()
        with patch.object(self.adapter, 'requested_profile', 'measured'):
            self.assertIsNone(self.report())
        with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': 'gemma'}):
            self.assertIsNone(self.report())
        self.assertIsNotNone(self.report())
        disabled = self.module.CapReportRelay(self.adapter)
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_CAP_REPORT': ''}):
            disabled.begin(user_message=self.question, **self.ctx)
        self.assertIsNone(disabled.relay); self.assertFalse(disabled.owners)

    def test_downstream_response_and_exception_pass_through_once(self):
        response = object(); calls = []
        def downstream(request): calls.append(request); return response
        out = self.cap.llm_execution(request=self.request(), next_call=downstream,
            base_url='http://localhost:8081/v1', api_mode='chat_completions', api_request_id='api-1', **self.ctx)
        self.assertIs(out, response); self.assertEqual(len(calls), 1)
        error = RuntimeError('provider exception'); calls.clear()
        def failed(request): calls.append(request); raise error
        with self.assertRaises(RuntimeError) as raised:
            self.cap.llm_execution(request=self.request(), next_call=failed,
                base_url='http://localhost:8081/v1', api_mode='chat_completions', api_request_id='api-2', **self.ctx)
        self.assertIs(raised.exception, error); self.assertEqual(len(calls), 1)

    def test_annotation_constructor_refusal_leaves_original_view_untouched(self):
        self.bind(); self.observed(); body = self.request()
        original = FakeCodec().decode(SimpleNamespace(content=body)); before = copy.deepcopy(vars(original))
        with patch.object(self.api, 'AnnotatedLLMRequest', side_effect=RuntimeError('constructor refusal')):
            outcome = self.intercept(body, annotation=original)
        self.assertIs(outcome.annotated, original); self.assertEqual(vars(original), before)

    def test_changed_normal_request_invalidates_prior_binding(self):
        bound = self.bind(); self.observed(); body = copy.deepcopy(bound.request.content)
        body['tool_choice'] = 'required'
        self.intercept(body, role='primary')
        self.assertIsNone(self.report())

    def test_bounds_and_ascii_grammar_quote_data(self):
        self.bind(); self.observed(); owner = next(iter(self.cap.owners.values()))
        with self.adapter._lock:
            event = owner.state.read_progress.observations[0]
            event['path'] = 'préface "quoted" \\ path.md'
        report = self.report(); self.assertEqual(report['observed_file_reads'][0]['path'], event['path'])
        for _ in range(70): self.bind()
        self.assertEqual(len(owner.tokens), 64); self.assertEqual(len(self.cap.tokens), 64)
        with self.adapter._lock: owner.state.read_progress.observations[0]['path'] = 'x' * 3000
        self.assertIsNone(self.report())


if __name__ == '__main__':
    unittest.main()
