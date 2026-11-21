"""Actual SDK scripted exchanges for the focus prototype; no live provider."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parent.parent
SDK=ROOT/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js'
BINARY=ROOT/'target/debug/incise'
STANDARD=['table_edit','list_edit','section_edit','frontmatter_edit','table_get','md_tables','md_lists','md_outline']

@unittest.skipUnless(SDK.is_file() and BINARY.is_file() and shutil.which('node'),'built CLI and Pi SDK are required')
class FocusSDKTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='incise-focus-sdk-');self.work=Path(self.tmp.name).resolve()
        self.cwd=self.work/'wiki';self.cwd.mkdir();self.agent=self.work/'agent';self.agent.mkdir()
        for original,name in [('cedar-operations.md','handbook.md'),('atlas-registry.md','registry.md')]:
            shutil.copyfile(ROOT/'bench/synthetic/lfm3-fresh-v1'/original,self.cwd/name)
        self.before={p.name:p.read_bytes() for p in self.cwd.iterdir()}
    def tearDown(self):self.tmp.cleanup()
    def exchange(self,name,prompt,calls,enabled=True,rounds=None):
        trace=self.work/name;trace.mkdir()
        packaged=os.environ.get('INCISE_FOCUS_TEST_INTEGRATION')=='package'
        package=os.environ.get('INCISE_FOCUS_TEST_PACKAGE_EXTENSION',str(ROOT/'plugins/pi/extension/index.ts'))
        request={'piSdk':str(SDK),'extension':package if packaged else str(ROOT/'bench/lfm3_focus_extension.ts'),
            'cwd':str(self.cwd),'agentDir':str(self.agent),'traceDir':str(trace),'fixture':str(self.cwd/'handbook.md'),
            'endpoint':'http://127.0.0.1:1/v1','model':{'id':'lfm3-1.7b-q8','reasoning':True,'contextWindow':32768,'maxTokens':8192},
            'tools':['read','edit','write',*STANDARD,'md_focus','incise_standard','focus_*','*_target','table_query','frontmatter_set_*','frontmatter_clear','md_check'],
            'prompt':prompt,'seed':2301,'maxTurns':8,
            'recordActiveTools':True,'mockCalls':calls}
        if rounds is not None:request['rounds']=rounds
        result=subprocess.run(['node',str(ROOT/'bench/lfm3_read_gate_equivalence_trial.mjs')],input=json.dumps(request),text=True,capture_output=True,timeout=60,
            env={**os.environ,'INCISE_BIN':str(BINARY),'INCISE_PROFILE':'lfm3-routed','INCISE_FOCUS_ENABLED':'1' if enabled else '0',
                 'INCISE_LFM3_FOCUS':'1' if packaged and enabled else '0','INCISE_LFM3_PACKAGE_EXTENSION':package})
        (trace/'stdout.txt').write_text(result.stdout);(trace/'stderr.txt').write_text(result.stderr)
        self.assertEqual(result.returncode,0,result.stderr)
        data=json.loads(result.stdout.split('PI_BENCH_RESULT=',1)[1]);self.assertFalse(data.get('error'));self.assertFalse(data.get('capped'))
        self.assertFalse([t for t in data['turns'] if t.get('error')]);self.assertEqual(len(data['tool_results']),sum(len(r['mockCalls']) for r in rounds) if rounds else len(calls))
        self.assertFalse([t for t in data['tool_results'] if t['is_error']],data['tool_results'])
        requests=[json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json'))]
        return data,requests
    def names(self,request):return [t['function']['name'] for t in request['tools']]
    def test_file_free_request_can_complete_two_edits_on_two_files_with_flat_tools(self):
        calls=[{'name':'md_focus','arguments':{'path':'handbook.md','kind':'list','heading':'Tasks'}},
            {'name':'focus_list_check','arguments':{'match':'notify on-call','checked':True}},
            {'name':'md_focus','arguments':{'path':'registry.md','kind':'frontmatter'}},
            {'name':'focus_frontmatter_boolean','arguments':{'key':'draft','value':True}}]
        data,requests=self.exchange('multi','Check off the on-call notification in the handbook and mark the registry as a draft.',calls)
        self.assertEqual((self.cwd/'handbook.md').read_bytes(),self.before['handbook.md'].replace(b'- [ ] notify on-call',b'- [x] notify on-call'))
        self.assertEqual((self.cwd/'registry.md').read_bytes(),self.before['registry.md'].replace(b'draft: false',b'draft: true'))
        self.assertEqual(len(requests),5)
        for i,r in enumerate(requests):
            names=self.names(r);self.assertIn('md_focus',names);self.assertIn('read',names)
            self.assertNotIn('edit',names);self.assertNotIn('write',names)
            self.assertEqual(any(n.startswith('focus_') for n in names),i in (1,3))
        self.assertEqual(len(data['tool_calls']),4)
    def test_existing_host_resolved_fast_path_preserves_exact_provider_requests(self):
        prompt='In `registry.md`, Which packages in the Packages table are priority high?'
        calls=[{'name':'table_query','arguments':{}}]
        _,control=self.exchange('control',prompt,calls,False)
        _,candidate=self.exchange('candidate',prompt,calls,True)
        self.assertEqual(control,candidate)
        self.assertNotIn('md_focus',self.names(candidate[0]));self.assertIn('table_query',self.names(candidate[0]))
        self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)
    def test_explicit_standard_fallback_retains_semantic_tools_and_can_refocus(self):
        calls=[{'name':'incise_standard','arguments':{'reason':'A requested prose correction needs the native editor.'}},
            {'name':'md_focus','arguments':{'path':'registry.md','kind':'frontmatter'}},
            {'name':'focus_frontmatter_string','arguments':{'key':'maintainer','value':'Rowan'}}]
        _,requests=self.exchange('fallback','Update the registry maintainer, then make a prose correction if needed.',calls)
        self.assertIn('edit',self.names(requests[1]));self.assertIn('table_edit',self.names(requests[1]));self.assertIn('md_focus',self.names(requests[1]))
        self.assertNotIn('edit',self.names(requests[2]));self.assertIn('focus_frontmatter_string',self.names(requests[2]))
        self.assertEqual((self.cwd/'handbook.md').read_bytes(),self.before['handbook.md'])
        self.assertEqual((self.cwd/'registry.md').read_bytes(),self.before['registry.md'].replace(b'maintainer: Nia',b'maintainer: Rowan'))
    def test_new_request_abandons_focus_and_keeps_existing_fast_path_exclusive(self):
        rounds=[{'prompt':'Inspect the handbook checklist.','mockCalls':[{'name':'md_focus','arguments':{'path':'handbook.md','kind':'list','heading':'Tasks'}}]},
            {'prompt':'In `registry.md`, Which packages in the Packages table are priority high?','mockCalls':[{'name':'table_query','arguments':{}}]}]
        _,requests=self.exchange('lifecycle','unused',[],rounds=rounds)
        self.assertEqual(len(requests),4)
        self.assertEqual(self.names(requests[2]),['table_query']);self.assertEqual(self.names(requests[3]),['read'])
        self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)
    def test_explicit_checker_skill_keeps_its_original_exclusive_interface(self):
        package=Path(os.environ.get('INCISE_FOCUS_TEST_PACKAGE_EXTENSION',str(ROOT/'plugins/pi/extension/index.ts'))).parent.parent
        prompt=f'<skill name="incise-check" location="{package}/skills/incise-check/SKILL.md">\nCheck instructions.\n</skill>\n\nCheck registry.md.'
        calls=[{'name':'md_check','arguments':{'path':'registry.md'}}]
        _,control=self.exchange('checker-control',prompt,calls,False)
        _,candidate=self.exchange('checker-candidate',prompt,calls,True)
        self.assertEqual(control,candidate);self.assertEqual(self.names(candidate[0]),['md_check'])
        self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)

if __name__=='__main__':unittest.main()
