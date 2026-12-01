"""CPU-only proof of the actual Pi tool-result terminate facility; no model inference."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import threading

import ornith_full as host
import pi_composition as pi
import sensenova_pi_qualification as native

ROOT=Path(__file__).resolve().parents[1]


def main():
    plan=json.loads((ROOT/'bench/sensenova_loop_9b_q8_intent_s41_v3_20261130_plan.json').read_text())
    args,private=native.setup(plan);args.condition='forced-safe-routed'
    entry=private/'entry.ts'
    entry.write_text('''import incise from "./extension/index.ts";
export default async function(pi) {
 const register=pi.registerTool.bind(pi);
 const wrapped=new Proxy(pi,{get(target,key){
  if(key!=="registerTool") return Reflect.get(target,key);
  return (tool)=>register({...tool,async execute(...args){
   const result=await tool.execute(...args);
   return tool.name==="list_append_target" ? {...result,terminate:true} : result;
  }});
 }});
 await incise(wrapped);
}
''')
    task=host.load_tasks()['add-item-loose'];host.reset_sandbox(args.sandbox,task)
    file=Path(args.sandbox)/task['fixture'];before=file.read_bytes()
    os.environ['SENSENOVA_ALLOWED_READ']=str(file);os.environ['SENSENOVA_ALLOWED_FILE']=str(file)
    request=host.worker_request(args,task,plan['seed'],pi.prompt_for(task,before.decode()))
    class Provider(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            self.server.payloads.append(payload)
            assert len(self.server.payloads)==1,'Pi requested an extra model completion after tool termination'
            assert [t['function']['name'] for t in payload['tools']]==['list_append_target']
            event={'id':'native-stop-cpu','object':'chat.completion.chunk','created':0,'model':'sensenova-loop-9b-q8'}
            delta={'role':'assistant','tool_calls':[{'index':0,'id':'native-stop-call','type':'function','function':{'name':'list_append_target','arguments':'{}'}}]}
            chunks=[{**event,'choices':[{'index':0,'delta':delta,'finish_reason':None}]},{**event,'choices':[{'index':0,'delta':{},'finish_reason':'tool_calls'}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}]
            data=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode();self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    server=ThreadingHTTPServer(('127.0.0.1',0),Provider);server.payloads=[]
    threading.Thread(target=server.serve_forever,daemon=True).start();request['endpoint']=f'http://127.0.0.1:{server.server_port}/v1'
    try:response=host.call_worker(args,request)
    finally:server.shutdown();server.server_close()
    after=file.read_bytes();grade=host.grade_row(task,response,before.decode(),after.decode())
    assert not response.get('error') and grade[0]=='correct' and len(server.payloads)==1
    assert len(response['tool_results'])==1 and not response['tool_results'][0].get('is_error')
    assert not response['final_content'] and response['tool_results'][0]['content'].startswith('Applied: inserted "loose four"')
    result={'model_requests':0,'sdk_version':plan['pi_sdk_version'],'adapter_scope':'Private copied real extension, wrapping only successful list_append_target results with the supported terminate=true flag. No product source change, fake family or assistant answer.',
            'scripted_provider_requests':1,'real_incise_mutations':1,'grade':grade,'actual_user_result':response['tool_results'][0]['content'],
            'no_extra_assistant_generation':True,'no_assistant_text_synthesized':True,'response':response,'final_sha256':hashlib.sha256(after).hexdigest(),
            'scope':'Control-flow proof only. No model accuracy, release qualification or visual TUI claim.'}
    output=ROOT/'bench/results/sensenova_loop_9b_q8_native_stop_cpu_v1_20261130.json';assert not output.exists();output.write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k!='response'})


if __name__=='__main__':main()
