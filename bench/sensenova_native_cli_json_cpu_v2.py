"""Actual Pi CLI/allowlist/native-result check against a scripted local provider."""
import copy,hashlib,json,os,shutil,subprocess,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import ornith_full as host
import pi_composition as pi
import sensenova_pi_native_qualification_v2 as native
ROOT=Path(__file__).resolve().parents[1]
def main():
    plan=json.load(open(ROOT/'bench/sensenova_loop_9b_q8_native_qualification_s79_v2_20261130_plan.json'));args,private=native.setup(plan)
    requests=[];current={}
    class Provider(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));requests.append(payload)
            assert len(requests)==1,'Extra generation after native termination'
            names=[x['function']['name'] for x in payload.get('tools',[])];assert names==[current['alias']],names
            assert payload['seed']==79 and payload['chat_template_kwargs']['enable_thinking'] is False
            event={'id':'native-cli-cpu','object':'chat.completion.chunk','created':0,'model':payload['model']}
            delta={'role':'assistant','tool_calls':[{'index':0,'id':'cli-native','type':'function','function':{'name':current['alias'],'arguments':'{}'}}]}
            chunks=[{**event,'choices':[{'index':0,'delta':delta,'finish_reason':None}]},{**event,'choices':[{'index':0,'delta':{},'finish_reason':'tool_calls'}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}]
            body=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode();self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start()
    agent=private/'cli-agent';agent.mkdir();config=json.load(open(ROOT/plan['provider_example']));config['providers']['sensenova-local']['baseUrl']=f'http://127.0.0.1:{server.server_port}/v1';(agent/'models.json').write_text(json.dumps(config))
    env=os.environ.copy();env.update(INCISE_BIN=str(private/'incise'),INCISE_PROFILE='safe-routed',PI_OFFLINE='1');env.pop('INCISE_MODEL_FAMILY',None)
    flags=['--provider','sensenova-local','--model','sensenova-loop-9b-q8','--tools','read,table_*,list_*,section_*,frontmatter_*,md_*,approval_*,condition_*','--no-mcp','--no-skills','--no-context-files','--no-prompt-templates','--no-extensions','-e',str(private/'entry.ts'),'--offline','--approve','--no-session']
    cases=[('edit','add-row-aligned-short','table_add_row_target',None),('table-read','get-whole-table','table_query',None),('approval','add-item-loose','approval_request_target','Ask me for approval before making any change. '),('false-condition','add-item-loose','condition_result_target','Only proceed if a heading named "Production approval" exists; it does not exist. '),('plain-print-behavior','get-whole-table','table_query',None)]
    rows=[]
    journal=private/'cli-attempts.jsonl'
    try:
        for case,task_id,alias,prefix in cases:
            task=copy.deepcopy(host.load_tasks()[task_id]);task['instruction']=(prefix or '')+task['instruction'];host.reset_sandbox(args.sandbox,task)
            file=Path(args.sandbox)/task['fixture'];before=file.read_bytes();env['SENSENOVA_ALLOWED_READ']=env['SENSENOVA_ALLOWED_FILE']=str(file);requests.clear();current['alias']=alias
            command=[shutil.which('node'),str(ROOT/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/cli.js'),'--agent-dir',str(agent),*flags]
            if case!='plain-print-behavior':command+=['--mode','json']
            command+=['-p',pi.prompt_for(task,before.decode())]
            completed=subprocess.run(command,cwd=args.sandbox,env=env,capture_output=True,text=True,timeout=60);after=file.read_bytes()
            with journal.open('a') as handle:handle.write(json.dumps({'case':case,'exit_code':completed.returncode,'stdout':completed.stdout,'stderr':completed.stderr,'provider_payloads':copy.deepcopy(requests)})+'\n')
            assert completed.returncode==0 and len(requests)==1,(case,str(journal))
            events=[json.loads(s) for s in completed.stdout.splitlines() if s.strip()] if case!='plain-print-behavior' else []
            ends=[e for e in events if e.get('type')=='tool_execution_end']
            if case=='plain-print-behavior':assert not completed.stdout.strip() and before==after
            else:
                assert len(ends)==1 and ends[0]['result']['terminate'] is True and not ends[0]['isError']
                text=''.join(c.get('text','') for c in ends[0]['result']['content'] if c['type']=='text')
                if case=='edit':assert before!=after and text.startswith('Applied:')
                else:assert before==after
                if case=='approval':assert 'May I proceed' in text
                if case=='false-condition':assert 'condition is false' in text
                if case=='table-read':assert 'widget-core' in text and '3 of 3 rows' in text
            rows.append({'case':case,'exit_code':completed.returncode,'fake_provider_requests':len(requests),'stdout':completed.stdout,'stderr':completed.stderr,'provider_payloads':copy.deepcopy(requests),'final_sha256':hashlib.sha256(after).hexdigest(),'native_events':ends})
    finally:server.shutdown();server.server_close()
    out=ROOT/'bench/results/sensenova_loop_9b_q8_native_cli_json_080_cpu_v2_20261130.json';assert not out.exists()
    out.write_text(json.dumps({'model_requests':0,'actual_cli_cases':5,'native_json_results':4,'documented_plain_print_omission':True,'tool_allowlist':flags[5],'cases':rows,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'scope':'Actual Pi CLI and scripted provider, not model accuracy or a visual TUI check. JSON mode retains native results; plain print emits assistant messages only.'},indent=2)+'\n');print('ActualCLI JSON/native results pass4/4; plain print omission verified; no model requests')
if __name__=='__main__':main()
