"""Run the existing adapter suite against a private candidate plus new contracts.

The existing registration assertion expects only llm_request. Its private copy
must instead require both narrowing and the new tool_execution middleware.
Installed/source plugins and all other existing assertions are untouched.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
from sensenova_hermes_family_v1 import build_plugin

ROOT=Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix='incise-hermes-family-regression-') as directory:
        package=Path(directory)/'plugin'
        shutil.copytree(ROOT/'plugins/hermes',package,ignore=shutil.ignore_patterns('__pycache__'))
        build_plugin(package)
        file=package/'test_plugin.py';source=file.read_text()
        old='set(ctx.middleware) == {"llm_request"}'
        assert source.count(old)==1
        file.write_text(source.replace(old,'set(ctx.middleware) == {"llm_request", "tool_execution"}'))
        os.environ['INCISE_BIN']=str(ROOT/'target/release/incise')
        spec=importlib.util.spec_from_file_location('incise_candidate_tests',file)
        tests=importlib.util.module_from_spec(spec);spec.loader.exec_module(tests);tests.ROOT=str(ROOT)
        plugin=tests.load()
        adapter=plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',standard_tools=['table_edit'],
            serialize_write=plugin._serialize_write,tool_error=plugin.tool_error,tool_result=plugin.tool_result)
        state=plugin.safe_routed.RoutedState('turn',None,sense_nova=True);state.ordinary_coding=True
        adapter._states[('session','task')]=state
        original_invoke,original_read=plugin.runner.invoke,plugin.safety.check_read
        calls=[];dispatch=[]
        report={'schema_version':1,'hash':'same','status':'warning','findings':[{'repair_class':'manual'}]}
        def invoke(args):
            calls.append(args);return 0,report,''
        value={'description':'Applied.','path':'a.md','hash':'same','changed':True}
        def next_call(args):
            dispatch.append(args);return json.dumps(value)
        def run(**kwargs):
            return adapter.tool_execution(tool_name='table_edit',args={},next_call=next_call,
                session_id=kwargs.get('session_id','session'),task_id='task')
        try:
            plugin.runner.invoke=invoke;plugin.safety.check_read=lambda _:None
            checked=json.loads(run())
            tests.check('candidate executes the write exactly once and invokes only the read-only checker',
                dispatch==[{}] and calls==[['check','a.md']])
            tests.check('candidate binds the report hash and retains manual findings',
                checked['verification']['verified'] and checked['verification']['report']==report)
            calls.clear();dispatch.clear();run(session_id='other')
            tests.check('candidate cannot borrow another session verification state',not calls and dispatch==[{}])
            for field in ['sense_nova','ordinary_coding']:
                setattr(state,field,False);calls.clear();run()
                tests.check('candidate leaves '+field+' opt-out results unchanged',not calls)
                setattr(state,field,True)
            report={**report,'hash':'external-change'}
            checked=json.loads(run())
            tests.check('candidate preserves successful edit but rejects stale checker claim',
                checked['description']=='Applied.' and not checked['verification']['verified'])
        finally:
            plugin.runner.invoke=original_invoke;plugin.safety.check_read=original_read
        return tests.main()


if __name__=='__main__':raise SystemExit(main())
