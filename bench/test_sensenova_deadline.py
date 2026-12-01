import base64
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import urllib.request
from types import SimpleNamespace
import unittest
from sensenova_deadline_v1 import DeadlineExceeded, TransportInterrupted, remaining, read_response


class DeadlineTests(unittest.TestCase):
    def test_native_chunked_stream_finishes_without_resetting_deadline(self):
        class Handler(BaseHTTPRequestHandler):
            protocol_version='HTTP/1.1'
            def log_message(self,*_):pass
            def do_GET(self):
                self.send_response(200);self.send_header('Transfer-Encoding','chunked');self.end_headers()
                self.wfile.write(b'3\r\none\r\n3\r\ntwo\r\n0\r\n\r\n')
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}',timeout=5) as response:
                self.assertEqual(read_response(response,time.time()+5),b'onetwo')
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_native_urllib_response_uses_bounded_socket_reads(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_GET(self):
                self.send_response(200);self.send_header('Content-Length','20');self.end_headers();self.wfile.write(b'local protocol proof')
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}',timeout=5) as response:
                self.assertEqual(read_response(response,time.time()+5),b'local protocol proof')
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_no_request_budget_after_deadline(self):
        with self.assertRaises(DeadlineExceeded):remaining(10,lambda:10)
        self.assertEqual(remaining(10,lambda:9),1)

    def test_stream_progress_cannot_reset_absolute_deadline(self):
        ticks=iter([1,5,10]);timeouts=[]
        response=SimpleNamespace(fp=SimpleNamespace(raw=SimpleNamespace(_sock=SimpleNamespace(settimeout=timeouts.append))),
                                 read1=lambda _:b'chunk')
        with self.assertRaises(DeadlineExceeded) as caught:read_response(response,10,lambda:next(ticks))
        self.assertEqual(timeouts,[9,5])
        self.assertEqual(base64.b64decode(json.loads(caught.exception.read())['partial_response_base64']),b'chunkchunk')

    def test_complete_body_and_transport_timeout_remain_distinct_evidence(self):
        stream=io.BytesIO(b'body');timeouts=[]
        response=SimpleNamespace(fp=SimpleNamespace(raw=SimpleNamespace(_sock=SimpleNamespace(settimeout=timeouts.append))),read1=stream.read1)
        self.assertEqual(read_response(response,10,lambda:1),b'body')
        self.assertEqual(timeouts,[9,9])
        response.read1=lambda _:(_ for _ in ()).throw(TimeoutError())
        with self.assertRaises(TransportInterrupted) as caught:read_response(response,10,lambda:1)
        self.assertNotIsInstance(caught.exception,DeadlineExceeded)


if __name__=='__main__':unittest.main()
