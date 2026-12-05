"""Display every reply and whole-document diff, with concise authentic checker summaries. Never grade or approve."""
from pathlib import Path
import difflib,hashlib,json,sys
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
from mellum_check_receipt_v1 import check_receipt
p=json.loads(Path('bench/mellum_pi_kb_v67_append_recovery_focus_20261204_plan.json').read_text());pool=Path(p['results_dir']);cases={c['id']:c for c in json.loads(Path(p['cases']).read_text())['cases']};rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));start=int(sys.argv[1]) if len(sys.argv)>1 else len(rows)-1;end=int(sys.argv[2]) if len(sys.argv)>2 else start+1
for i,r in enumerate(rows[start:end],start):
 c=cases[r['task_id']];native=native_receipt(r);reply=native['text'] if native else r.get('final_content','');before=Path(c['fixture']).read_text()
 print('ROW',i,r['task_id'],r['seed'],'GRADE',r['mechanical_pass'],r['workflow_pass'],r['failures'],'NATIVE',bool(native),'CAP',r.get('capped'))
 print('REQUEST',c['instruction']);print('FULL_REPLY',reply);print('WHOLE_DIFF',''.join(difflib.unified_diff(before.splitlines(True),r['final_document'].splitlines(True))) or '(unchanged)')
 print('TOOLS',[(t['name'],bool(t.get('is_error'))) for t in r['tool_results']])
 for t in r['tool_results']:
  if t.get('is_error'):print('FULL_ERROR',t['name'],t.get('content'))
 receipt=check_receipt(r)
 if receipt:
  print('ACTUAL_CHECK',json.dumps({'source':receipt['source'],'hash':receipt['hash'],'matches_final':receipt['hash']==r['final_sha256'],'status':receipt['status'],'findings':[{k:f.get(k) for k in ['code','severity','repair_class','address']} for f in receipt['findings']]}))
 else:print('ACTUAL_CHECK',None)
 print('ROW_SHA',hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'REPLY_SHA',hashlib.sha256(reply.encode()).hexdigest())
print('RECORDED',len(rows))
