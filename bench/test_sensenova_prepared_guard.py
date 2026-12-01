"""Actual private Hermes routes must not recover through an inactive mutator."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from sensenova_hermes_inspection_v3 import build_plugin

ROOT=Path(__file__).resolve().parents[1]


class PreparedGuardTests(unittest.TestCase):
    def test_actual_prepared_write_read_and_completed_guards(self):
        with tempfile.TemporaryDirectory(prefix='incise-prepared-hermes-') as tmp:
            directory=Path(tmp);package=directory/'plugin'
            shutil.copytree(ROOT/'plugins/hermes',package,ignore=shutil.ignore_patterns('__pycache__'))
            build_plugin(package)
            spec=importlib.util.spec_from_file_location('prepared_candidate_tests',package/'test_plugin.py')
            tests=importlib.util.module_from_spec(spec);spec.loader.exec_module(tests)
            plugin=tests.plugin
            path=directory/'table.md';shutil.copyfile(ROOT/'corpus/tables/aligned.md',path)
            adapter=plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',
                standard_tools=['table_edit','md_tables','table_get'],serialize_write=plugin._serialize_write,
                tool_error=plugin.tool_error,tool_result=plugin.tool_result)
            kw=dict(session_id='guard',task_id='task',turn_id='turn',model='sensenova-loop-9b-q8')
            with patch.dict(os.environ,{'INCISE_BIN':str(ROOT/'target/release/incise'),'INCISE_MODEL_FAMILY':''}):
                def prepare(prompt):
                    adapter.pre_llm_call(user_message=f'Tables in `{path}`:\n\n'+prompt,**kw)
                    adapter.llm_request(request={'tools':[{'type':'function','function':{'name':'terminal','parameters':{}}}],
                        'messages':[{'role':'system','content':'Operator'}]},**kw)
                    return adapter._states[adapter._key('guard','task')]
                def block(name,args=None):
                    return adapter.pre_tool_call(name,args=args or {'path':str(path)},session_id='guard',task_id='task')
                state=prepare('Remove the gadget row from the Components table.')
                self.assertEqual(state.spec.schema['name'],'table_delete_row_target')
                for name in ['table_edit','list_edit','patch']:
                    self.assertIn('table_delete_row_target',block(name)['message'])
                self.assertIsNone(block('table_delete_row_target',{}))
                # The real prepared executor changes the fixture and retires its binding.
                result=adapter.execute(state.spec.schema['name'],{},session_id='guard',task_id='task')
                value=json.loads(result) if isinstance(result,str) else result
                self.assertTrue(value['changed'])
                self.assertIn('already',block('table_edit')['message'])
                self.assertIn('already',block('patch')['message'])
                final=path.read_bytes()
                state=prepare('List every component in the Components table with its status and owner.')
                self.assertFalse(state.spec.write)
                for name in ['table_edit','patch']:
                    self.assertIn('read-only',block(name)['message'])
                    self.assertIn('table_query',block(name)['message'])
                self.assertEqual(path.read_bytes(),final)


if __name__=='__main__':unittest.main()
