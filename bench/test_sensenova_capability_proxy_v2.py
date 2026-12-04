"""Real urllib HTTPError regression plus the original proxy contract."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import test_sensenova_capability_proxy_v1 as original
from sensenova_hermes_capability_proxy_v2 import CapabilityProxy


class CapabilityProxyV2Tests(original.CapabilityProxyTests):
    def setUp(self):
        super().setUp()
        self.proxy = CapabilityProxy(self.plan, self.pool, self.exchange)

    def real_server(self, *, oversized=False):
        props = self.props
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, status, value):
                data = value if isinstance(value, bytes) else json.dumps(value).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self):
                requests.append(('GET', self.path))
                self.send(200, props)

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                requests.append(('POST', self.path, payload))
                value = b'x' * (1024 * 1024 + 1) if oversized else {'error': {'message': 'incise_tool_only requires named choice'}}
                self.send(400, value)

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.plan['endpoint'] = f'http://127.0.0.1:{server.server_port}/v1'
        return requests

    def test_real_http400_body_and_status_survive_urllib_wrapper(self):
        requests = self.real_server()
        proxy = CapabilityProxy(self.plan, self.pool)
        payload = {'messages': [], 'tool_choice': 'auto'}
        handler = self.handler('POST', '/apply-template', payload)
        self.assertTrue(proxy.handle(handler))
        self.assertEqual(handler.recorded_status, [400])
        self.assertEqual(json.loads(handler.wfile.getvalue()),
                         {'error': {'message': 'incise_tool_only requires named choice'}})
        self.assertEqual(requests, [('GET', '/props'), ('POST', '/apply-template', payload), ('GET', '/props')])
        record, = self.records()
        self.assertTrue(record['origin_runtime_verified'])
        self.assertFalse(record['forwarded_to_model'])

    def test_real_http_error_response_size_is_bounded(self):
        self.real_server(oversized=True)
        handler = self.handler('POST', '/apply-template', {'messages': []})
        self.assertTrue(CapabilityProxy(self.plan, self.pool).handle(handler))
        self.assertEqual(handler.recorded_status, [412])
        self.assertIn('Capability response too large', handler.wfile.getvalue().decode())
        self.assertFalse(self.records()[0]['origin_runtime_verified'])
