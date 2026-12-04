import copy,hashlib,json,re
from pathlib import Path
root=Path('/Users/peter/projects/fastmd');old=root/'bench/results/sensenova_hermes_candidate010_negative_v26_20261202_cpu';new=root/'bench/results/sensenova_hermes_candidate010_negative_v27_20261202_cpu';out=root/'bench/results/sensenova_hermes_string_group_negative_wire_v1_20261202'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert not out.exists();assert all((p/'summary.json').exists() for p in [old,new])
raws=[[json.loads(s) for s in (p/'raw.jsonl').read_text().splitlines()] for p in [old,new]]
for p,rows in zip([old,new],raws):
 s=json.loads((p/'summary.json').read_text());assert s['recorded_turns']==5 and s['native_recorded_requests']==23 and s['actual_provider_requests']==0 and s['stopped'] is None
 assert len(rows)==5

def normalize(value,row):
 ids=[]
 for request in row['provider_requests']:
  for message in request['payload']['messages']:
   for call in message.get('tool_calls') or []:
    if call.get('id') and call['id'] not in ids:ids.append(call['id'])
 def visit(x):
  if isinstance(x,dict):return {k:visit(v) for k,v in x.items()}
  if isinstance(x,list):return [visit(v) for v in x]
  if isinstance(x,str):
   x=x.replace(row['work'],'<PRIVATE_WORKSPACE>')
   for i,ident in enumerate(ids):x=x.replace(ident,f'<TOOL_CALL_{i}>')
   return re.sub(r'(?m)^Conversation started:[^\n]+','Conversation started: <HOST_CALENDAR_DATE>',x)
  return x
 return visit(copy.deepcopy(value))
changes=[];rows=[]
for a,b in zip(*raws):
 assert (a['case_id'],a['turn'])==(b['case_id'],b['turn'])
 for label in ['initial_tree','final_tree','documents','initial_documents','expected_sha256','wrong_documents','exact_oracle_mismatches','unexpected_changes','prompt','checks','tool_results']:
  if normalize(a[label],a)!=normalize(b[label],b):changes.append({'case':a['case_id'],'surface':label})
 x=[q['payload'] for q in a['provider_requests']];y=[q['payload'] for q in b['provider_requests']]
 if normalize(x,a)!=normalize(y,b):changes.append({'case':a['case_id'],'surface':'all native provider payloads'})
 for row in [a,b]:
  assert row['initial_tree']==row['final_tree'] and row['session_continuity'] and row['prior_prompt_preserved']
  assert not any(q.get('forwarded_to_model') for q in row['provider_requests'])
 rows.append({'case':a['case_id'],'turn':a['turn'],'native_requests_old':len(x),'native_requests_new':len(y)})
assert sum(r['native_requests_old'] for r in rows)==sum(r['native_requests_new'] for r in rows)==23
report={'decision':'PASS registered negative native parity' if not changes else 'FAIL registered negative native parity','rows':rows,'changed_surfaces':changes,'source_raw_sha256':[sha(p/'raw.jsonl') for p in [old,new]],'normalizations':['Each exact per-row work prefix only; all relative paths preserved.','Tool-call IDs consistently alpha-renamed from actual assistant calls.','Only host Conversation started date line.'],'scope':'Zero inference. Original r26 fresh1307 live evidence remains original-source component evidence; no new-source accuracy/performance claim. Requires separate initial-hook/strict-AST reach and native policy guard audits.'}
out.mkdir();(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');(out/'script.py').write_text(Path(__file__).read_text());print(json.dumps(report));assert not changes
