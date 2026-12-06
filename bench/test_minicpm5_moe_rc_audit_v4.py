#!/usr/bin/env python3
"""Preserve preexisting malformed read fixtures without excusing writes or stale checks."""
import copy,importlib.util,json,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('audit',ROOT/'bench/minicpm5_moe_rc_aggregate_v4.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
def main():
 source=ROOT/'bench/results/minicpm5_moe_rc_full026_20261206_live_hermes'
 row=next(json.loads(l) for l in (source/'raw.jsonl').read_text().splitlines() if json.loads(l)['case']=='get-escaped-cell')
 plan=json.loads((source/'plan.json').read_text());plan['cases']=[row['case']];plan['seeds']=[row['seed']]
 wire=[json.loads(l) for l in (source/'wire.jsonl').read_text().splitlines() if (json.loads(l)['case'],json.loads(l)['seed'])==(row['case'],row['seed'])]
 with tempfile.TemporaryDirectory(prefix='incise-audit-negative-') as temp:
  pool=Path(temp);(pool/'plan.json').write_text(json.dumps(plan));(pool/'wire.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in wire))
  def audit(value):
   (pool/'raw.jsonl').write_text(json.dumps(value)+'\n');return module.audit([pool])
  good=audit(row);assert good['mechanical_pass'] and len(good['preexisting_findings_preserved_by_queries'])==1,good['findings']
  assert good['preexisting_findings_preserved_by_queries'][0]['report']['status']=='error'
  for mutation in ['changed','stale','write','incorrect-read']:
   value=copy.deepcopy(row)
   if mutation=='changed':value['changed']=True
   if mutation=='stale':value['final_check']['hash']='0'*64
   if mutation=='write':value['cli'].append({'argv':['table-update-cell']})
   if mutation=='incorrect-read':value['read_outcome']='wrong'
   bad=audit(value);assert not bad['mechanical_pass'],mutation
 print(json.dumps({'unchanged_query_preserves_original_error':True,'changed_stale_write_and_wrong_read_rejected':True,'scope':'Supplementary auditor correction only; original task outcomes and fixture bytes unchanged.'}))
if __name__=='__main__':main()
