"""Require actual successful SDK termination evidence, not a claimed completion."""
import copy
import unittest
from sensenova_pi_native_qualification import native_result

class NativeCompletionEvidence(unittest.TestCase):
    def response(self):
        return {'error':None,'capped':False,'provider_requests':[{}],
                'tool_execution_events':[{'tool_call_id':'applied','name':'list_append_target','is_error':False,
                  'provider_request_count':1,'result':{'terminate':True,'content':[{'type':'text','text':'Applied: inserted an item.'}]}}],
                'tool_results':[{'tool_call_id':'applied','is_error':False,'content':'Applied: inserted an item.','details':{'changed':True}}]}

    def test_real_result_requires_matching_terminating_event_and_no_later_generation(self):
        raw=self.response()
        self.assertEqual(native_result(raw)['text'],'Applied: inserted an item.')
        for change in ['missing_event','extra_generation','different_result','failed_event','not_terminating','capped']:
            invalid=copy.deepcopy(raw)
            if change=='missing_event':invalid['tool_execution_events']=[]
            if change=='extra_generation':invalid['provider_requests'].append({})
            if change=='different_result':invalid['tool_results'][0]['content']='Something else.'
            if change=='failed_event':invalid['tool_execution_events'][0]['is_error']=True
            if change=='not_terminating':invalid['tool_execution_events'][0]['result']['terminate']=False
            if change=='capped':invalid['capped']=True
            with self.subTest(change=change):self.assertIsNone(native_result(invalid))

if __name__=='__main__':unittest.main()
