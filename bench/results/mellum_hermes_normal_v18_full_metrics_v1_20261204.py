"""Descriptive metrics for the complete full development cohort, including retries."""
import hashlib,json,math,statistics
from pathlib import Path
plan_path=Path('bench/mellum_hermes_normal_v18_full_20261204_plan.json');plan=json.loads(plan_path.read_text());pool=Path(plan['results']['live']);raw=pool/'raw.jsonl';rows=list(map(json.loads,raw.read_text().splitlines()));cases={c['id']:c for c in plan['cases']};reviews=json.loads((pool/'manual-reply-reviews.json').read_text());assert len(rows)==len(reviews)==72
verification=json.loads((pool/'verification.json').read_text());assert verification['n']==verification['pass']==72 and verification['candidate_gate']
entries=[]
for row in rows:
 usages=[];timings=[]
 for q in row['provider_requests']:
  response=q['response'];assert response['status']==200
  usage=timing=None
  if response['content_type'].startswith('application/json'):
   event=json.loads(response['body']);usage=event.get('usage');timing=event.get('timings')
  for line in response['body'].splitlines():
   if line.startswith('data: ') and line!='data: [DONE]':
    event=json.loads(line[6:]);usage=event.get('usage') or usage;timing=event.get('timings') or timing
  assert usage and timing and usage['completion_tokens']==timing['predicted_n']
  usages.append(usage);timings.append(timing)
 step=cases[row['case_id']]['turns'][row['turn']-1]
 entries.append({'case_id':row['case_id'],'turn':row['turn'],'seed':row['seed'],'requested_mutations':len(step['operations']),'elapsed_s':row['elapsed_s'],'requests':len(usages),'completion_tokens':sum(u['completion_tokens'] for u in usages),'prompt_tokens_including_cache':sum(u['prompt_tokens'] for u in usages),'timings':timings})
def group(selected):
 if not selected:return None
 duration=[r['elapsed_s'] for r in selected];tokens=sum(r['completion_tokens'] for r in selected);mutations=sum(r['requested_mutations'] for r in selected);decode=[t for r in selected for t in r['timings'] if t['predicted_n']>1 and t['predicted_ms']>0]
 return {'workflow_turns':len(selected),'requested_atomic_mutations':mutations,'actual_provider_requests_including_retries_and_auxiliary':sum(r['requests'] for r in selected),'completion_tokens':tokens,'mean_completion_tokens_per_workflow_turn':tokens/len(selected),'completion_tokens_per_requested_mutation':tokens/mutations if mutations else None,'mean_host_seconds':statistics.mean(duration),'median_host_seconds':statistics.median(duration),'nearest_rank_p95_host_seconds':sorted(duration)[math.ceil(.95*len(duration))-1],'median_server_decode_tokens_per_second':statistics.median(t['predicted_per_second'] for t in decode),'weighted_server_decode_tokens_per_second':1000*sum(t['predicted_n']-1 for t in decode)/sum(t['predicted_ms'] for t in decode)}
queries=[q for r in rows for q in r['provider_requests']];drift=[]
for r in rows:
 for q in r['provider_requests']:
  bad=[k for k,v in {**plan['sampling'],'model':plan['model'],'seed':r['seed'],'max_tokens':plan['max_tokens'],'parallel_tool_calls':False}.items() if q['payload'].get(k)!=v]
  if bad:drift.append({'case_id':r['case_id'],'turn':r['turn'],'request_index':q['index'],'mismatched_fields':bad})
report={'scope':'Descriptive actual installed-Hermes metrics for complete v18 full development cohort, all72 turns and all retries/auxiliary calls. Development regression passed72/72; independent model qualification remains required. Not a release qualification or causal comparison with Pi/Gemma.','candidate_gate':False,'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'sampler_verified_on_every_call':not drift,'wire_deviations':drift,'all_attempted':group(entries),'editing_attempts':group([r for r in entries if r['requested_mutations']]),'read_policy_attempts':group([r for r in entries if not r['requested_mutations']]),'fresh_turns':group([r for r in entries if r['turn']==1]),'resumed_turns':group([r for r in entries if r['turn']>1]),'limitations':['72/72 strict development workflow passes and exact final documents. Every recorded provider call, including refused tool attempts and retries, remains in denominators. Requested atomic mutations are user intent, not actual tool calls.','Wire sampler/cap deviations are checked for every recorded provider call. Accurate terse final replies satisfy the existing factual gate but do not establish detailed completion narration.','Descriptive latency includes CLI startup, prompt processing, tool work, caching and generation. No controlled cross-host/model comparison.','Decode rate uses predicted_n minus one over predicted_ms; server first token has no preceding decode interval.']}
output=Path('bench/results/mellum_hermes_normal_v18_full_metrics_v1_20261204.json')
with output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps(report,indent=2))
