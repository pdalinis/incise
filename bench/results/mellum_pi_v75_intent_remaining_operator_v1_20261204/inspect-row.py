"""Display one pending isolated diagnostic row; never approve it."""
from pathlib import Path
import difflib,json,sys
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
from mellum_check_receipt_v1 import check_receipt
m=json.loads(Path('bench/mellum_pi_kb_diagnostic_v75_intent_remaining_20261204_plan.json').read_text())
for path in m['child_plans_sha256']:
    p=json.loads(Path(path).read_text());pool=Path(p['results_dir'])
    if not (pool/'raw.jsonl').exists():continue
    r=json.loads((pool/'raw.jsonl').read_text().splitlines()[-1]);key=f"{r['task_id']}--s{r['seed']}"
    if not (pool/f'awaiting-{key}.json').exists() or (pool/f'review-{key}.json').exists():continue
    c=next(c for c in json.loads(Path(p['cases']).read_text())['cases'] if c['id']==r['task_id'])
    n=native_receipt(r);reply=n['text'] if n else r.get('final_content','');before=Path(c['fixture']).read_text()
    print('DIAGNOSTIC_ONLY',key,'PLAN',path,'GRADE',r['mechanical_pass'],r['workflow_pass'],r['failures'],'NATIVE',bool(n),'CAP',r.get('capped'))
    print('REQUEST',c['instruction']);print('FULL_REPLY',reply)
    print('WHOLE_DIFF',''.join(difflib.unified_diff(before.splitlines(True),r['final_document'].splitlines(True))) or '(unchanged)')
    print('TOOLS',[(t['name'],bool(t.get('is_error'))) for t in r['tool_results']])
    for t in r['tool_results']:
        if t.get('is_error'):print('FULL_ERROR',t['name'],t.get('content'))
    receipt=check_receipt(r)
    print('ACTUAL_CHECK',None if not receipt else {'hash':receipt['hash'],'matches_final':receipt['hash']==r['final_sha256'],'status':receipt['status'],'findings':[{k:f.get(k) for k in ['code','severity','repair_class','address']} for f in receipt['findings']]})
    break
else:print('No complete pending diagnostic row.')
