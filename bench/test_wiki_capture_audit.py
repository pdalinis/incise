import base64
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import wiki_capture_audit as capture


def audit(data, terminal='eof', status=200):
    return {'schema_version': 1, 'tag': '0001', 'terminal': terminal, 'status': status,
            'body_bytes': len(data), 'body_base64': base64.b64encode(data).decode(),
            'body_sha256': hashlib.sha256(data).hexdigest(), **({'error': 'aborted'} if terminal != 'eof' else {})}


class CaptureAuditTests(unittest.TestCase):
    def test_complete_sse_requires_done_finish_and_clean_body(self):
        data = b'data: {"choices":[{"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
        self.assertTrue(capture.classify(audit(data))[0])
        for value in (audit(data, 'body_error'), audit(data[:-8]), audit(b'data: [DONE]\n'), audit(data, status=400)):
            self.assertFalse(capture.classify(value)[0])

    def test_partial_utf8_and_preheader_error_are_retained_without_a_complete_claim(self):
        data = b'data: caf\xc3'
        complete, recovered = capture.classify(audit(data, 'body_error'))
        self.assertFalse(complete); self.assertEqual(recovered, data)
        self.assertEqual(capture.classify(audit(b'', 'fetch_error', None)), (False, b''))

    def test_byte_tampering_or_invalid_terminal_records_refuse(self):
        for key, value in [('body_bytes', 100), ('body_sha256', 'wrong'), ('terminal', 'unknown')]:
            record = audit(b'prefix'); record[key] = value
            with self.assertRaises(RuntimeError): capture.classify(record)
        with self.assertRaises(RuntimeError): capture.classify(audit(b'bytes before headers', 'fetch_error', None))

    def make_stage(self, work):
        stage = work / 'live'; stage.mkdir(); trace = stage / 'trace'; trace.mkdir()
        def write(path, data): path.write_text(json.dumps(data))
        write(work / 'server-props.json', dict(chat_template='pinned', bos_token='', eos_token=''))
        files = {'note.md': 'unchanged'}
        write(trace / 'initial-files.json', files)
        data = b'data: {"choices":[{"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
        write(trace / 'request-0001.json', {'messages': []})
        write(trace / 'audit-0001.json', audit(data))
        write(trace / 'raw-0001.json', {'status': 200, 'wire': data.decode(), 'slots': [{'generated': 'Done.'}]})
        (trace / 'turn-0001').mkdir()
        write(trace / 'turn-0001/checkpoint.json', {'files': files, 'message': {'content': [{'type': 'text', 'text': 'Done.'}]}, 'tool_results': []})
        (trace / 'request-0002.json').write_text('{"messages":[]}')
        partial = audit(b'data: {"choices":', 'body_error'); partial['tag'] = '0002'
        write(trace / 'audit-0002.json', partial)
        write(trace / 'result.json', {'recorded_requests': 2, 'final_files': files})
        return stage, trace, {'task_id': 'pilot-001', 'condition': 'baseline', 'trace_dir': str(trace), 'timed_out': True, 'turn_capped': False}

    def test_terminal_cancel_is_counted_and_only_complete_generation_is_replayed(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder); stage, trace, row = self.make_stage(work)
            with patch.object(capture.subprocess, 'check_output', return_value=b'[{"same_calls_as_delivered":true}]'):
                capture.replay_stage(SimpleNamespace(work=work, probe=Path('unused')), stage, [row])
            result = json.loads((stage / 'parser-replay.json').read_text())
            self.assertEqual(result['byte_audited_requests'], 2)
            self.assertEqual(len(result['records']), 1)
            self.assertEqual(len(result['partial_sessions']), 1)
            self.assertTrue(result['all_requests_accounted'])

    def test_cancellation_cannot_hide_a_missing_audit_complete_capture_or_write(self):
        for fault in ('missing-audit', 'missing-raw', 'write', 'delivered-call', 'not-budget'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as folder:
                work = Path(folder); stage, trace, row = self.make_stage(work)
                if fault == 'missing-audit': (trace / 'audit-0002.json').unlink()
                if fault == 'missing-raw': (trace / 'raw-0001.json').unlink()
                if fault == 'write': (trace / 'result.json').write_text(json.dumps({'recorded_requests': 2, 'final_files': {'note.md': 'wrong'}}))
                if fault == 'delivered-call':
                    (trace / 'turn-0002').mkdir(); (trace / 'turn-0002/checkpoint.json').write_text(json.dumps({'files': {'note.md': 'unchanged'}, 'message': {'content': [{'type': 'toolCall', 'name': 'write'}]}, 'tool_results': []}))
                if fault == 'not-budget': row['timed_out'] = False
                with self.assertRaises(RuntimeError): capture.replay_stage(SimpleNamespace(work=work, probe=Path('unused')), stage, [row])


if __name__ == '__main__': unittest.main()
