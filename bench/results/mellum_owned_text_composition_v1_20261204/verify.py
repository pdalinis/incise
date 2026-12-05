"""Compare real first-request payloads for all36tasks under old/fixed SDK permissions."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import datetime,hashlib,json,os,shutil,subprocess,threading,sys
sys.path.insert(0,'bench')
import mellum_kb_pi_v7 as controller
root=Path.cwd();out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=read('bench/mellum_pi_kb_independent7_v51_20261204_plan.json');cases=[]
for cohort,path in [('studio','bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json'),('original','bench/mellum_pi_kb_regression_v45_original_20261204_plan.json'),('kitchen','bench/mellum_pi_kb_independent7_v51_20261204_plan.json')]:
    selected=read(path);lookup={c['id']:c for c in read(selected['cases'])['cases']}
    cases.extend([{**lookup[task],'id':cohort+'--'+task} for task in selected['tasks']])
assert len(cases)==100
private=Path('/private/tmp/incise-mellum-owned-text-candidate-v1')
rootpins=read('bench/mellum_pi_kb_diagnostic_v57_recovery_20261204_plan.json')['source_union_sha256']
privatepins=read('bench/results/mellum_owned_text_protocol_v1_20261204/private-prototype-verification-v2.json')['private_source_sha256']
assert all(sha(p)==h for p,h in rootpins.items()) and all(sha(private/p)==h for p,h in privatepins.items())
installation=read('bench/results/mellum_paired_package_preflight_v15_20261204/pi-package-proof.json')
work=Path('/private/tmp/incise-mellum-owned-composition-v1');assert not work.exists();work.mkdir()
(work/'extension').mkdir();shutil.copyfile(Path(installation['installed_package'])/'package.json',work/'package.json')
entries={}
for variant,source in [('root',root/'plugins/pi/extension/index.ts'),('private',private/'plugins/pi/extension/index.ts')]:
    entry=work/'extension'/(variant+'.ts');entry.write_text('import incise from '+json.dumps(str(source))+';\n'
        +'import readGuard from '+json.dumps(str(root/'bench/sensenova_read_guard.mjs'))+';\n'
        +'export default async function(pi) { await incise(pi); await readGuard(pi); }\n');entries[variant]=entry
wrapper=work/'incise';shutil.copyfile(root/plan['cli_observer'],wrapper);wrapper.chmod(0o755)
base=list(dict.fromkeys(controller.execution.base.host.ALL_TOOLS+['section_delete_target','table_add_row_target','table_delete_row_target',
    'table_update_cell_target','read','edit','write','list_readback_target','condition_result_target','approval_request_target',
    'section_clarification_target','list_inspection_target','frontmatter_set']))
actions=[o.replace('-','_') for o in ('table-add-row','table-update-cell','table-delete-row','table-realign','list-add-item',
    'list-remove-item','list-set-checked','section-append','section-replace-body','section-insert','section-delete',
    'section-rename','section-set-level','frontmatter-set','frontmatter-delete')]
state={};packets=[]
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));packets.append({'task_id':state['task'],'variant':state['variant'],'payload':payload})
        envelope={'id':'scripted-registry-replay','object':'chat.completion.chunk','created':0,'model':plan['model_definition']['id'],
            'choices':[{'index':0,'delta':{'role':'assistant','content':'Scripted first-payload observation only;no accuracy claim.'},'finish_reason':'stop'}]}
        body=('data: '+json.dumps(envelope)+'\n\ndata: [DONE]\n\n').encode();self.send_response(200);self.send_header('Content-Type','text/event-stream')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start();comparisons=[]
try:
    for case in cases:
        project=work/case['id'];file=project/case['fixture'];file.parent.mkdir(parents=True)
        before=(root/case['fixture']).read_bytes();firsts={}
        for variant in ['root','private']:
            assert all(sha(p)==h for p,h in rootpins.items()) and all(sha(private/p)==h for p,h in privatepins.items())
            tools=list(dict.fromkeys(base+actions));entry=entries[variant]
            shutil.copyfile(root/case['fixture'],file);state.update(task=case['id'],variant=variant);start=len(packets)
            env={**os.environ,'INCISE_BIN':str(wrapper),'INCISE_PROFILE':plan['profile'],'MELLUM_REAL_INCISE':plan['binary'],
                'MELLUM_CLI_TRACE':str(out/(case['id']+'-'+variant+'-cli.jsonl')),'MELLUM_BINARY_SHA256':plan['binary_sha256'],
                'MELLUM_ALLOWED_FILE':str(file),'SENSENOVA_ALLOWED_READ':str(file)};env.pop('INCISE_MODEL_FAMILY',None)
            request={'mode':'run','cwd':str(project),'agentDir':str(project/'.agent'),'extension':str(entry),'piSdk':installation['installed_sdk'],
                'endpoint':f'http://127.0.0.1:{server.server_port}/v1','model':plan['model_definition'],'thinkingLevel':'off','tools':tools,
                'seed':10,'maxTurns':10,'prompt':f"In `{case['fixture']}`: {case['instruction']}",'recordActiveTools':True,'recordProviderRequests':True,'recordProviderPayloads':True}
            run=subprocess.run(['node',str(root/plan['worker'])],input=json.dumps(request),capture_output=True,text=True,env=env,timeout=120)
            (out/(case['id']+'-'+variant+'-stdout.log')).write_text(run.stdout);(out/(case['id']+'-'+variant+'-stderr.log')).write_text(run.stderr)
            assert run.returncode==0 and len(packets)==start+1,(case['id'],variant,run.stderr)
            assert file.read_bytes()==before
            firsts[variant]=packets[-1]['payload']
        left,right=firsts['root'],firsts['private']
        fields={k:(left.get(k)==right.get(k)) for k in set(left)|set(right)}
        comparisons.append({'task_id':case['id'],'all_payload_fields_equal':all(fields.values()),'field_equality':fields,
            'root_tools':[t['function']['name'] for t in left.get('tools',[])],
            'private_tools':[t['function']['name'] for t in right.get('tools',[])],
            'root_payload_sha256':hashlib.sha256(json.dumps(left,sort_keys=True).encode()).hexdigest(),
            'private_payload_sha256':hashlib.sha256(json.dumps(right,sort_keys=True).encode()).hexdigest()})
        print(case['id'],'equal',comparisons[-1]['all_payload_fields_equal'],flush=True)
finally:server.shutdown();server.server_close()
(out/'payloads.json').write_text(json.dumps(packets,indent=2)+'\n')
changed=[r['task_id'] for r in comparisons if not r['all_payload_fields_equal']]
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'All100 existing Pi workflows x2source versions,actual installed SDK scripted first payloads only;zero model calls/no file changes. Exact initial composition comparison only,not later-turn equivalence,accuracy retention or qualification.','cases':len(comparisons),'sdk_sessions':len(packets),'changed_cases':changed,'comparisons':comparisons,'actual_model_calls':0,'private_root':str(work),'candidate_gate':False,'producer_sha256':sha(__file__)}
assert len(comparisons)==100 and len(packets)==200
assert sorted(changed)==sorted(read(out/'declaration.json')['expected_changed_cases']),changed
assert all(sha(p)==h for p,h in rootpins.items()) and all(sha(private/p)==h for p,h in privatepins.items())
with (out/'verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'cases':100,'sdk_sessions':200,'changed_cases':changed,'actual_model_calls':0,'candidate_gate':False}))
