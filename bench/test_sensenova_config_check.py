import copy
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'plugins/hermes'
BINARY = Path(os.environ.get('INCISE_BIN', str(ROOT / 'target/debug/incise')))
VERSION = re.search('^version: (.+)$', (PLUGIN / 'plugin.yaml').read_text(), re.M).group(1)
spec = importlib.util.spec_from_file_location('check', PLUGIN / 'sensenova_check.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
CONFIG = json.loads((PLUGIN / 'examples/sensenova-models.json').read_text())
ENV = {'INCISE_PROFILE': 'safe-routed', 'INCISE_HERMES_MAX_TOKENS': '4096', 'INCISE_HERMES_PARALLEL_TOOL_CALLS': 'false'}

class ConfigTests(unittest.TestCase):

    def codes(self, cfg=None, env=None):
        return {f['code'] for f in check.inspect_recipe(CONFIG if cfg is None else cfg, ENV if env is None else env)[0]}

    def test_recorded_recipe(self):
        self.assertEqual(self.codes(), set())
        self.assertEqual(CONFIG,json.loads((ROOT/'bench/sensenova_loop_9b_q8_hermes_models.example.json').read_text()))

    def test_native_none_is_not_template_thinking_off(self):
        c = copy.deepcopy(CONFIG)
        c['agent']['reasoning_effort'] = 'none'
        self.assertIn('reasoning.native', self.codes(c))

    def test_custom_key_not_alias(self):
        c = copy.deepcopy(CONFIG)
        c['model_overrides']['sensenova-local'] = c['model_overrides'].pop('custom')
        self.assertIn('provider.capability_key', self.codes(c))

    def test_template_separate(self):
        c = copy.deepcopy(CONFIG)
        c['providers']['sensenova-local']['extra_body']['chat_template_kwargs']['enable_thinking'] = True
        self.assertIn('thinking.template', self.codes(c))

    def test_alias_and_profile(self):
        c = copy.deepcopy(CONFIG)
        c['model']['default'] = 'generic'
        self.assertIn('model.identity', self.codes(c))
        self.assertNotIn('profile.explicit', self.codes(env={**ENV, 'INCISE_PROFILE': 'auto'}))
        self.assertIn('profile.explicit', self.codes(env={**ENV, 'INCISE_PROFILE': 'standard'}))

    def test_auto_family_override_is_explicit(self):
        self.assertIn('profile.override',self.codes(env={**ENV,'INCISE_PROFILE':'auto','INCISE_MODEL_FAMILY':'unknown'}))
        self.assertNotIn('profile.override',self.codes(env={**ENV,'INCISE_PROFILE':'safe-routed','INCISE_MODEL_FAMILY':'unknown'}))

    def test_summary_controls_need_provider_defaults(self):
        config=copy.deepcopy(CONFIG);extra=config['providers']['sensenova-local']['extra_body']
        extra.pop('max_tokens');extra.pop('parallel_tool_calls')
        self.assertTrue({'output.provider','parallel.provider'}<=self.codes(config))
        self.assertIn('seed.provider',self.codes(env={**ENV,'INCISE_HERMES_SEED':'307'}))
        self.assertIn('seed.invalid',self.codes(env={**ENV,'INCISE_HERMES_SEED':'invalid'}))

    def test_eager_composition_is_not_tool_search_mode(self):
        config=copy.deepcopy(CONFIG);config['tools']['tool_search']={'mode':'off'}
        self.assertIn('tools.eager',self.codes(config))

    def test_host_capability_check_does_not_claim_dispatch(self):
        with patch.object(check,'import_module',return_value=SimpleNamespace(VALID_MIDDLEWARE={'llm_request','tool_execution'})):
            self.assertEqual(check.inspect_host(),[])
        with patch.object(check,'import_module',return_value=SimpleNamespace(VALID_MIDDLEWARE={'llm_request'})):
            self.assertEqual(check.inspect_host()[0]['code'],'host.middleware')
        with patch.object(check,'import_module',side_effect=ImportError('DO_NOT_PRINT')):
            findings=check.inspect_host();self.assertEqual(findings[0]['code'],'host.unavailable');self.assertNotIn('DO_NOT_PRINT',json.dumps(findings))

    def test_bad_cap_and_parallel(self):
        self.assertIn('output.invalid', self.codes(env={**ENV, 'INCISE_HERMES_MAX_TOKENS': 'bad'}))
        self.assertIn('parallel.invalid', self.codes(env={**ENV, 'INCISE_HERMES_PARALLEL_TOOL_CALLS': 'maybe'}))

    def test_missing_output_is_warning(self):
        f, _ = check.inspect_recipe(CONFIG, {'INCISE_PROFILE': 'safe-routed'})
        self.assertTrue(any((x['code'] == 'output.implicit' and x['severity'] == 'warning' for x in f)))

    def test_sampler_difference_is_warning(self):
        c = copy.deepcopy(CONFIG)
        c['providers']['sensenova-local']['extra_body']['temperature'] = 0.6
        f, _ = check.inspect_recipe(c, ENV)
        self.assertTrue(any((x['code'] == 'sampling.recipe' and x['severity'] == 'warning' for x in f)))

    def test_sampler_booleans_and_nonfinite_are_invalid(self):
        for key, value in [('temperature', True), ('top_k', False), ('top_p', float('nan'))]:
            config = copy.deepcopy(CONFIG)
            config['providers']['sensenova-local']['extra_body'][key] = value
            self.assertIn('sampling.invalid', self.codes(config))

    def test_plugin_must_be_enabled(self):
        config = copy.deepcopy(CONFIG)
        config['plugins']['enabled'] = []
        self.assertIn('plugin.enabled', self.codes(config))

    def test_recorded_transport(self):
        config = copy.deepcopy(CONFIG)
        config['providers']['sensenova-local']['transport'] = 'responses'
        self.assertIn('provider.transport', self.codes(config))

    def test_bad_shape(self):
        self.assertIn('config.shape', self.codes([]))

    def test_url_secret_redacted(self):
        c = copy.deepcopy(CONFIG)
        c['model']['base_url'] = 'http://user:DO_NOT_PRINT@localhost/v1?token=ALSO_SECRET'
        f, _ = check.inspect_recipe(c, ENV)
        self.assertIn('endpoint.invalid', {x['code'] for x in f})
        self.assertNotIn('DO_NOT_PRINT', json.dumps(f))
        self.assertNotIn('ALSO_SECRET', json.dumps(f))

    def test_invalid_port(self):
        c = copy.deepcopy(CONFIG)
        c['model']['base_url'] = 'http://localhost:wrong/v1'
        self.assertIn('endpoint.invalid', self.codes(c))

    def test_binary_missing(self):
        self.assertEqual(check.inspect_binary('/nonexistent/incise', VERSION)[0]['code'], 'binary.missing')

    def test_binary_version(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'incise'
            p.write_text('#!/bin/sh\nprintf "incise 0.0.0\\n"\n')
            p.chmod(493)
            self.assertEqual(check.inspect_binary(p, VERSION)[0]['code'], 'binary.version')

    def test_binary_schema(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'incise'
            p.write_text(f'#!/bin/sh\nif [ "$1" = "--version" ]; then printf "incise {VERSION}\\n"; else printf "[]\\n"; fi\n')
            p.chmod(493)
            self.assertEqual(check.inspect_binary(p, VERSION)[0]['code'], 'binary.unusable')

    def test_actual_cli(self):
        self.assertEqual(check.inspect_binary(BINARY, VERSION), [])

    def test_cli_invalid_config_does_not_echo_values(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'bad.json'
            p.write_text('{"api_key":"FAKE_SECRET", broken')
            r = subprocess.run([sys.executable, str(Path(check.__file__)), '--config', str(p), '--binary', str(BINARY), '--json'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertNotIn('FAKE_SECRET', r.stdout + r.stderr)

    def test_models_only_and_no_redirect_credentials(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):

            def log_message(self, *a):
                pass

            def do_GET(self):
                requests.append(self.path)
                if self.path.startswith('/redirect'):
                    self.send_response(302)
                    self.send_header('Location', '/exfil')
                    self.end_headers()
                    return
                body = json.dumps({'data': [{'id': check.MODEL}]}).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f'http://127.0.0.1:{server.server_port}'
            self.assertEqual(check.inspect_endpoint({'base_url': url, 'api_key': 'FAKE_KEY'}), [])
            f = check.inspect_endpoint({'base_url': url + '/redirect', 'api_key': 'FAKE_KEY'})
            self.assertEqual(f[0]['code'], 'endpoint.http')
            self.assertEqual(requests, ['/models', '/redirect/models'])
            self.assertNotIn('FAKE_KEY', json.dumps(f))
        finally:
            server.shutdown()
            server.server_close()
if __name__ == '__main__':
    unittest.main()
