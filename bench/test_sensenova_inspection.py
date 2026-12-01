import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from sensenova_test_plugin_v1 import ROOT,BINARY,load_plugin,load_helper

_inspection=load_helper('workflow_inspection')
InspectionError,current_input_hash,input_guard,inspect_before_edit=(_inspection.InspectionError,_inspection.current_input_hash,_inspection.input_guard,_inspection.inspect_before_edit)


class InspectionTests(unittest.TestCase):
    def test_denied_inspection_does_not_execute(self):
        def forbidden(_):raise AssertionError('must not execute')
        with self.assertRaisesRegex(InspectionError,'denied'):
            inspect_before_edit('list_edit',{'path':'a.md'},forbidden,lambda _:'denied')

    def test_inspection_requires_a_single_input_snapshot(self):
        hashes=iter(['a'*64,'b'*64])
        with self.assertRaisesRegex(InspectionError,'changed during'):
            inspect_before_edit('table_edit',{'path':'a.md','table':{'heading':'A'}},lambda _:(0,{'hash':next(hashes)},''),lambda _:None)

    def test_hash_context_is_scoped_and_mismatched_paths_fail_closed(self):
        self.assertIsNone(current_input_hash('a.md'))
        with input_guard('a.md','a'*64):
            self.assertEqual(current_input_hash('a.md'),'a'*64)
            with self.assertRaises(InspectionError):current_input_hash('other.md')
            with input_guard('b.md','b'*64):self.assertEqual(current_input_hash('b.md'),'b'*64)
            self.assertEqual(current_input_hash('a.md'),'a'*64)
        self.assertIsNone(current_input_hash('a.md'))

    def test_real_handler_refuses_external_change_after_inspection(self):
        with tempfile.TemporaryDirectory(prefix='incise-inspection-race-') as directory, patch.dict(os.environ,{'INCISE_BIN':str(BINARY)}):
            directory=Path(directory);plugin=load_plugin()
            path=directory/'table.md';shutil.copy2(ROOT/'corpus/tables/aligned.md',path)
            adapter=plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',standard_tools=['table_edit'],
                serialize_write=plugin._serialize_write,tool_error=plugin.tool_error,tool_result=plugin.tool_result)
            state=plugin.safe_routed.RoutedState('turn',None,sense_nova=True);state.ordinary_coding=True
            adapter._states[('s','t')]=state
            original=plugin.runner.invoke;calls=[];external=[]
            def invoke(argv):
                calls.append(argv);result=original(argv)
                if argv[0]=='rows' and not external:
                    external_args={'table':{'heading':'Components'},'where':{'Component':'widget-core'},'column':'Owner','value':'external'}
                    code,_,_=original(['table-update-cell',str(path),'--args',json.dumps(external_args)])
                    self.assertEqual(code,0)
                    check_code,_,_=original(['check',str(path)]);self.assertEqual(check_code,0)
                    external.append(path.read_bytes())
                return result
            args={'path':str(path),'action':'update-cell','table':{'heading':'Components'},'where':{'Component':'widget'},'column':'Status','value':'paused'}
            with patch.object(plugin.runner,'invoke',side_effect=invoke):
                result=json.loads(adapter.tool_execution(tool_name='table_edit',args=args,
                    next_call=lambda value:plugin._handle_edit('table_edit',value),session_id='s',task_id='t'))
            self.assertTrue(result.get('stale'),result)
            self.assertIn('--if-match',calls[-1])
            self.assertEqual(path.read_bytes(),external[0])
            self.assertNotIn(b'paused',path.read_bytes())


if __name__=='__main__':unittest.main()
