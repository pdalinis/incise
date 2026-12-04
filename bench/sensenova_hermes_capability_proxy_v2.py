"""Record parser-only requests separately from scripted/actual completions.

The proxy forwards only /props and /apply-template here. Every response is
guarded by the complete live origin props, including its instance marker.
"""
import json
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from sensenova_deadline_v1 import remaining


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class CapabilityProxy:
    def __init__(self, plan, pool, exchange=None):
        self.plan = plan
        self.pool = pool
        self.exchange = exchange or self._exchange
        self.lock = threading.Lock()
        self.count = 0

    def _exchange(self, method, path, payload=None):
        endpoint = self.plan['endpoint']
        parsed = urlsplit(endpoint)
        assert (parsed.scheme == 'http' and parsed.hostname in {'localhost', '127.0.0.1', '::1'}
                and parsed.username is None and parsed.password is None
                and not parsed.query and not parsed.fragment and parsed.path.rstrip('/') == '/v1'), 'Local origin required'
        assert (method, path) in {('GET', '/props'), ('POST', '/apply-template')}
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(endpoint.rstrip('/')[:-3] + path, data=data,
                                         method=method, headers={'Content-Type': 'application/json'})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        deadline = min(self.plan['deadline_unix'], time.time() + 5)
        try:
            response = opener.open(request, timeout=remaining(deadline))
        except urllib.error.HTTPError as error:
            # HTTPError.fp is the underlying HTTPResponse, unlike a normal
            # response.fp (the buffered socket). Preserve its real400 body.
            response = error
        with response:
            # Keep the error wrapper alive until reading finishes: dropping it
            # closes its underlying response on current Python versions.
            transport = response.fp if isinstance(response, urllib.error.HTTPError) else response
            status = transport.status
            content_type = response.headers.get('Content-Type', 'application/json')
            body = bytearray()
            while not transport.isclosed():
                transport.fp.raw._sock.settimeout(remaining(deadline))
                chunk = transport.read1(min(65536, 1024 * 1024 + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
                assert len(body) <= 1024 * 1024, 'Capability response too large'
            return status, content_type, bytes(body)

    def _props(self):
        status, content_type, body = self.exchange('GET', '/props')
        assert status == 200 and json.loads(body) == self.plan['runtime'], 'Live capability origin runtime changed'
        return status, content_type, body

    def handle(self, handler):
        method, path = handler.command, handler.path
        if not self.plan.get('strict_prepared_calls'):
            return False
        if (method, path) not in {('GET', '/props'), ('POST', '/apply-template')}:
            return False
        with self.lock:
            index = self.count
            self.count += 1
        record = {'kind': 'parser_capability_no_inference', 'index': index,
                  'method': method, 'path': path, 'forwarded_to_model': False}
        try:
            assert time.time() < self.plan['deadline_unix'], 'Capability process safety bound reached'
            props = self._props()
            if method == 'GET':
                status, content_type, body = props
            else:
                length = int(handler.headers['Content-Length'])
                assert 0 < length <= 1024 * 1024, 'Capability payload too large'
                payload = json.loads(handler.rfile.read(length))
                assert isinstance(payload, dict), 'Capability request must be an object'
                record['payload'] = payload
                status, content_type, body = self.exchange(method, path, payload)
                self._props()
                assert status in (200, 400), 'Unexpected parser capability status'
            record['origin_runtime_verified'] = True
        except Exception as error:
            status, content_type = 412, 'application/json'
            body = json.dumps({'error': 'Parser capability forwarding refused', 'detail': str(error)}).encode()
            record['origin_runtime_verified'] = False
        record['response'] = {'status': status, 'content_type': content_type,
                              'body': body.decode('utf-8', errors='replace')}
        with self.lock:
            with (self.pool / 'capability_requests.jsonl').open('a') as stream:
                stream.write(json.dumps(record) + '\n')
        handler.send_response(status)
        handler.send_header('Content-Type', content_type)
        handler.send_header('Content-Length', str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)
        return True
