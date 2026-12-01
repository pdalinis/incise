import json
from pathlib import Path
import unittest

from sensenova_sse import read_sse

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / 'bench/results/sensenova_loop_9b_q8_terminal_provider_replay_v1_20261130/raw.jsonl'


class ProviderStreamTests(unittest.TestCase):
    def rows(self):
        return [json.loads(line) for line in POOL.read_text().splitlines()]

    def test_captured_http200_server_fault_preserves_partial_response(self):
        row = next(r for r in self.rows() if r['index'] == 2)
        result = read_sse(row['sse_lines'])
        self.assertEqual(result['protocol_error']['code'], 500)
        self.assertIn('peg-native', result['protocol_error']['message'])
        self.assertEqual(result['content'], row['raw_content'])
        self.assertFalse(result['done'])

    def test_captured_complete_stream_preserves_content_and_usage(self):
        row = next(r for r in self.rows() if r['index'] == 9)
        result = read_sse(row['sse_lines'])
        self.assertIsNone(result['protocol_error'])
        self.assertTrue(result['done'])
        self.assertEqual(result['content'], row['raw_content'])
        self.assertEqual(result['usage'], row['usage'])
        self.assertEqual(result['finish_reasons'], ['stop'])

    def test_disconnected_stream_is_not_success_even_after_stop(self):
        row = next(r for r in self.rows() if r['index'] == 9)
        result = read_sse(line for line in row['sse_lines'] if line != 'data: [DONE]')
        self.assertIsNotNone(result['protocol_error'])
        self.assertEqual(result['content'], row['raw_content'])

    def test_malformed_sse_is_a_retained_protocol_fault(self):
        result = read_sse([b'data: {not-json}\n'])
        self.assertIsNotNone(result['protocol_error'])
        self.assertEqual(result['sse_lines'], ['data: {not-json}'])


if __name__ == '__main__': unittest.main()
