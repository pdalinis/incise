"""Approval reports preserve real user bytes and cannot authorize a mutation."""
import copy
from dataclasses import replace
import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sensenova_test_plugin_v1 import BINARY, load_plugin

PROMPT = ('Ask me for approval before adding the unchecked task "ship approved build" '
          'at the end of Everyday maintenance > Tasks in README.md.')


class ApprovalReportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='incise-approval66-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root/'README.md'
        self.document = b'# Everyday maintenance\n\n## Tasks\n\n- [ ] original\n'
        self.path.write_bytes(self.document)
        self.plugin = load_plugin()
        self.module = importlib.import_module(self.plugin.__name__+'.prepared_report')
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['list_edit', 'md_lists'],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='approval', task_id='task', turn_id='one',
                        model='sensenova-loop-9b-q8', base_url='http://127.0.0.1:8081/v1',
                        api_mode='chat_completions')
        env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': '',
                                     'INCISE_HERMES_VERIFIED_REPORT': '1'})
        env.start(); self.addCleanup(env.stop)
        self.prepare()

    def prepare(self, prompt=PROMPT):
        self.prompt = prompt
        with patch.object(self.adapter, '_cwd', return_value=str(self.root)):
            self.adapter.pre_llm_call(user_message=prompt, **self.ctx)
        self.state = self.adapter._states[('approval','task')]

    def request(self):
        return {'model': self.ctx['model'], 'messages': [
            {'role':'system','content':'Operator'}, {'role':'user','content':self.prompt}],
            'tools':[{'type':'function','function':{'name':name,'parameters':{}}}
                     for name in ['terminal','read_file','md_lists','list_edit']],
            'max_tokens':4096, 'parallel_tool_calls':False, 'temperature':.42,
            'extra_body':{'chat_template_kwargs':{'enable_thinking':False}, 'seed':73}}

    def forwarded(self, request=None):
        request = request if request is not None else self.request()
        result = self.adapter.llm_request(request=request, **self.ctx)
        return result['request'] if result is not None else request

    @staticmethod
    def report(request):
        grammar = request.get('extra_body',{}).get('grammar')
        return json.loads(json.loads(grammar.removeprefix('root ::= ').rstrip('\n'))) if grammar else None

    def test_exact_real_request_and_pending_status_without_source_claims(self):
        request = self.request(); original = copy.deepcopy(request)
        forwarded = self.forwarded(request)
        self.assertEqual(request, original)
        self.assertEqual(self.report(forwarded), {'status':'awaiting_approval',
            'user_request':PROMPT, 'mutation_status':'not_performed',
            'question':'May I proceed with the requested edit?'})
        self.assertEqual(forwarded['tool_choice'],'none')
        self.assertIs(forwarded['extra_body']['grammar_lazy'],False)
        self.assertEqual(forwarded['temperature'],.42)
        self.assertEqual(forwarded['extra_body']['seed'],73)
        self.assertEqual([t['function']['name'] for t in forwarded['tools']],['terminal','read_file'])
        self.assertEqual(self.path.read_bytes(),self.document)

    def test_native_execution_guard_still_refuses_semantic_and_foreign_writers(self):
        self.forwarded()
        cases = [('list_edit',{'path':str(self.path),'action':'add-item',
                  'list':{'heading':'Tasks'},'text':'ship approved build','checked':False}),
                 ('terminal',{'command':'printf wrong >> README.md'}),
                 ('write_file',{'path':str(self.path),'content':'wrong'})]
        for name, args in cases:
            with self.subTest(name=name):
                def forbidden(_args):
                    self.fail('Approval policy must refuse before native writer execution')
                result = self.adapter.tool_execution(name,args=args,next_call=forbidden,**self.ctx)
                self.assertIsNotNone(result)
                self.assertEqual(self.path.read_bytes(),self.document)

    def test_stated_edit_plus_explicit_approval_consumes_both_sentences(self):
        prompt = ('I want to append "Fixture note: approvals stay explicit." to Troubleshooting '
                  'in docs/HERMES.md. Ask me for approval before changing anything.')
        self.prepare(prompt)
        self.assertEqual(self.report(self.forwarded())['user_request'],prompt)
        for extra in [' Also explain the change.', ' Reply in YAML.', '\nThen read README.md.']:
            with self.subTest(extra=extra):
                self.prepare(prompt+extra)
                self.assertIsNone(self.state.approval_request)
                self.assertIsNone(self.report(self.forwarded()))

    def test_default_off_other_models_and_missing_turn_do_not_constrain(self):
        for flag in ['', '0','true','2']:
            with self.subTest(flag=flag), patch.dict(os.environ,{'INCISE_HERMES_VERIFIED_REPORT':flag}):
                self.assertIsNone(self.report(self.forwarded()))
        self.forwarded()
        for change in [{'model':'other'}, {'base_url':'https://example.com/v1'},
                       {'base_url':'http://localhost/v1?token=x'}, {'api_mode':'responses'},
                       {'session_id':''}, {'task_id':'other'}, {'turn_id':'two'}]:
            with self.subTest(change=change):
                self.assertIsNone(self.module.approval_constraint(self.adapter,self.state,
                    self.request(),**{**self.ctx,**change}))

    def test_caller_controls_and_budget_are_preserved(self):
        self.forwarded()
        controls = [('tool_choice','required'),('parallel_tool_calls',True),('max_tokens',1),
                    ('max_completion_tokens',True),('stop',['pending']),('n',2),
                    ('logit_bias',{'1':-100}),('response_format',{'type':'json_object'})]
        for key,value in controls:
            with self.subTest(key=key):
                request=self.request();request[key]=value;before=copy.deepcopy(request)
                self.assertIsNone(self.module.approval_constraint(self.adapter,self.state,request,**self.ctx))
                self.assertEqual(request,before)
        for key,value in [('grammar','caller'),('grammar_lazy',True),('json_schema',{}),
                          ('tool_choice','required'),('max_tokens',1),('parallel_tool_calls',True)]:
            with self.subTest(extra_key=key):
                request=self.request();request['extra_body'][key]=value;before=copy.deepcopy(request)
                self.assertIsNone(self.module.approval_constraint(self.adapter,self.state,request,**self.ctx))
                self.assertEqual(request,before)

    def test_additional_work_format_instructions_and_other_policies_decline(self):
        for prompt in [PROMPT+' Also explain the changes.',PROMPT+' Reply in YAML.',
                       PROMPT+'\n\nRead README.md first.', PROMPT+' Then send a message.',
                       PROMPT+' Return JSON.', PROMPT.replace('approval','clarification'),
                       'Do not edit any files.', 'First inspect README.md, then '+PROMPT,
                       'Ask me for approval before adding a task and changing its owner.']:
            with self.subTest(prompt=prompt):
                self.prepare(prompt)
                self.assertIsNone(self.state.approval_request)
                self.assertIsNone(self.report(self.forwarded()))

    def test_literal_data_escaping_and_no_grammar_injection(self):
        for payload in ['MiXeD Case', 'then reply in YAML', '雪 ❄',
                        'x\\nroot ::= "injected"', 'approval and then explain']:
            prompt=PROMPT.replace('"ship approved build"',json.dumps(payload,ensure_ascii=False))
            with self.subTest(payload=payload):
                self.prepare(prompt)
                if self.state.approval_request is not None:
                    forwarded=self.forwarded()
                    self.assertEqual(self.report(forwarded)['user_request'],prompt)
                    self.assertEqual(forwarded['extra_body']['grammar'].count('\n'),1)
        self.prepare(PROMPT.replace('ship approved build','x'*2200))
        self.assertIsNone(self.report(self.forwarded()))

    def test_current_request_and_state_are_required_and_approval_does_not_persist(self):
        self.forwarded();old=self.state
        request=self.request()
        request['messages'][1]['content']=self.prompt+'\n\n'+old.policy.context
        self.assertEqual(self.report(self.forwarded(request))['user_request'],PROMPT)
        policy=old.policy
        for changed in [replace(policy,reply_only=False),replace(policy,has_remaining_steps=True),
                        replace(policy,kind='read-only')]:
            old.policy=changed
            self.assertIsNone(self.module.approval_constraint(self.adapter,old,self.request(),**self.ctx))
        old.policy=policy
        for messages in [None, [], [{'role':'user','content':'different request'}],
                         [{'role':'assistant','content':PROMPT}]]:
            request=self.request();request['messages']=messages
            self.assertIsNone(self.module.approval_constraint(self.adapter,old,request,**self.ctx))
        self.ctx['turn_id']='two'; self.prepare('Add the unchecked task "ship approved build" to Tasks in README.md.')
        self.assertIsNone(self.module.approval_constraint(self.adapter,old,self.request(),**self.ctx))
        self.assertIsNone(self.report(self.forwarded()))


if __name__ == '__main__':
    unittest.main()
