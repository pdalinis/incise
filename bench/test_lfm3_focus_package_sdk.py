"""Actual SDK schema rejection must not leave a previous focus writable."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = Path(os.environ.get('INCISE_FOCUS_REFERENCE_ROOT', ROOT))
BINARY = Path(os.environ.get('INCISE_FOCUS_TEST_BIN', ROOT / 'target/debug/incise'))
SDK = ROOT / 'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js'
WORKER = REFERENCE / 'bench/lfm3_read_gate_equivalence_trial.mjs'
ENTRY = Path(os.environ.get('INCISE_FOCUS_TEST_PACKAGE_EXTENSION', ROOT / 'plugins/pi/extension/index.ts'))
TOOLS = ['read', 'edit', 'write', 'table_edit', 'list_edit', 'section_edit', 'frontmatter_edit', 'table_get',
         'md_tables', 'md_lists', 'md_outline', 'md_focus', 'incise_standard', 'focus_*', '*_target',
         'table_query', 'frontmatter_set_*', 'frontmatter_clear', 'md_check']


def wire(calls=None, finish='tool_calls'):
    delta = {'content': 'Done.'} if calls is None else {'tool_calls': [
        {'index': i, 'id': f'call-{i}', 'type': 'function', 'function': {'name': c['name'], 'arguments': json.dumps(c['arguments'])}}
        for i, c in enumerate(calls)]}
    chunks = [{'choices': [{'index': 0, 'delta': {'role': 'assistant', **delta}, 'finish_reason': None}]},
              {'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop' if calls is None else finish}],
               'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}]
    return ''.join('data: ' + json.dumps({'id': 'cpu', 'object': 'chat.completion.chunk', **c}) + '\n\n' for c in chunks) + 'data: [DONE]\n\n'


@unittest.skipUnless(SDK.is_file() and BINARY.is_file() and WORKER.is_file() and shutil.which('node'), 'built CLI, SDK and CPU worker required')
class PackageFocusSDKTests(unittest.TestCase):
    def exchange(self, invalid=None, refusal='Validation failed', mode='separate', valid=False):
        with tempfile.TemporaryDirectory(prefix='incise-focus-package-schema-') as name:
            work = Path(name).resolve();cwd = work / 'wiki';cwd.mkdir();agent = work / 'agent';agent.mkdir();trace = work / 'trace';trace.mkdir()
            fixture = cwd / 'handbook.md'
            shutil.copyfile(ROOT / 'bench/synthetic/lfm3-fresh-v1/cedar-operations.md', fixture)
            before = fixture.read_bytes()
            registry = cwd / 'registry.md'
            shutil.copyfile(ROOT / 'bench/synthetic/lfm3-fresh-v1/atlas-registry.md', registry)
            registry_before = registry.read_bytes()
            calls = [{'name': 'md_focus', 'arguments': {'path': 'handbook.md', 'kind': 'list', 'heading': 'Tasks'}},
                     {'name': 'md_focus', 'arguments': invalid},
                     {'name': 'focus_list_check', 'arguments': {'match': 'notify on-call', 'checked': True}}]
            if valid:
                calls = [calls[0], calls[2], {'name': 'md_focus', 'arguments': {'path': 'registry.md', 'kind': 'frontmatter'}},
                         {'name': 'focus_frontmatter_boolean', 'arguments': {'key': 'draft', 'value': True}}]
            request = {'piSdk': str(SDK), 'extension': str(ENTRY),
                'cwd': str(cwd), 'agentDir': str(agent), 'traceDir': str(trace), 'fixture': str(fixture),
                'endpoint': 'http://127.0.0.1:1/v1', 'model': {'id': 'lfm3-1.7b-q8', 'reasoning': True, 'contextWindow': 32768, 'maxTokens': 8192},
                'tools': TOOLS, 'prompt': 'Inspect the handbook checklist, then inspect another target.',
                'seed': 2305, 'maxTurns': 8, 'recordActiveTools': True, 'mockCalls': calls}
            if mode != 'separate':
                request.pop('mockCalls')
                request['replayWires'] = ([wire(calls[:2]), wire([calls[2]]), wire()] if mode == 'batched' else
                                          [wire([calls[0]]), wire([calls[1]], finish='length'), wire([calls[2]]), wire()])
            env = {**os.environ, 'INCISE_BIN': str(BINARY), 'INCISE_PROFILE': 'lfm3-routed', 'INCISE_LFM3_FOCUS': '1'}
            process = subprocess.run(['node', str(WORKER)], input=json.dumps(request), text=True,
                                     capture_output=True, env=env, timeout=45)
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads(process.stdout.split('PI_BENCH_RESULT=', 1)[1])
            self.assertFalse(result.get('error'));self.assertFalse(result.get('capped'))
            if valid:
                self.assertEqual(len(result['tool_results']), 4)
                self.assertFalse(any(r['is_error'] for r in result['tool_results']))
                self.assertEqual(fixture.read_bytes(), before.replace(b'- [ ] notify on-call', b'- [x] notify on-call'))
                self.assertEqual(registry.read_bytes(), registry_before.replace(b'draft: false', b'draft: true'))
                return
            self.assertEqual(len(result['tool_results']), 3)
            self.assertEqual(fixture.read_bytes(), before)
            self.assertEqual(registry.read_bytes(), registry_before)
            self.assertEqual([r['is_error'] for r in result['tool_results']], [False, True, True])
            self.assertIn(refusal, result['tool_results'][1]['content'])
            payload = json.loads((trace / ('request-0002.json' if mode == 'batched' else 'request-0003.json')).read_text())
            self.assertNotIn('focus_list_check', [t['function']['name'] for t in payload['tools']])

    def test_invalid_kind_clears_binding_before_sdk_schema_rejection(self):
        self.exchange({'path': 'handbook.md', 'kind': 'invalid'})

    def test_missing_required_path_clears_binding_before_sdk_schema_rejection(self):
        self.exchange({'kind': 'frontmatter'})

    def test_sdk_coerced_invalid_path_still_discards_the_old_binding(self):
        self.exchange({'path': 42, 'kind': 'frontmatter'}, refusal='Focus requires')

    def test_a_batched_schema_invalid_refocus_cannot_leave_an_earlier_binding_live(self):
        self.exchange({'path': 'handbook.md', 'kind': 'invalid'}, mode='batched')

    def test_a_truncated_refocus_cannot_leave_the_previous_binding_live(self):
        self.exchange({'path': 'handbook.md', 'kind': 'frontmatter'}, refusal='output token limit', mode='truncated')

    def test_valid_focus_edits_still_complete_across_two_files(self):
        self.exchange(valid=True)


if __name__ == '__main__':
    unittest.main()
