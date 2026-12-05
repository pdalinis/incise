"""Compare restricted, corrected and default SDK tool registration without model calls."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import datetime,hashlib,json,os,shutil,subprocess,tempfile,threading,sys
sys.path.insert(0,'bench')
import mellum_kb_pi_v5 as controller
from mellum_check_receipt_v1 import check_receipt
root=Path.cwd();out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=read('bench/mellum_pi_kb_independent7_v51_20261204_plan.json')
case=next(c for c in read(plan['cases'])['cases'] if c['id']=='recipe-child')
installed=read('bench/results/mellum_paired_package_preflight_v15_20261204/pi-package-proof.json')
work=Path('/private/tmp/incise-mellum-child-registry-canary-v1');assert not work.exists();work.mkdir()
(work/'extension').mkdir();shutil.copyfile(Path(installed['installed_package'])/'package.json',work/'package.json')
entry=work/'extension/entry.ts'
entry.write_text('import incise from '+json.dumps(str(Path(installed['installed_package'])/'extension/index.ts'))+';\n'
    +'import readGuard from '+json.dumps(str(root/'bench/sensenova_read_guard.mjs'))+';\n'
    +'export default async function(pi) { await incise(pi); await readGuard(pi); }\n')
wrapper=work/'incise';shutil.copyfile(root/plan['cli_observer'],wrapper);wrapper.chmod(0o755)
tools=list(dict.fromkeys(controller.base.host.ALL_TOOLS+['section_delete_target','table_add_row_target',
    'table_delete_row_target','table_update_cell_target','read','edit','write','list_readback_target',
    'condition_result_target','approval_request_target','section_clarification_target','list_inspection_target','frontmatter_set']))
actions=[operation.replace('-','_') for operation in ('table-add-row','table-update-cell','table-delete-row','table-realign',
    'list-add-item','list-remove-item','list-set-checked','section-append','section-replace-body','section-insert',
    'section-delete','section-rename','section-set-level','frontmatter-set','frontmatter-delete')]
state={};requests=[]
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));index=state['requests'];state['requests']+=1
        names=[t['function']['name'] for t in payload.get('tools',[])];requests.append({'variant':state['variant'],'index':index,'payload':payload})
        if index==0 and 'section_insert' in names:
            args={'path':case['fixture'],'section':{'heading':'Kitchen notebook > Batch cooking > Lentil stew'},
                'position':'last-child','new_heading':'Storage','body':'Cool before freezing.'}
            message={'role':'assistant','content':None,'tool_calls':[{'index':0,'id':'scripted-insert','type':'function',
                'function':{'name':'section_insert','arguments':json.dumps(args)}}]};finish='tool_calls'
        else:
            message={'role':'assistant','content':'Scripted registry canary;not a model accuracy result.'};finish='stop'
        envelope={'id':'scripted-registry','object':'chat.completion.chunk','created':0,'model':plan['model_definition']['id'],
            'choices':[{'index':0,'delta':message,'finish_reason':finish}]}
        body=('data: '+json.dumps(envelope)+'\n\ndata: [DONE]\n\n').encode();self.send_response(200)
        self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start();results=[]
try:
    for variant,allowed in [('restricted',tools),('all-mellum-actions',list(dict.fromkeys(tools+actions))),('sdk-default',None)]:
        project=work/variant;file=project/case['fixture'];file.parent.mkdir(parents=True);shutil.copyfile(root/case['fixture'],file);before=file.read_bytes()
        state.update(variant=variant,requests=0)
        env={**os.environ,'INCISE_BIN':str(wrapper),'INCISE_PROFILE':plan['profile'],'MELLUM_REAL_INCISE':plan['binary'],
            'MELLUM_CLI_TRACE':str(out/(variant+'-cli.jsonl')),'MELLUM_BINARY_SHA256':plan['binary_sha256'],
            'MELLUM_ALLOWED_FILE':str(file),'SENSENOVA_ALLOWED_READ':str(file)}
        env.pop('INCISE_MODEL_FAMILY',None)
        request={'mode':'run','cwd':str(project),'agentDir':str(project/'.agent'),'extension':str(entry),'piSdk':installed['installed_sdk'],
            'endpoint':f'http://127.0.0.1:{server.server_port}/v1','model':plan['model_definition'],'thinkingLevel':'off',
            'seed':10,'maxTurns':10,'prompt':f"In `{case['fixture']}`: {case['instruction']}",
            'recordActiveTools':True,'recordProviderRequests':True,'recordProviderPayloads':True}
        if allowed is not None:request['tools']=allowed
        run=subprocess.run(['node',str(root/plan['worker'])],input=json.dumps(request),capture_output=True,text=True,env=env,timeout=120)
        (out/(variant+'-stdout.log')).write_text(run.stdout);(out/(variant+'-stderr.log')).write_text(run.stderr);assert run.returncode==0,run.stderr
        lines=[s for s in run.stdout.splitlines() if s.startswith('PI_BENCH_RESULT=')];assert len(lines)==1
        result=json.loads(lines[0].split('=',1)[1]);result.update(initial_sha256=hashlib.sha256(before).hexdigest(),final_sha256=sha(file),final_document=file.read_text())
        first=next(r['payload'] for r in requests if r['variant']==variant and r['index']==0);names=[t['function']['name'] for t in first.get('tools',[])]
        if variant=='restricted':
            assert 'section_insert' not in names and not any(n.endswith('_edit') for n in names)
            assert file.read_bytes()==before and not result['tool_calls']
        else:
            assert 'section_insert' in names and sha(file)==case['expected_sha256']
            assert len(result['tool_calls'])==1 and result['tool_calls'][0]['function']['name']=='section_insert'
            receipt=check_receipt(result);assert receipt and receipt['hash']==sha(file)
        (out/(variant+'-result.json')).write_text(json.dumps(result,indent=2)+'\n')
        results.append({'variant':variant,'active_tools':names,'whole_file_matches_requested_oracle':sha(file)==case['expected_sha256'],
            'unchanged':file.read_bytes()==before,'actual_final_hash':sha(file),'result_sha256':sha(out/(variant+'-result.json'))})
finally:server.shutdown();server.server_close()
(out/'requests.json').write_text(json.dumps(requests,indent=2)+'\n')
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Installed package/current SDK1.7 scripted-only registry comparison;zero actual model calls. Demonstrates benchmark restriction,not a model recovery or qualification result.',
    'actual_model_calls':0,'sdk':installed['installed_sdk'],'installed_package':installed['installed_package'],'case':case,
    'variants':results,'finding':'Restricted benchmark allowlist removes the section_insert fallback chosen by the actual plugin. Corrected action-tool permission and ordinary SDK default both expose the writer and execute exact requested child insertion with genuine final-hash checks.',
    'private_root':str(work),'source_freeze_still_matches':all(sha(p)==h for p,h in read('bench/results/mellum_independent7_qualification_freeze_v1_20261204.json')['source_union_sha256'].items()),
    'candidate_gate':False,'producer_sha256':sha(__file__),'next':'Keep restricted warm results labelled. Before any cold calls,redeclare corrected ordinary-tool composition and collect corrected warm control for any affected case;do not silently repin or call an impossible restricted test a normal-plugin failure.'}
assert report['source_freeze_still_matches']
with (out/'verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'variants':results,'actual_model_calls':0,'candidate_gate':False}))
