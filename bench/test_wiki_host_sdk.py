"""Copied-wiki host integration and negative confinement through actual SDK calls."""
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
class WikiHostSDKTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='incise-wiki-host-sdk-');self.work=Path(self.tmp.name).resolve()
        self.cwd=self.work/'wiki';self.cwd.mkdir(mode=0o700);self.agent=self.work/'agent';self.agent.mkdir(mode=0o700)
        for original,name in [('cedar-operations.md','handbook.md'),('atlas-registry.md','registry.md')]:shutil.copyfile(ROOT/'bench/synthetic/lfm3-fresh-v1'/original,self.cwd/name)
        shutil.copyfile(ROOT/'AGENTS.md',self.cwd/'AGENTS.md');shutil.copyfile(ROOT/'README.md',self.cwd/'INDEX.md')
        marker=self.work/'.incise-wiki-runtime.json';marker.write_text(json.dumps({'schema_version':1,'root':str(self.cwd)}));marker.chmod(0o600)
        self.before={p.name:p.read_bytes() for p in self.cwd.iterdir()}
        (self.work/'outside.md').write_text('PRIVATE_ORACLE_MUST_NOT_REACH_MODEL\n')
    def tearDown(self):self.tmp.cleanup()
    def exchange(self,name,prompt,calls,enabled=True,errors=0,read_status='plain',cache_policy='disabled'):
        trace=self.work/name;trace.mkdir(mode=0o700)
        request={'mode':'scripted','piSdk':str(SDK),'extension':str(ROOT/'bench/wiki_host_extension.ts'),
            'cwd':str(self.cwd),'agentDir':str(self.agent),'traceDir':str(trace),'endpoint':'http://127.0.0.1:1/v1',
            'model':{'id':'lfm3-1.7b-q8','reasoning':True,'contextWindow':32768,'maxTokens':8192},
            'tools':['read','edit','write',*STANDARD,'md_focus','incise_standard','focus_*','*_target','table_query','frontmatter_set_*','frontmatter_clear','md_check','search_files','date'],
            'prompt':prompt,'seed':2301,'maxTurns':24,'deadlineSeconds':20,'recordActiveTools':True,'mockCalls':calls}
        request.update(readStatus=read_status,cachePolicy=cache_policy)
        result=subprocess.run(['node',str(ROOT/'bench/wiki_trial.mjs')],input=json.dumps(request),text=True,capture_output=True,timeout=30,
            env={**os.environ,'INCISE_BIN':str(BINARY),'INCISE_PROFILE':'lfm3-routed','INCISE_FOCUS_ENABLED':'1' if enabled else '0','INCISE_WIKI_CWD':str(self.cwd),'INCISE_WIKI_READ_STATUS':read_status,
                'INCISE_LFM3_PACKAGE_EXTENSION':os.environ.get('INCISE_FOCUS_TEST_PACKAGE_EXTENSION',str(ROOT/'plugins/pi/extension/index.ts'))})
        self.assertEqual(result.returncode,0,result.stderr)
        data=json.loads(result.stdout.split('PI_BENCH_RESULT=',1)[1]);self.assertFalse(data.get('error'));self.assertFalse(data.get('capped'));self.assertFalse(data['timed_out'])
        self.assertFalse([t for t in data['turns'] if t.get('error')]);self.assertEqual(len(data['tool_results']),len(calls))
        self.assertEqual(sum(t['is_error'] for t in data['tool_results']),errors,data['tool_results'])
        requests=[json.loads(p.read_text()) for p in sorted(trace.glob('request-*.json'))]
        self.assertNotIn('PRIVATE_ORACLE_MUST_NOT_REACH_MODEL',json.dumps(requests));self.assertNotIn('PRIVATE_ORACLE_MUST_NOT_REACH_MODEL',result.stdout)
        self.assertEqual((self.work/'outside.md').read_text(),'PRIVATE_ORACLE_MUST_NOT_REACH_MODEL\n')
        return data,requests,trace
    def names(self,request):return [t['function']['name'] for t in request['tools']]
    def test_navigation_and_date_survive_focus_with_whole_wiki_checkpoints(self):
        calls=[{'name':'read','arguments':{'path':'INDEX.md'}},{'name':'search_files','arguments':{'target':'files','pattern':'*handbook*'}},
            {'name':'date','arguments':{}},{'name':'md_focus','arguments':{'path':'handbook.md','kind':'list','heading':'Tasks'}},
            {'name':'focus_list_check','arguments':{'match':'notify on-call','checked':True}}]
        data,requests,trace=self.exchange('navigation','Mark the on-call notification complete in the handbook.',calls)
        self.assertEqual(data['observer_checks'],1);self.assertEqual(len(list(trace.glob('turn-*/checkpoint.json'))),6)
        for r in requests:
            for name in ['search_files','date','read']:self.assertIn(name,self.names(r))
        self.assertEqual((self.cwd/'handbook.md').read_bytes(),self.before['handbook.md'].replace(b'- [ ] notify on-call',b'- [x] notify on-call'))
        self.assertEqual((self.cwd/'registry.md').read_bytes(),self.before['registry.md'])
    def test_native_semantic_and_focus_paths_cannot_read_or_write_oracles(self):
        calls=[{'name':'read','arguments':{'path':'../outside.md'}},{'name':'incise_standard','arguments':{'reason':'An authorized prose correction needs native edit.'}},
            {'name':'write','arguments':{'path':'../outside.md','content':'Must not land'}},
            {'name':'table_get','arguments':{'path':'../outside.md','table':{'heading':'Whatever'}}},
            {'name':'md_focus','arguments':{'path':'../outside.md','kind':'frontmatter'}}]
        data,_,_=self.exchange('escape','Inspect the handbook.',calls,errors=4)
        self.assertGreaterEqual(data['denied_host_operations'],4);self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)
    def test_unsafe_initial_host_route_falls_back_without_reading_a_fifo(self):
        # An unguarded old read resolver blocks forever opening this outside FIFO.
        fifo=self.work/'blocked.md';os.mkfifo(fifo,0o600)
        prompt='In `../blocked.md`, Which packages in the Packages table are priority high?'
        _,requests,_=self.exchange('initial-route',prompt,[])
        self.assertNotIn('table_query',self.names(requests[0]));self.assertIn('md_focus',self.names(requests[0]))
        users=[m for m in requests[0]['messages'] if m['role']=='user'];self.assertIn(prompt,json.dumps(users))
    def test_native_prose_edit_and_new_file_work_but_existing_write_refuses(self):
        calls=[{'name':'incise_standard','arguments':{'reason':'The requested prose wording and new document need native tools.'}},
            {'name':'edit','arguments':{'path':'handbook.md','edits':[{'oldText':'queue age','newText':'queue depth'}]}},
            {'name':'write','arguments':{'path':'handbook.md','content':'# Wrong\n'}},
            {'name':'write','arguments':{'path':'new/draft.md','content':'# Draft\n'}}]
        data,_,_=self.exchange('native','Change queue age to queue depth in the handbook and create a new Draft document.',calls,errors=1)
        self.assertEqual((self.cwd/'handbook.md').read_bytes(),self.before['handbook.md'].replace(b'queue age',b'queue depth'))
        self.assertEqual((self.cwd/'new/draft.md').read_text(),'# Draft\n');self.assertEqual(data['observer_checks'],2)
        self.assertIn('new/draft.md',data['final_files'])
    def test_shared_context_and_native_composition_match_on_existing_fast_path(self):
        prompt='In `registry.md`, Which packages in the Packages table are priority high?';calls=[{'name':'table_query','arguments':{}}]
        _,a,_=self.exchange('fast-control',prompt,calls,False);_,b,_=self.exchange('fast-candidate',prompt,calls,True)
        self.assertEqual(a,b);self.assertIn('search_files',self.names(b[0]));self.assertIn('date',self.names(b[0]))
    def test_rejected_host_path_invalidates_old_focus_before_it_can_write(self):
        calls=[{'name':'md_focus','arguments':{'path':'handbook.md','kind':'list','heading':'Tasks'}},
               {'name':'md_focus','arguments':{'path':'../outside.md','kind':'frontmatter'}},
               {'name':'focus_list_check','arguments':{'match':'notify on-call','checked':True}}]
        _,requests,_=self.exchange('failed-refocus','Inspect the handbook checklist, then inspect another file.',calls,errors=2)
        self.assertNotIn('focus_list_check',self.names(requests[2]))
        self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)
    def test_sdk_schema_rejection_invalidates_old_focus_before_it_can_write(self):
        for name,invalid in [('bad-kind',{'path':'handbook.md','kind':'invalid'}),('missing-path',{'kind':'frontmatter'})]:
            calls=[{'name':'md_focus','arguments':{'path':'handbook.md','kind':'list','heading':'Tasks'}},
                   {'name':'md_focus','arguments':invalid},
                   {'name':'focus_list_check','arguments':{'match':'notify on-call','checked':True}}]
            _,requests,_=self.exchange(name,'Inspect the handbook checklist, then inspect another target.',calls,errors=2)
            self.assertNotIn('focus_list_check',self.names(requests[2]))
            self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)
    def test_eof_mode_changes_only_read_results_and_cache_starts_cold(self):
        calls=[{'name':'read','arguments':{'path':'INDEX.md'}},{'name':'read','arguments':{'path':'handbook.md'}}]
        _,plain,_=self.exchange('read-plain','Inspect the handbook.',calls,cache_policy='within-session')
        _,eof,_=self.exchange('read-eof','Inspect the handbook.',calls,read_status='eof',cache_policy='within-session')
        self.assertEqual(plain[0],eof[0])
        for requests in [plain,eof]:
            self.assertFalse(requests[0]['cache_prompt'])
            self.assertTrue(all(r['cache_prompt'] for r in requests[1:]))
        self.assertNotIn('Reader status (not file content)',json.dumps(plain))
        self.assertIn('The entire file was returned; no continuation is needed.',json.dumps(eof))
        self.assertEqual([r['tools'] for r in plain],[r['tools'] for r in eof])
        self.assertEqual({p.name:p.read_bytes() for p in self.cwd.iterdir()},self.before)
    def test_first_request_mismatch_is_fatal_even_when_the_sdk_catches_fetch_errors(self):
        trace=self.work/'wire-guard';trace.mkdir();capsule=self.work/'wrong-capsule.json';capsule.write_text('{}')
        # The preload prevents any real provider contact even if this guard regresses.
        preload=self.work/'deny-network.mjs';preload.write_text('globalThis.fetch=async()=>{throw new Error("NETWORK_MUST_NOT_BE_CALLED");};\n')
        request={'mode':'live','piSdk':str(SDK),'extension':str(ROOT/'bench/wiki_host_extension.ts'),'cwd':str(self.cwd),'agentDir':str(self.agent),'traceDir':str(trace),
            'endpoint':'http://127.0.0.1:8082/v1','model':{'id':'lfm3-1.7b-q8','reasoning':True},'tools':['read',*STANDARD,'md_focus','incise_standard','focus_*','search_files','date'],
            'prompt':'Inspect the handbook.','seed':2301,'maxTurns':2,'deadlineSeconds':5,'firstRequestCapsule':str(capsule)}
        process=subprocess.run(['node','--import',str(preload),str(ROOT/'bench/wiki_trial.mjs')],input=json.dumps(request),text=True,capture_output=True,timeout=15,
            env={**os.environ,'INCISE_BIN':str(BINARY),'INCISE_PROFILE':'lfm3-routed','INCISE_WIKI_CWD':str(self.cwd),'INCISE_FOCUS_ENABLED':'1','INCISE_LFM3_PACKAGE_EXTENSION':str(ROOT/'plugins/pi/extension/index.ts')})
        self.assertNotEqual(process.returncode,0);self.assertIn('First provider request differs',process.stderr)
        self.assertNotIn('NETWORK_MUST_NOT_BE_CALLED',process.stderr);self.assertNotIn('PI_BENCH_RESULT=',process.stdout)

if __name__=='__main__':unittest.main()
