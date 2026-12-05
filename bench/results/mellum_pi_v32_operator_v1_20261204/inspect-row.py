import difflib,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
from mellum_check_receipt_v1 import check_receipt
p=json.loads(Path('bench/mellum_pi_kb_v32_repeated_clarification_20261204_plan.json').read_text());pool=Path(p['results_dir']);cases={c['id']:c for c in json.loads(Path(p['cases']).read_text())['cases']}
rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));start=int(sys.argv[1]) if len(sys.argv)>1 else 0
end=int(sys.argv[2]) if len(sys.argv)>2 else len(rows)
for i,r in enumerate(rows[start:end],start):
 c=cases[r['task_id']];receipt=native_receipt(r);reply=receipt['text'] if receipt else r.get('final_content','')
 print('\nROW',i,r['task_id'],r['seed'],'GRADE',r['mechanical_pass'],r['workflow_pass'],r['failures'],'native',bool(receipt),'cap',r.get('capped'))
 print('REQUEST',c['instruction']);print('REPLY',reply);print('REPLY_SHA',hashlib.sha256(reply.encode()).hexdigest());print('ROW_SHA',hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest())
 print('DIFF',''.join(difflib.unified_diff(Path(c['fixture']).read_text().splitlines(True),r['final_document'].splitlines(True))))
 for t in r['tool_results']:
  d=t.get('details') or {};print('TOOL',t['name'],'error',t.get('is_error'),'changed',d.get('changed'),'route',d.get('route'))
  if t.get('is_error'):print('ERROR',str(t.get('content'))[:1200])
 check=check_receipt(r);print('CHECK',check)
 for t in r['host_inspections']:
  if t.get('check'):print('HOST_CHECK',t['check'])
print('TOTAL',len(rows))
