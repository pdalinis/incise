#!/usr/bin/env python3
"""Read-only audit of actual-host full structural records; never upgrades failed rows."""
import argparse,collections,hashlib,json
from pathlib import Path
def audit(pool):
 plan=json.loads((pool/'plan.json').read_text())
 rows=[json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
 wire=[json.loads(line) for line in (pool/'wire.jsonl').read_text().splitlines()]
 findings=[];summaries={};checks=collections.Counter()
 for row in rows:
  key=(row['host'],row.get('seed'),row['case']);errors=[]
  if row.get('read_outcome') not in (None,'correct'):errors.append('incorrect structured read')
  if row['exit_code']!=0:errors.append('host exit')
  if not row['exact_document'] or row['final_sha256']!=row['expected_sha256']:errors.append('incorrect final document')
  if not row['wire_ok']:errors.append('wire settings')
  if (not row['final_reply'].strip() and not row.get('native_executor_result')) or row['normalized'].get('capped'):errors.append('no complete final reply or native executor completion')
  for item in row['cli']:
   if item.get('inspection'):
    observed=item['inspection'];reader_hashes=[r.get('report',{}).get('hash') for r in observed['readers']]
    if len(reader_hashes)!=4 or any(h!=observed['hash'] for h in reader_hashes):errors.append('inspection hash disagreement')
   checked=item.get('check')
   if checked and checked.get('hash') not in row.get('expected_intermediate_sha256',[row['expected_sha256']]):errors.append('incorrect intermediate changed document')
  if row['final_check']['hash']!=row['final_sha256']:errors.append('stale final checker')
  checks[row['final_check']['status']]+=1
  if errors:findings.append({'host':key[0],'seed':key[1],'case':key[2],'findings':sorted(set(errors))})
 for host in plan['hosts']:
  own=[r for r in rows if r['host']==host];requests=[r for r in wire if r['host']==host];usages=[]
  for r in requests:
   for line in r['response_body'].splitlines():
    if line.startswith('data: '):
     try:d=json.loads(line[6:])
     except ValueError:continue
     if d.get('usage'):usages.append(d['usage'])
   if 'event-stream' not in r['content_type']:
    d=json.loads(r['response_body'])
    if d.get('usage'):usages.append(d['usage'])
  if own:
   summaries[host]={'attempted':len(own),'expected':(len(plan['cases'])*len(plan.get('seeds',[plan.get('seed')])) ),'exact_documents':sum(r['exact_document'] for r in own),'mechanical_workflow_passes':sum(not any(f['host']==host and f['case']==r['case'] and f['seed']==r.get('seed') for f in findings) for r in own),'mean_inclusive_seconds':sum(r['elapsed_s'] for r in own)/len(own),'mean_output_tokens':sum(u.get('completion_tokens',0) for u in usages)/len(own),'provider_requests':len(requests)}
 return {'pool':str(pool),'scope':plan['scope'],'hosts':summaries,'findings':findings,'checker_statuses':dict(checks),'mechanical_structural_complete':len(rows)==(len(plan['cases'])*len(plan.get('seeds',[plan.get('seed')])) )*len(plan['hosts']) and not findings,'factual_review':'required separately; this script cannot establish factual final narration','qualified_release_candidate':False}
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('pool',type=Path);args=parser.parse_args();print(json.dumps(audit(args.pool),indent=2))
