import copy
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from sensenova_hermes_continuation_v1 import build_host, OLD_SUMMARY, NEW_SUMMARY, replace_once

FIXTURE = Path(__file__).parent/'synthetic/hermes-chat-summary-v1-20261201.py'


class ContinuationTests(unittest.TestCase):
    def harness(self, corrected=True, fail=False):
        sent, contexts = [], []
        base = {'model':'sensenova-loop-9b-q8','messages':[{'role':'user','content':'Summarize'}]}
        def middleware(request, **context):
            contexts.append(context)
            if fail:
                raise RuntimeError('test fault')
            controlled = copy.deepcopy(request)
            controlled.update(seed=239, max_tokens=4096, parallel_tool_calls=False)
            return SimpleNamespace(payload=controlled)
        def managed(agent, request_id, request, callback, **kwargs):
            sent.append(copy.deepcopy(request))
            return callback(request)
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs:'summary')))
        agent = SimpleNamespace(session_id='session', _current_task_id='task', _current_turn_id='turn',
            platform='cli', model='sensenova-loop-9b-q8', provider='custom', base_url='http://localhost/v1', api_mode='chat_completions',
            _build_api_kwargs=lambda messages:base, _ensure_primary_openai_client=lambda **kwargs:client)
        source = FIXTURE.read_text()
        if corrected:
            source = replace_once(source, OLD_SUMMARY, NEW_SUMMARY)
        namespace = {'sanitize_outbound_kwargs':lambda *args:None, '_managed_summary_call':managed,
                     '_summary_text':lambda agent,response:response,
                     'bypass_chat_sdk_request_transform':lambda request,client:request}
        exec(compile(source,str(FIXTURE),'exec'),namespace)
        return namespace['_chat_summary_attempt'],agent,base,sent,contexts,middleware

    def test_original_omits_controls_and_middleware(self):
        function,agent,base,sent,contexts,middleware = self.harness(corrected=False)
        self.assertEqual(function(agent,[],'summary-id')(0),'summary')
        self.assertNotIn('seed',sent[0]);self.assertEqual(contexts,[])

    def test_retry_uses_controls_and_actual_turn_identity(self):
        function,agent,base,sent,contexts,middleware = self.harness()
        original = copy.deepcopy(base)
        with patch.dict(sys.modules,{'hermes_cli.middleware':SimpleNamespace(apply_llm_request_middleware=middleware)}):
            attempt = function(agent,[],'summary-id')
            self.assertEqual(attempt(0),'summary');self.assertEqual(attempt(1),'summary')
        self.assertEqual(base,original)
        self.assertEqual([c['retry_count'] for c in contexts],[0,1])
        for request,context in zip(sent,contexts):
            self.assertEqual((request['seed'],request['max_tokens'],request['parallel_tool_calls']),(239,4096,False))
            self.assertEqual((context['session_id'],context['task_id'],context['turn_id']),('session','task','turn'))
            self.assertEqual(context['api_request_id'],'summary-id')
            self.assertEqual(context['call_role'],'iteration_summary')

    def test_middleware_failure_does_not_send_uncontrolled_request(self):
        function,agent,base,sent,contexts,middleware = self.harness(fail=True)
        with patch.dict(sys.modules,{'hermes_cli.middleware':SimpleNamespace(apply_llm_request_middleware=middleware)}):
            with self.assertRaises(RuntimeError):function(agent,[],'summary-id')(0)
        self.assertEqual(sent,[])

    def test_agents_keep_distinct_contexts(self):
        function,agent,base,sent,contexts,middleware = self.harness()
        with patch.dict(sys.modules,{'hermes_cli.middleware':SimpleNamespace(apply_llm_request_middleware=middleware)}):
            function(agent,[],'first')(0)
            agent._current_task_id='other-task';agent._current_turn_id='other-turn'
            function(agent,[],'second')(0)
        self.assertEqual([c['task_id'] for c in contexts],['task','other-task'])

    def test_host_hash_refusal_does_not_write(self):
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/'overlay'
            with self.assertRaises(ValueError):build_host(FIXTURE,'wrong',output)
            self.assertFalse(output.exists())

    def test_changed_source_site_refused(self):
        with self.assertRaises(ValueError):replace_once('unrelated code',OLD_SUMMARY,NEW_SUMMARY)
        with self.assertRaises(ValueError):replace_once(OLD_SUMMARY+OLD_SUMMARY,OLD_SUMMARY,NEW_SUMMARY)


if __name__ == '__main__':unittest.main()
