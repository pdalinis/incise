"""Actual product middleware must dispatch once and report only genuine checks."""
import json
import unittest
from unittest.mock import patch
from sensenova_test_plugin_v1 import load_plugin


class WorkflowVerificationTests(unittest.TestCase):
    def setUp(self):
        self.plugin=load_plugin()
        self.adapter=self.plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',standard_tools=['table_edit'],
            serialize_write=self.plugin._serialize_write,tool_error=self.plugin.tool_error,tool_result=self.plugin.tool_result)
        self.state=self.plugin.safe_routed.RoutedState('turn',None,sense_nova=True);self.state.ordinary_coding=True
        self.adapter._states[('session','task')]=self.state
        self.value={'description':'Applied.','path':'/private/tmp/incise-check-unit.md','hash':'a'*64,'changed':True}
        self.report={'schema_version':1,'hash':'a'*64,'status':'warning','findings':[{'code':'example','repair_class':'manual'}]}
        self.dispatch=[]

    def run_write(self,session='session'):
        def next_call(args):self.dispatch.append(args);return json.dumps(self.value)
        return json.loads(self.adapter.tool_execution(tool_name='table_edit',args={},next_call=next_call,session_id=session,task_id='task'))

    def test_one_dispatch_readonly_check_and_manual_findings_retained(self):
        with patch.object(self.plugin.runner,'invoke',return_value=(0,self.report,'')) as invoke:
            value=self.run_write()
            self.assertEqual(self.dispatch,[{}]);invoke.assert_called_once_with(['check',self.value['path']])
            self.assertTrue(value['verification']['verified']);self.assertEqual(value['verification']['report'],self.report)

    def test_wrong_hash_or_checker_failure_cannot_claim_validation(self):
        with patch.object(self.plugin.runner,'invoke',return_value=(0,{**self.report,'hash':'b'*64},'')):
            value=self.run_write();self.assertTrue(value['changed']);self.assertFalse(value['verification']['verified'])
        with patch.object(self.plugin.runner,'invoke',side_effect=RuntimeError('checker unavailable')):
            value=self.run_write();self.assertTrue(value['changed']);self.assertFalse(value['verification']['verified'])

    def test_other_session_and_disabled_compositions_do_not_borrow_receipts(self):
        with patch.object(self.plugin.runner,'invoke') as invoke:
            self.assertNotIn('verification',self.run_write('other'));invoke.assert_not_called()
            for field in ['sense_nova','ordinary_coding']:
                setattr(self.state,field,False)
                self.assertNotIn('verification',self.run_write());invoke.assert_not_called()
                setattr(self.state,field,True)


if __name__=='__main__':unittest.main()
