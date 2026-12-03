"""Prepared-call transport controls; these tests make no model requests."""
import copy
import importlib
import json
import os
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sensenova_test_plugin_v1 import load_plugin
from test_sensenova_verified_cap_report_v1 import FakeCodec, FakeRelay


class StrictPreparedTests(unittest.TestCase):
    def setUp(self):
        plugin = load_plugin()
        self.module = importlib.import_module(plugin.__name__ + '.tool_only')
        self.env = patch.dict(os.environ, {
            'INCISE_HERMES_TOOL_ONLY': '1', 'HERMES_NEMO_RELAY_PLUGINS_TOML': '/test.toml'})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.api = FakeRelay()
        self.api.LLMRequest = lambda headers, content: SimpleNamespace(headers=headers, content=content)
        self.imports = patch.dict('sys.modules', {'nemo_relay': self.api})
        self.imports.start()
        self.addCleanup(self.imports.stop)
        self.context = dict(session_id='s', task_id='t', turn_id='turn', model=self.module.MODEL)
        self.schema = {'name': 'section_set_level_target', 'parameters': {
            'type': 'object', 'properties': {}, 'additionalProperties': False}}
        self.state = SimpleNamespace(sense_nova=True, policy=None, completed=False,
                                     turn_id='turn', ordinary_coding=True,
                                     spec=SimpleNamespace(write=True, schema=copy.deepcopy(self.schema)))
        self.adapter = SimpleNamespace(_lock=threading.RLock(), _states={('s', 't'): self.state})
        self.verifications = []
        self.verifier = SimpleNamespace(verify=lambda *args: self.verifications.append(args))
        self.relay = self.module.PreparedCallRelay(self.adapter, self.verifier)
        self.addCleanup(self.relay.close)
        self.relay.begin(**self.context)
        self.api.handle = SimpleNamespace(name='hermes.logical_llm_call', parent_uuid='parent', metadata={
            'hermes.relay.schema_version': self.module.SCHEMA,
            'hermes.call_role': 'primary', 'hermes.relay.runtime_instance': 'runtime'})

    def body(self):
        return {'model': self.module.MODEL, 'messages': [{'role': 'user', 'content': 'Promote API.'}],
                'tools': [{'type': 'function', 'function': copy.deepcopy(self.schema)},
                          {'type': 'function', 'function': {'name': 'read_file'}},
                          {'type': 'function', 'function': {'name': 'terminal'}}],
                'extra_body': {'chat_template_kwargs': {'enable_thinking': False},
                               'parallel_tool_calls': False, 'max_tokens': 4096, 'temperature': 1.0}}

    def stamp(self, body=None, **context):
        calls = []
        body = self.body() if body is None else body
        before = copy.deepcopy(body)
        result = self.relay.llm_execution(request=body, next_call=lambda value: calls.append(value) or value,
            base_url='http://127.0.0.1:8081/v1', api_mode='chat_completions',
            **{**self.context, **context})
        self.assertEqual(calls, [result])
        self.assertEqual(body, before)
        return result

    def intercept(self, body, annotation=None, operation='openai.chat_completions'):
        request = SimpleNamespace(headers={'keep': 'yes'}, content=body)
        annotation = FakeCodec().decode(request) if annotation is None else annotation
        return self.relay.intercept(operation, request, annotation)

    def test_only_named_choice_and_strict_flag_change(self):
        body = self.stamp()
        before = copy.deepcopy(body)
        outcome = self.intercept(body)
        self.assertEqual(body, before)
        self.assertEqual(outcome.request.content, before)
        annotation = outcome.annotated
        self.assertEqual(annotation.tool_choice, {'type': 'function', 'function': {'name': self.schema['name']}})
        self.assertTrue(annotation.extra['extra_body']['chat_template_kwargs'].pop('incise_tool_only'))
        baseline = FakeCodec().decode(outcome.request)
        self.assertEqual(annotation.extra, baseline.extra)
        for key in ('messages', 'instructions', 'model', 'params', 'tools', 'api_specific'):
            self.assertEqual(getattr(annotation, key), getattr(baseline, key))
        self.assertEqual(self.verifications, [('http://127.0.0.1:8081/v1', 'chat_completions')])

    def test_unknown_and_wrong_native_scope_preserve_request(self):
        for attribute, value in [('name', 'other'), ('parent_uuid', ''),
                                 ('metadata', {'hermes.call_role': 'iteration_summary'})]:
            with self.subTest(attribute=attribute):
                body = self.stamp()
                with patch.object(self.api.handle, attribute, value):
                    result = self.intercept(body)
                self.assertEqual(result.annotated.tool_choice, None)
        self.assertEqual(self.verifications, [])
        self.assertIsNone(self.intercept(self.body()).annotated.tool_choice)

    def test_parent_and_runtime_binding_reject_foreign_reuse(self):
        self.intercept(self.stamp())
        for attribute, value in [('parent_uuid', 'foreign'), ('metadata', {
                **self.api.handle.metadata, 'hermes.relay.runtime_instance': 'foreign'})]:
            with self.subTest(attribute=attribute):
                body = self.stamp()
                with patch.object(self.api.handle, attribute, value):
                    self.assertIsNone(self.intercept(body).annotated.tool_choice)
        self.assertEqual(len(self.verifications), 1)

    def test_constraints_raise_inside_interceptor_before_verification(self):
        changes = [('tool_choice', 'required'), ('tool_choice', {'type': 'function'}),
                   ('grammar', ''), ('response_format', {}), ('json_schema', {}),
                   ('grammar_lazy', False), ('stop', ['end']), ('logit_bias', {'1': 1}),
                   ('n', True), ('n', 2), ('parallel_tool_calls', True),
                   ('max_tokens', 127), ('max_tokens', True),
                   ('chat_template_kwargs', {'enable_thinking': True}),
                   ('chat_template_kwargs', {'enable_thinking': False, 'incise_tool_only': False})]
        for part_name in ('root', 'extra_body'):
            for key, value in changes:
                with self.subTest(part=part_name, key=key, value=value):
                    body = self.body()
                    part = body if part_name == 'root' else body[part_name]
                    part[key] = value
                    with self.assertRaises(self.module.StrictPreparedError):
                        self.intercept(self.stamp(body))
        self.assertEqual(self.verifications, [])

    def test_altered_annotation_is_not_overwritten(self):
        body = self.stamp()
        annotation = FakeCodec().decode(SimpleNamespace(content=body))
        annotation.messages.append({'role': 'user', 'content': 'different'})
        with self.assertRaises(self.module.StrictPreparedError):
            self.intercept(body, annotation)
        self.assertEqual(self.verifications, [])

    def test_runtime_failure_propagates_without_provider_response(self):
        error = self.module.StrictPreparedError('unsupported runtime')
        def fail(*args):
            raise error
        self.verifier.verify = fail
        with self.assertRaises(self.module.StrictPreparedError) as caught:
            self.intercept(self.stamp())
        self.assertIs(caught.exception, error)

    def test_attempt_stops_forcing_after_success_refusal_or_exception(self):
        for result in ({'exit_code': 0}, {'error': 'refused'}, RuntimeError('native failure')):
            with self.subTest(result=result):
                self.relay.begin(**self.context)
                calls = []
                def actual(args):
                    calls.append(args)
                    if isinstance(result, Exception):
                        raise result
                    return result
                if isinstance(result, Exception):
                    with self.assertRaises(RuntimeError):
                        self.relay.tool_execution(self.schema['name'], {}, actual, **self.context)
                else:
                    self.assertIs(self.relay.tool_execution(self.schema['name'], {}, actual,
                                                          **self.context), result)
                self.assertEqual(calls, [{}])
                self.assertNotIn('extra_headers', self.stamp())

    def test_other_tool_leaves_prepared_action_pending(self):
        sentinel = object()
        self.assertIs(self.relay.tool_execution('read_file', {}, lambda args: sentinel,
                                               **self.context), sentinel)
        self.assertIn('extra_headers', self.stamp())

    def test_stale_replacement_end_and_unload_invalidate_owners(self):
        for invalidate in (lambda: setattr(self.state, 'turn_id', 'next'),
                           lambda: setattr(self.state, 'spec', copy.deepcopy(self.state.spec)),
                           lambda: self.adapter._states.clear(),
                           lambda: self.relay.end(session_id='s'), self.relay.close):
            with self.subTest(invalidate=invalidate):
                # Every iteration has its own owner and exact current state.
                self.state.turn_id = 'turn'
                self.adapter._states[('s', 't')] = self.state
                self.relay.begin(**self.context)
                body = self.stamp()
                invalidate()
                self.assertIsNone(self.intercept(body).annotated.tool_choice)
        self.assertEqual(self.api.callbacks, {})

    def test_ineligible_states_and_disabled_flag_have_no_transport_change(self):
        for field, value in [('policy', 'read-only'), ('completed', True), ('sense_nova', False)]:
            with self.subTest(field=field):
                with patch.object(self.state, field, value):
                    self.relay.begin(**self.context)
                    self.assertNotIn('extra_headers', self.stamp())
        self.relay.begin(**self.context)
        with patch.dict(os.environ, {'INCISE_HERMES_TOOL_ONLY': '0'}):
            self.assertNotIn('extra_headers', self.stamp())

    def test_caller_header_preserved_and_tokens_bounded(self):
        body = self.body()
        body['extra_headers'] = {self.module.HEADER: 'caller-owned', 'Other': 'keep'}
        stamped = self.stamp(body)
        self.assertEqual(stamped['extra_headers'][self.module.HEADER], 'caller-owned')
        self.assertEqual(stamped['extra_headers']['Other'], 'keep')
        self.assertIsNotNone(self.intercept(stamped).annotated.tool_choice)
        for _ in range(80):
            self.stamp()
        self.assertLessEqual(len(self.relay.tokens), 64)
        self.relay.end(session_id='s')
        self.assertEqual(self.relay.tokens, {})
        self.assertEqual(self.relay.parents, {})

    def test_concurrent_verification_does_not_hold_global_lock_or_survive_end(self):
        entered = threading.Event()
        release = threading.Event()
        outcomes, errors = [], []
        def verify(*args):
            entered.set()
            if not release.wait(5):
                raise RuntimeError('test verification barrier timed out')
        self.verifier.verify = verify
        body = self.stamp()
        def run():
            try:
                outcomes.append(self.intercept(body))
            except Exception as error:
                errors.append(error)
        worker = threading.Thread(target=run)
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.relay.end(session_id='s')
        finally:
            release.set()
            worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(outcomes), 1)
        self.assertIsNone(outcomes[0].annotated.tool_choice)
        self.assertEqual(self.relay.parents, {})

    def test_schema_and_ordinary_tool_validation(self):
        for change in ('duplicate', 'open', 'missing-terminal', 'malformed'):
            with self.subTest(change=change):
                body = self.body()
                if change == 'duplicate':
                    body['tools'].append(copy.deepcopy(body['tools'][0]))
                elif change == 'open':
                    body['tools'][0]['function']['parameters']['additionalProperties'] = True
                elif change == 'missing-terminal':
                    body['tools'].pop()
                else:
                    body['tools'][1]['function'] = None
                with self.assertRaises(self.module.StrictPreparedError):
                    self.intercept(self.stamp(body))
        self.assertEqual(self.verifications, [])


class RuntimeVerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plugin = load_plugin()
        cls.module = importlib.import_module(plugin.__name__ + '.tool_only')

    def setUp(self):
        self.calls = []
        self.props = {'model_alias': self.module.MODEL, 'build_info': 'qualified', 'media_marker': 'one'}
        self.stock = False
        self.drift = False

    def exchange(self, method, url, payload=None):
        self.calls.append((method, url, copy.deepcopy(payload)))
        if method == 'GET':
            return 200, json.dumps(self.props).encode()
        self.assertTrue(url.endswith('/apply-template'))
        if self.drift:
            self.props['media_marker'] = 'changed'
        if payload.get('tool_choice') == 'auto' and not self.stock:
            return 400, b'incise_tool_only requires named function'
        return 200, b'{"prompt":"same prompt"}'

    def verify(self, verifier=None, url='http://127.0.0.1:8081/v1'):
        verifier = verifier or self.module.RuntimeVerifier(self.exchange)
        verifier.verify(url, 'chat_completions')
        return verifier

    def test_capability_checks_and_cache_recheck_exact_runtime(self):
        verifier = self.verify()
        self.assertEqual(len(self.calls), 5)
        self.verify(verifier)
        self.assertEqual(len(self.calls), 6)
        self.props['media_marker'] = 'new runtime'
        self.verify(verifier)
        self.assertEqual(len(self.calls), 11)
        self.assertTrue(all('/chat/completions' not in url for _, url, _ in self.calls))

    def test_stock_runtime_and_drift_refuse_without_caching(self):
        for field in ('stock', 'drift'):
            with self.subTest(field=field):
                self.setUp()
                setattr(self, field, True)
                verifier = self.module.RuntimeVerifier(self.exchange)
                with self.assertRaises(self.module.StrictPreparedError):
                    self.verify(verifier)
                self.assertEqual(verifier.verified, {})

    def test_remote_credentials_query_and_non_chat_refuse_without_network(self):
        for url, mode in [('https://127.0.0.1/v1', 'chat_completions'),
                          ('http://example.com/v1', 'chat_completions'),
                          ('http://user@localhost/v1', 'chat_completions'),
                          ('http://localhost/v1?x=1', 'chat_completions'),
                          ('http://localhost/v1', 'responses')]:
            with self.subTest(url=url, mode=mode):
                with self.assertRaises(self.module.StrictPreparedError):
                    self.module.RuntimeVerifier(self.exchange).verify(url, mode)
        self.assertEqual(self.calls, [])

    def test_transport_and_malformed_props_fail_closed(self):
        for response in [(200, b'not-json'), (200, b'[]'), (500, b'{}'),
                         (200, b'{"model_alias":"other","build_info":"x"}')]:
            with self.subTest(response=response):
                verifier = self.module.RuntimeVerifier(lambda *args: response)
                with self.assertRaises(self.module.StrictPreparedError):
                    self.verify(verifier)
        def timeout(*args):
            raise TimeoutError('bounded timeout')
        with self.assertRaises(self.module.StrictPreparedError):
            self.verify(self.module.RuntimeVerifier(timeout))


if __name__ == '__main__':
    unittest.main()
