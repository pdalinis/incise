"""Explicit human cap prerequisites do no provider or agent execution."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_sensenova_config_check import check, CONFIG, ENV, BINARY


def fake_relay():
    def request(headers, content):
        return SimpleNamespace(headers=headers, content=content)
    def annotated(messages, **kwargs):
        return SimpleNamespace(messages=messages, **kwargs)
    def encode(view, original):
        return request(original.headers, {**original.content, **view.extra, 'tool_choice': view.tool_choice})
    codec = SimpleNamespace(decode=Mock(return_value=object()), encode=Mock(side_effect=encode))
    prohibited = lambda: Mock(side_effect=AssertionError('No execution is allowed'))
    relay = SimpleNamespace(scope=SimpleNamespace(get_handle=prohibited()),
        intercepts=SimpleNamespace(register_llm_request=prohibited(), deregister_llm_request=prohibited()),
        plugin=SimpleNamespace(initialize=prohibited()), llm=SimpleNamespace(execute=prohibited()),
        LLMRequest=Mock(side_effect=request), AnnotatedLLMRequest=Mock(side_effect=annotated),
        LLMRequestInterceptOutcome=Mock(return_value=object()),
        codecs=SimpleNamespace(OpenAIChatCodec=Mock(return_value=codec)))
    return relay


class CapConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='incise-cap-check-')
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / 'relay.toml'
        self.file.write_bytes(b'')
        self.env = {**ENV, 'INCISE_HERMES_VERIFIED_CAP_REPORT': '1',
                    'HERMES_NEMO_RELAY_PLUGINS_TOML': str(self.file)}

    def codes(self, env=None):
        return {x['code'] for x in check.inspect_recipe(CONFIG, self.env if env is None else env)[0]}

    def host(self, relay, kinds=None):
        def imports(name):
            if name == 'hermes_cli.middleware':
                return SimpleNamespace(VALID_MIDDLEWARE={'llm_request','tool_execution','llm_execution'} if kinds is None else kinds)
            if name == 'nemo_relay':
                if isinstance(relay, Exception): raise relay
                return relay
            raise AssertionError(name)
        return patch.object(check, 'import_module', side_effect=imports)

    def test_default_off_does_not_read_config_or_import_relay(self):
        for flag in [None, '', '0']:
            env = {} if flag is None else {'INCISE_HERMES_VERIFIED_CAP_REPORT': flag}
            with patch.object(check, 'Path', side_effect=AssertionError('No config read')):
                self.assertEqual(check.inspect_cap_configuration(env), [])
            with patch.object(check, 'import_module', return_value=SimpleNamespace(VALID_MIDDLEWARE={'llm_request','tool_execution'})) as imports:
                self.assertEqual(check.inspect_host(env), [])
                self.assertEqual([x.args[0] for x in imports.call_args_list], ['hermes_cli.middleware'])

    def test_empty_and_comment_only_config_match_recipe(self):
        self.assertEqual(self.codes(), set())
        self.file.write_text('# Comments do not configure a plugin.\n')
        self.assertEqual(self.codes(), set())

    def test_bad_flag_and_missing_selection_file_or_directory(self):
        self.assertIn('cap.optin', self.codes({**self.env, 'INCISE_HERMES_VERIFIED_CAP_REPORT':'true'}))
        for selected in ['', str(self.file.parent/'missing.toml'), str(self.file.parent)]:
            with self.subTest(selected=selected):
                self.assertIn('cap.configuration', self.codes({**self.env, 'HERMES_NEMO_RELAY_PLUGINS_TOML':selected}))

    def test_bad_oversized_and_secret_bearing_configs_are_redacted(self):
        for data in [b'\xff', b'api_key = "DO_NOT_PRINT\n', b'x' * 65537]:
            with self.subTest(data_length=len(data)):
                self.file.write_bytes(data)
                findings = check.inspect_cap_configuration(self.env)
                self.assertEqual([x['code'] for x in findings], ['cap.configuration'])
                self.assertNotIn('DO_NOT_PRINT', json.dumps(findings))

    def test_nonempty_valid_configuration_is_separate_recipe_warning(self):
        self.file.write_text('[exporter]\napi_key="DO_NOT_PRINT"\n')
        findings = check.inspect_cap_configuration(self.env)
        self.assertEqual([(x['code'],x['severity']) for x in findings], [('cap.configuration_recipe','warning')])
        self.assertNotIn('DO_NOT_PRINT', json.dumps(findings))

    def test_permission_errors_are_redacted(self):
        with patch.object(Path, 'open', side_effect=PermissionError('DO_NOT_PRINT')):
            findings = check.inspect_cap_configuration(self.env)
        self.assertEqual(findings[0]['code'], 'cap.configuration')
        self.assertNotIn('DO_NOT_PRINT', json.dumps(findings))

    def test_host_requires_execution_middleware(self):
        with self.host(fake_relay(), {'llm_request','tool_execution'}):
            self.assertIn('cap.middleware', {x['code'] for x in check.inspect_host(self.env)})

    def test_missing_relay_or_api_is_redacted(self):
        for relay in [ImportError('DO_NOT_PRINT'), SimpleNamespace()]:
            with self.host(relay): findings = check.inspect_host(self.env)
            self.assertIn('cap.relay_api', {x['code'] for x in findings})
            self.assertNotIn('DO_NOT_PRINT', json.dumps(findings))

    def test_constructor_refusal_and_codec_shape_mismatch(self):
        relay = fake_relay(); relay.AnnotatedLLMRequest.side_effect = TypeError('DO_NOT_PRINT')
        with self.host(relay): findings = check.inspect_host(self.env)
        self.assertEqual(findings[0]['code'], 'cap.relay_api')
        self.assertNotIn('DO_NOT_PRINT', json.dumps(findings))
        relay = fake_relay(); relay.codecs.OpenAIChatCodec.return_value.encode.return_value = SimpleNamespace(content={})
        relay.codecs.OpenAIChatCodec.return_value.encode.side_effect = None
        with self.host(relay): findings = check.inspect_host(self.env)
        self.assertEqual(findings[0]['code'], 'cap.relay_api')

    def test_public_data_probe_never_initializes_registers_or_executes(self):
        relay = fake_relay()
        with self.host(relay): self.assertEqual(check.inspect_host(self.env), [])
        for callback in [relay.scope.get_handle, relay.intercepts.register_llm_request,
                         relay.intercepts.deregister_llm_request, relay.plugin.initialize, relay.llm.execute]:
            callback.assert_not_called()
        relay.AnnotatedLLMRequest.assert_called_once()
        relay.codecs.OpenAIChatCodec.return_value.decode.assert_called_once()
        relay.codecs.OpenAIChatCodec.return_value.encode.assert_called_once()

    def test_main_reports_prerequisites_separately_from_dispatch(self):
        config = Path(self.tmp.name) / 'config.json'; config.write_text(json.dumps(CONFIG))
        output = io.StringIO()
        with patch.dict(os.environ, self.env), self.host(fake_relay()), contextlib.redirect_stdout(output):
            code = check.main(['--config',str(config),'--binary',str(BINARY),'--check-host','--json'])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report['status'], 'ready')
        self.assertTrue(report['cap_configuration_checked'])
        self.assertTrue(report['cap_host_prerequisites_checked'])
        self.assertFalse(report['cap_runtime_dispatch_checked'])
        self.assertEqual(report['generation_requests'], 0)
        self.assertFalse(report['configuration_changed'])


class StrictConfigTests(unittest.TestCase):
    setUp = CapConfigTests.setUp
    host = CapConfigTests.host
    def test_strict_flag_requires_its_own_valid_configuration(self):
        env = {**ENV, 'INCISE_HERMES_TOOL_ONLY': '1'}
        self.assertEqual([x['code'] for x in check.inspect_strict_configuration(env)],
                         ['strict.configuration'])
        env['HERMES_NEMO_RELAY_PLUGINS_TOML'] = str(self.file)
        self.assertEqual(check.inspect_strict_configuration(env), [])
        env['INCISE_HERMES_TOOL_ONLY'] = 'true'
        self.assertEqual([x['code'] for x in check.inspect_strict_configuration(env)], ['strict.optin'])

    def test_strict_host_prerequisites_do_not_execute_provider(self):
        env = {'INCISE_HERMES_TOOL_ONLY': '1'}
        relay = fake_relay()
        with self.host(relay):
            self.assertEqual(check.inspect_host(env), [])
        relay.llm.execute.assert_not_called()
        relay.plugin.initialize.assert_not_called()
        with self.host(fake_relay(), {'llm_request', 'tool_execution'}):
            self.assertIn('strict.middleware', {x['code'] for x in check.inspect_host(env)})
        with self.host(ImportError('DO_NOT_PRINT')):
            findings = check.inspect_host(env)
        self.assertIn('strict.relay_api', {x['code'] for x in findings})
        self.assertNotIn('DO_NOT_PRINT', json.dumps(findings))


if __name__ == '__main__':
    unittest.main()
