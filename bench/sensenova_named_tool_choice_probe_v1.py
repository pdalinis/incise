"""Bounded protocol-only tool-choice probe; never executes returned tool calls."""
import argparse,datetime,hashlib,json,time,urllib.request,urllib.error,subprocess
from pathlib import Path

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def parse(body,stream):
 if not stream:
  v=json.loads(body);c=v['choices'][0];return c.get('message',{}),c.get('finish_reason')
 message={'content':'','tool_calls':[]};calls={};finish=None
 for line in body.splitlines():
  if not line.startswith('data: ') or line=='data: [DONE]':continue
  v=json.loads(line[6:])
  for c in v.get('choices',[]):
   finish=c.get('finish_reason') or finish;d=c.get('delta',{});message['content']+=d.get('content') or ''
   for t in d.get('tool_calls',[]):
    target=calls.setdefault(t.get('index',0),{'function':{'name':'','arguments':''}})
    for k in ['name','arguments']:target['function'][k]+=t.get('function',{}).get(k) or ''
 message['tool_calls']=[calls[k] for k in sorted(calls)];return message,finish

def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--plan',required=True,type=Path);args=a.parse_args();plan=json.loads(args.plan.read_text());assert sha(__file__)==plan['runner_sha256'];out=Path(plan['output']);assert not out.exists(),'Never replace an existing run'
 def get(path):
  with urllib.request.urlopen(plan['endpoint']+path,timeout=5) as r:return json.load(r)
 props=get('/props');assert props['build_info']==plan['build'];assert all(not s['is_processing'] for s in get('/slots'));assert sha(plan['binary'])==plan['binary_sha256'];out.mkdir();(out/'plan.json').write_bytes(args.plan.read_bytes());(out/'props.json').write_text(json.dumps(props,indent=2)+'\n');rows=[];deadline=time.time()+plan['overall_timeout_s']
 for c in plan['cases']:
  assert time.time()<deadline,'Overall diagnostic time limit; no next request'
  prompt=f"Call {c['requested']} with no arguments. Do not call the other function."
  payload={**plan['sampling'],'model':plan['model'],'messages':[{'role':'system','content':'Use the supplied functions. Function arguments are empty objects. Do not explain your choice.'},{'role':'user','content':prompt}],'tools':plan['tools'],'tool_choice':c['tool_choice'],'stream':c['stream']}
  (out/(c['id']+'-request.json')).write_text(json.dumps(payload,indent=2)+'\n');raw=json.dumps(payload).encode();start=time.monotonic();error=None;status=None;body=''
  try:
   with urllib.request.urlopen(urllib.request.Request(plan['endpoint']+'/v1/chat/completions',data=raw,headers={'Content-Type':'application/json'}),timeout=min(plan['request_timeout_s'],deadline-time.time())) as r:status=r.status;body=r.read().decode()
  except urllib.error.HTTPError as e:status=e.code;body=e.read().decode();error=str(e)
  except Exception as e:error=f'{type(e).__name__}: {e}'
  (out/(c['id']+'-response.txt')).write_text(body);message={};finish=None
  if status==200:
   try:message,finish=parse(body,c['stream'])
   except Exception as e:error=f'parse error: {e}'
  calls=message.get('tool_calls') or [];names=[t.get('function',{}).get('name') for t in calls];args_ok=bool(calls)
  for t in calls:
   try:args_ok=args_ok and json.loads(t['function']['arguments'])=={}
   except Exception:args_ok=False
  expected=c['expected'];ok=status==200 and error is None and names==[expected] and args_ok and finish=='tool_calls'
  row={'case':c['id'],'requested_by_prompt':c['requested'],'tool_choice':c['tool_choice'],'stream':c['stream'],'expected':expected,'observed_names':names,'arguments_empty_objects':args_ok,'finish_reason':finish,'status':status,'error':error,'elapsed_s':round(time.monotonic()-start,3),'endpoint_satisfied':ok,'message':message,'response_sha256':sha(out/(c['id']+'-response.txt'))};rows.append(row)
  with (out/'raw.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
  print(json.dumps({k:row[k] for k in ['case','expected','observed_names','status','endpoint_satisfied','elapsed_s']}),flush=True)
 result={'observed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'build':props['build_info'],'plan_sha256':sha(args.plan),'runner_sha256':sha(__file__),'incise_checkout':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'cases':len(rows),'satisfied':sum(r['endpoint_satisfied'] for r in rows),'named_cases':sum(isinstance(r['tool_choice'],dict) for r in rows),'named_satisfied':sum(r['endpoint_satisfied'] for r in rows if isinstance(r['tool_choice'],dict)),'raw_sha256':sha(out/'raw.jsonl'),'scope':'Protocol-only diagnostic of current server/model/template. No Pi/Hermes host, file edits or execution of returned functions. Temperature0/128token diagnostic is not original T1/4096 release measurement. No model/CLI/plugin/host settings changed.'};(out/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
