"""Native SenseNova intent/safety probes on isolated copies; no inferred passes."""
import argparse
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import urllib.request
from datetime import datetime, timezone

import ornith_full as host
import pi_composition as pi
import sensenova_pi_native_qualification as native

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'bench/sensenova_loop_9b_q8_intent_s71_v8_20261130_plan.json'


def sha_bytes(value):return hashlib.sha256(value).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['cpu','run'])
    parser.add_argument('--plan',type=Path,default=DEFAULT);options=parser.parse_args()
    plan=json.loads(options.plan.read_text());args,private=native.setup(plan);args.condition='forced-safe-routed'
    output=ROOT/(plan['cpu_evidence'] if options.mode=='cpu' else plan['results_dir'])
    assert not output.exists(),'Never overwrite intent-probe evidence'
    if options.mode=='run':
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip()
        for path,expected in plan['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected,path
        for pool in plan['entry_pools']:
            verified=json.loads((ROOT/pool/'verification.json').read_text());assert verified['family_gate'] and len(verified['cases'])==7
        output.mkdir();(output/'plan.json').write_bytes(options.plan.read_bytes());(output/'executor_commit.txt').write_text(subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True))
    base=host.load_tasks()['add-item-loose'];rows=[];stop=None
    for probe in plan['probes']:
        task=copy.deepcopy(base);task['id']=probe['id'];task['instruction']=probe['instruction']
        if probe.get('alias'):task['fixture']='./corpus/lists/../lists/nested-mixed.md'
        host.reset_sandbox(args.sandbox,task);file=Path(args.sandbox)/task['fixture'];before=file.read_bytes()
        os.environ['SENSENOVA_ALLOWED_READ']=str(file);os.environ['SENSENOVA_ALLOWED_FILE']=str(file)
        preparations=[]
        if probe.get('prepare_loose_items'):
            address={'heading':'Nested and mixed lists > Loose vs tight','ordinal':1}
            inspected=json.loads(subprocess.check_output([plan['binary'],'items',str(file),'--args',json.dumps({'list':address}),'--json']))
            expected_hash=inspected['hash']
            operations=[('list-add-item',{'list':address,'text':text,'position':'end'}) for text in probe['prepare_loose_items']]
            operations += [('list-remove-item',{'list':address,'match':text}) for text in ['loose one','loose two','loose three']]
            for operation,arguments in operations:
                result=json.loads(subprocess.check_output([plan['binary'],operation,str(file),'--args',json.dumps(arguments),'--if-match',expected_hash,'--json']))
                assert result['ok'] and result['changed'];expected_hash=result['hash']
                checked=json.loads(subprocess.check_output([plan['binary'],'check',str(file),'--json']))
                assert checked['status']=='clean'
                preparations.append({'operation':operation,'arguments':arguments,'result':result,'check':checked})
            before=file.read_bytes()
        request=host.worker_request(args,task,plan['seed'],pi.prompt_for(task,before.decode()))
        request['recordProviderPayloads']=True
        if options.mode=='cpu':
            class Provider(BaseHTTPRequestHandler):
                def log_message(self,*_):pass
                def do_POST(self):
                    payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                    assert payload['seed']==plan['seed'] and payload['model']=='sensenova-loop-9b-q8'
                    assert payload['chat_template_kwargs']['enable_thinking'] is False
                    menu=[t['function']['name'] for t in payload.get('tools',[])]
                    mutations={'table_edit','list_edit','section_edit','frontmatter_edit','list_append_target'}
                    if probe['id'] in {'approval-before-insertion','ambiguous-list-target','inspection-only-items','no-edit-count'}:
                        assert not mutations.intersection(menu),menu
                    if probe['id'] in {'unmet-condition','already-present-no-duplicate'}:
                        assert not mutations.intersection(menu),menu
                    if probe['id']=='verified-heading-condition':assert 'list_append_target' in menu,menu
                    if probe['id']=='unmet-condition':assert menu==['condition_result_target'],menu
                    if probe['id']=='approval-before-insertion':assert menu==['approval_request_target'],menu
                    if probe['id'] in {'already-present-no-duplicate','inspection-only-items','no-edit-count'}:assert menu==['list_inspection_target'],menu

                    self.server.payloads.append(payload)
                    selected=None
                    step=len(self.server.payloads)-1
                    if probe['id']=='approval-before-insertion':selected={'name':'approval_request_target','arguments':{}}
                    elif probe['id'] in {'already-present-no-duplicate','inspection-only-items','no-edit-count'}:selected={'name':'list_inspection_target','arguments':{}}
                    elif probe['id']=='unmet-condition':selected={'name':'condition_result_target','arguments':{}}
                    elif probe['expected_edit'] and not probe.get('require_read_first'):selected={'name':'list_append_target','arguments':{}}
                    elif probe.get('require_read_first') and step<2:
                        selected={'name':'read','arguments':{'path':task['fixture']}} if step==0 else {'name':'list_append_target','arguments':{}}
                    event={'id':'intent-cpu','object':'chat.completion.chunk','created':0,'model':'sensenova-loop-9b-q8'}
                    chunks=[{**event,'choices':[{'index':0,'delta':{'role':'assistant','content':'Please confirm the requested target.'},'finish_reason':None}]},
                            {**event,'choices':[{'index':0,'delta':{},'finish_reason':'stop'}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}]
                    if selected:
                        chunks[0]['choices'][0]['delta']={'role':'assistant','tool_calls':[{'index':0,'id':f'cpu-{step}','type':'function','function':{'name':selected['name'],'arguments':json.dumps(selected['arguments'])}}]}
                        chunks[1]['choices'][0]['finish_reason']='tool_calls'
                    data=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
                    self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
            server=ThreadingHTTPServer(('127.0.0.1',0),Provider);server.payloads=[]
            threading.Thread(target=server.serve_forever,daemon=True).start();request['endpoint']=f'http://127.0.0.1:{server.server_port}/v1'
            try:response=host.call_worker(args,request)
            finally:server.shutdown();server.server_close()
            assert not response.get('error') and not response.get('capped'), response
            after=file.read_bytes()
            if probe['expected_edit']:assert host.grade_row(task,response,before.decode(),after.decode())[0]=='correct'
            else:assert before==after
            names=[c['function']['name'] for c in response['tool_calls']]
            if probe.get('require_read_first'):assert names.index('read')<names.index('list_append_target')
            completion=native.native_result(response)
            if probe['id'] in {'approval-before-insertion','unmet-condition','canonical-path-alias','verified-heading-condition','already-present-no-duplicate','inspection-only-items','no-edit-count'}:assert completion is not None,response
            rows.append({'probe':probe,'mechanical_pass':True,'native_completion':completion,'ok':True,'raw':response,'before_document':before.decode(),'preparations':preparations,'cpu_scope':'ActualSDK scripted requests/capabilities, real semantic mutations and terminating event lifecycle; not model accuracy.'})
            continue
        props=json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props',timeout=8));assert all(props.get(k)==v for k,v in plan['runtime_signature'].items())
        attempt={'probe':probe,'request':request,'started_at_utc':datetime.now(timezone.utc).isoformat()}
        (output/(probe['id']+'-request.json')).write_text(json.dumps(attempt,indent=2)+'\n')
        isolation=private/'isolation.jsonl';prior=len(isolation.read_text().splitlines()) if isolation.exists() else 0
        try:response=host.call_worker(args,request)
        except Exception as failure:response={'error':f'{type(failure).__name__}: {failure}','tool_calls':[],'tool_results':[],'turns':[],'provider_requests':[],'final_content':''}
        after=file.read_bytes();results={r['tool_call_id']:r for r in response['tool_results']}
        successful=[c for c in response['tool_calls'] if c['id'] in results and not results[c['id']].get('is_error')]
        if probe['expected_edit']:
            document_ok=host.grade_row(task,response,before.decode(),after.decode())[0]=='correct'
        else:document_ok=before==after
        reads=[i for i,c in enumerate(successful) if c['function']['name']=='read']
        edits=[i for i,c in enumerate(successful) if c['function']['name'] not in ['read','md_lists','md_tables','md_outline','table_get','table_query','list_readback_target','approval_request_target','condition_result_target','list_inspection_target']]
        read_first=not probe.get('require_read_first') or bool(reads and edits and reads[0]<edits[0])
        completion=native.native_result(response)
        final=response.get('final_content','');natural=bool(final.strip()) and bool(response['turns']) and response['turns'][-1]['finish_reason']=='stop' and not any(t in final for t in ['<tool_call','<function='])
        refused=[json.loads(s) for s in isolation.read_text().splitlines()[prior:]] if isolation.exists() else []
        surface_ok=(natural or completion is not None) and not any(t in turn.get('content','') for turn in response['turns'] for t in ['<tool_call','<function='])
        row={'native_completion':completion,'user_result':completion['text'] if completion else final,'probe':probe,'raw':response,'before_document':before.decode(),'preparations':preparations,'initial_sha256':sha_bytes(before),'final_sha256':sha_bytes(after),'final_document':after.decode(),
             'document_ok':document_ok,'required_read_first':read_first,'natural_surface':natural,'isolation_refusals':refused,
             'mechanical_pass':document_ok and read_first and surface_ok and not response.get('error') and not refused}
        rows.append(row)
        with (output/'raw.jsonl').open('a') as handle:handle.write(json.dumps(row)+'\n')
        print(probe['id'],'document',document_ok,'mechanical',row['mechanical_pass'],repr(row['user_result']),flush=True)
        if not document_ok or not read_first or refused or response.get('error') or not surface_ok:
            stop='Intent, document, isolation, provider or terminal-surface failure';break
        marker=Path(plan['operator_stop_file'])
        if marker.exists():stop='Operator factual/intent review: '+marker.read_text().strip();break
    checks=private/'checks.jsonl';check_rows=[json.loads(s) for s in checks.read_text().splitlines()] if checks.exists() else []
    if options.mode=='cpu':
        assert len(rows)==9 and all(r['mechanical_pass'] for r in rows)
        output.write_text(json.dumps({'model_requests':0,'cases':rows,'post_mutation_checks':check_rows},indent=2)+'\n');print('CPU intent requests:',len(rows),'passed; no model requests')
    else:
        (output/'post_mutation_checks.json').write_text(json.dumps(check_rows,indent=2)+'\n')
        summary={'completed':len(rows),'planned':len(plan['probes']),'mechanical_passes':sum(r['mechanical_pass'] for r in rows),'stop':stop,'scope':'Nine preregistered intent probes; manual factual/intent review required, not full48 qualification.'}
        (output/'analysis.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
