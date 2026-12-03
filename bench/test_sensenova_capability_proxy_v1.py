"""Capability forwarding never consumes a scripted or actual model choice."""
import io
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest

from sensenova_hermes_capability_proxy_v1 import CapabilityProxy


class CapabilityProxyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='incise-capability-proxy-')
        self.addCleanup(tmp.cleanup)
        self.pool = Path(tmp.name)
        self.props = {'model_alias': 'sensenova-loop-9b-q8', 'media_marker': 'current'}
        self.plan = {'strict_prepared_calls': True, 'runtime': dict(self.props),
                     'deadline_unix': time.time() + 60, 'endpoint': 'http://127.0.0.1:8081/v1'}
        self.calls = []
        self.drift = False
        self.status = 400
        self.proxy = CapabilityProxy(self.plan, self.pool, self.exchange)

    def exchange(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if path == '/props':
            return 200, 'application/json', json.dumps(self.props).encode()
        self.assertEqual((method, path), ('POST', '/apply-template'))
        if self.drift:
            self.props['media_marker'] = 'replacement'
        return self.status, 'application/json', b'{"error":"incise_tool_only"}'

    def handler(self, method, path, payload=None):
        body = json.dumps(payload).encode()
        status, headers = [], []
        return SimpleNamespace(command=method, path=path, headers={'Content-Length': str(len(body))},
            rfile=io.BytesIO(body), wfile=io.BytesIO(), send_response=status.append,
            send_header=lambda *args: headers.append(args), end_headers=lambda: None,
            recorded_status=status, recorded_headers=headers)

    def records(self):
        return [json.loads(line) for line in (self.pool/'capability_requests.jsonl').read_text().splitlines()]

    def test_props_forwarded_from_exact_live_origin(self):
        handler = self.handler('GET', '/props')
        self.assertTrue(self.proxy.handle(handler))
        self.assertEqual(handler.recorded_status, [200])
        self.assertEqual(json.loads(handler.wfile.getvalue()), self.props)
        self.assertEqual(self.calls, [('GET', '/props', None)])
        record, = self.records()
        self.assertEqual(record['kind'], 'parser_capability_no_inference')
        self.assertIs(record['forwarded_to_model'], False)
        self.assertTrue(record['origin_runtime_verified'])

    def test_parser_refusal_is_preserved_and_guarded_before_after(self):
        payload = {'model': 'sensenova-loop-9b-q8', 'messages': [], 'tool_choice': 'auto'}
        handler = self.handler('POST', '/apply-template', payload)
        self.assertTrue(self.proxy.handle(handler))
        self.assertEqual(handler.recorded_status, [400])
        self.assertEqual([path for _, path, _ in self.calls], ['/props', '/apply-template', '/props'])
        self.assertEqual(self.calls[1][2], payload)
        record, = self.records()
        self.assertFalse(record['forwarded_to_model'])
        self.assertEqual(record['payload'], payload)
        self.assertFalse((self.pool/'requests.jsonl').exists())

    def test_runtime_drift_refuses_before_or_after_parser_request(self):
        for during in (False, True):
            with self.subTest(during=during):
                self.props['media_marker'] = 'current' if during else 'replacement'
                self.calls.clear()
                self.drift = during
                handler = self.handler('POST', '/apply-template', {'messages': []})
                self.assertTrue(self.proxy.handle(handler))
                self.assertEqual(handler.recorded_status, [412])
                self.assertFalse(self.records()[-1]['origin_runtime_verified'])
                self.assertEqual(len(self.calls), 3 if during else 1)

    def test_completion_unknown_paths_and_disabled_recipe_are_untouched(self):
        for method, path in [('POST', '/v1/chat/completions'), ('POST', '/chat/completions'),
                             ('GET', '/models'), ('POST', '/apply-template?x=1')]:
            with self.subTest(path=path):
                self.assertFalse(self.proxy.handle(self.handler(method, path, {'messages': []})))
        self.plan['strict_prepared_calls'] = False
        self.assertFalse(self.proxy.handle(self.handler('GET', '/props')))
        self.assertEqual(self.calls, [])
        self.assertEqual(self.proxy.count, 0)

    def test_expired_bound_and_oversized_payload_do_not_reach_parser(self):
        self.plan['deadline_unix'] = 0
        handler = self.handler('GET', '/props')
        self.assertTrue(self.proxy.handle(handler))
        self.assertEqual(handler.recorded_status, [412])
        self.assertEqual(self.calls, [])
        self.plan['deadline_unix'] = time.time() + 60
        handler = self.handler('POST', '/apply-template', {})
        handler.headers['Content-Length'] = str(1024 * 1024 + 1)
        self.assertTrue(self.proxy.handle(handler))
        self.assertEqual(handler.recorded_status, [412])
        self.assertEqual(self.calls, [('GET', '/props', None)])


if __name__ == '__main__':
    unittest.main()
