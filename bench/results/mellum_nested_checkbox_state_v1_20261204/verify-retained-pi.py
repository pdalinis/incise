"""Reaudit old source and compare actual-reader bindings without repinning old plans."""
from pathlib import Path
import datetime,hashlib,io,json,os,shutil,subprocess,sys,tarfile
root=Path.cwd();out=Path(__file__).resolve().parent;baseline='af237792'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
work=Path('/private/tmp/incise-mellum-retained-pi-source-v2');assert not work.exists();work.mkdir()
planpaths=[Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json'),Path('bench/mellum_pi_kb_regression_v45_original_20261204_plan.json')]
plans=[read(p) for p in planpaths];allowed={'plugins/pi/extension/mellum-table.ts','plugins/pi/test/mellum-table.test.ts','plugins/pi/extension/mellum-arguments.ts','plugins/pi/extension/mellum-workflow.ts','plugins/pi/test/mellum-arguments.test.ts','plugins/pi/test/mellum-workflow.test.ts','plugins/pi/extension/safe-routed.ts'}
requests=[];archive=set(str(p) for p in planpaths);changed={}
for path,d in zip(planpaths,plans):
 delta={p for p,h in d['source_sha256'].items() if sha(p)!=h};assert delta==allowed
 changed[str(path)]=sorted(delta);archive.update(d['source_sha256']);archive.add(d['cases'])
 cases={c['id']:c for c in read(d['cases'])['cases']}
 for seed in d['seeds']:
  for name in d['tasks']:
   c=cases[name];archive.add(c['fixture']);requests.append({'id':f'{path.stem}:{name}:s{seed}','prompt':c['instruction'],'fixture':str((root/c['fixture']).resolve())})
assert len(requests)==128
tracked=subprocess.check_output(['git','ls-tree','-r','--name-only',baseline],text=True).splitlines()
archive.update(p for p in tracked if p.startswith('bench/') and p.endswith('.py'))
packet=subprocess.check_output(['git','archive',baseline,'--',*sorted(archive)])
with tarfile.open(fileobj=io.BytesIO(packet)) as tar:tar.extractall(work,filter='data')
for d in plans:assert all(sha(work/p)==h for p,h in d['source_sha256'].items())
# The original plans remain exact bytes, including their old source hashes.
for p in planpaths:assert (work/p).read_bytes()==(root/p).read_bytes()
audits=[]
for path,d in zip(planpaths,plans):
 pool=Path(d['results_dir']);target=work/pool;target.mkdir(parents=True,exist_ok=True)
 rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
 for name in ['raw.jsonl','manual-reply-reviews.json']:shutil.copyfile(pool/name,target/name)
 for row in rows:
  trace=Path(row['cli_trace']);dest=work/trace;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/trace,dest)
 code='''import json,sys\nfrom pathlib import Path\nimport mellum_kb_audit_v5 as w\nimport mellum_kb_contract_audit_v1 as c\np=Path(sys.argv[1]).resolve();reviews=p.parents[1]/json.loads(p.read_text())["results_dir"]/"manual-reply-reviews.json"\na=w.audit(p,reviews);b=c.audit(p)\nassert a["candidate_gate"] and b["contract_gate"]\nprint(json.dumps({"workflow":a,"contract":b}))'''
 result=subprocess.run([sys.executable,'-c',code,str(work/path)],cwd=work,env={**os.environ,'PYTHONPATH':str(work/'bench'),'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True)
 (out/(path.stem+'-old-audit.stdout')).write_text(result.stdout);(out/(path.stem+'-old-audit.stderr')).write_text(result.stderr)
 assert result.returncode==0,result.stderr
 audited=json.loads(result.stdout);assert audited['workflow']['pass']==len(rows) and audited['contract']['n']==len(rows)
 audits.append({'plan':str(path),'n':len(rows),'pass':len(rows),'contract_gate':True,'source_inputs_verified':len(d['source_sha256']),'raw_sha256':sha(pool/'raw.jsonl'),'reviews_sha256':sha(pool/'manual-reply-reviews.json'),'audit_stdout_sha256':sha(out/(path.stem+'-old-audit.stdout'))})
requestpath=work/'old-requests.json';requestpath.write_text(json.dumps(requests))
cmd=['node','--experimental-strip-types',str(out/'compare-old-bindings.mjs'),str(work/'plugins/pi/extension/mellum-table.ts'),str(root/'plugins/pi/extension/mellum-table.ts'),str(root/'plugins/pi/extension/safe-routed.ts'),str(root/'target/debug/incise'),str(requestpath)]
result=subprocess.run(cmd,capture_output=True,text=True)
(out/'actual-reader-comparison.stderr').write_text(result.stderr);assert result.returncode==0,result.stderr
reader=json.loads(result.stdout);assert reader['n']==128 and reader['unchanged']
with (out/'actual-reader-comparison.json').open('x') as stream:json.dump(reader,stream,indent=2);stream.write('\n')
reach=read(out/'verification.json');assert reach['old_pi_actual_guard_calls_unchanged']==218 and reach['old_pi_request_new_bindings']==0
focused=read('bench/results/mellum_nested_state_focused_pair_v1_20261204.json');assert focused['candidate_gate'] and not focused['release_candidate_gate']
f=read('bench/results/mellum_nested_state_focus_freeze_v1_20261204.json');assert all(sha(p)==h for p,h in f['source_union_sha256'].items())
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Explicit no-effect bridge retaining prior Pi40 Studio72 and Pi45 original56 actual results for their fixed128requests only. These are old model calls,not128new calls or fresh qualification.','baseline_commit':baseline,'private_version_matched_root':str(work),'historical_plans_byte_identical':True,'old_source_audits':audits,'changed_pi_pins':changed,'actual_reader_requests_compared':128,'parsed_cell_bindings_compared':reader['bindingsCompared'],'actual_cli_reader_calls':reader['readerCalls'],'binding_hash_address_selector_value_noop_results_equal':True,'all_fixtures_unmodified':True,'source_delta_review':'Entry grammar and entryIdentity branches unchanged for allold128requests through16actualreader calls. New guard outputs identical across218actualoldtoolcalls;zero newguardintersections. New private nested-parent parser returns undefined on allold128requests. safe-routed delta selects that private binder only for complete newly owned requests;allotherliteralbindings use unchanged sharedbinder. Workflowdelta affects onlynewguardtrue,neverreachedbyoldcalls. All131remainingoldPi pins exact,including schemas/framing/policy/nativecompletion. Tests243Pi,typecheck,1413Hermes. NewprivateTSmodule/test separately pinned in current224union.','focused_new_branch_passes':{'pi':2,'hermes':2},'actual_old_pi_guard_calls_compared':218,'new_guard_intersections':0,'old_pi_nested_parser_bindings':0,'reach_verification_sha256':sha(out/'verification.json'),'current_source_union_verified':len(f['source_union_sha256']),'reader_receipts_sha256':sha(out/'actual-reader-comparison.json'),'comparison_js_sha256':sha(out/'compare-old-bindings.mjs'),'prior_protocol_sha256':sha(out/'retained-pi-protocol.json'),'remaining':'New sealed independent7 at final source;Hermes broad/original/new independent qualification or authorized preview afterdeadline;final packages/source bridge/docs/site/platformCI/publication. Pi46,Pi48andguard-onlyPi49remainfailed/exposed.','candidate_gate':True,'release_candidate_gate':False,'producer_sha256':sha(__file__)}
with (out/'retained-pi-verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'retained_old_actual_pi_workflows':128,'version_matched_audits':[a['pass'] for a in audits],'actual_reader_bindings':reader['bindingsCompared'],'actual_cli_reader_calls':reader['readerCalls'],'bridge_gate':True,'release_candidate_gate':False}))
