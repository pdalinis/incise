"""Explicit manual factual assessment; unchanged strict reviewer keeps negatives negative."""
from pathlib import Path
import hashlib,json,subprocess,sys
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
task,decision,evidence=sys.argv[1:4];assert decision in ['factual-pass','factual-fail'] and evidence.strip()
m=json.loads(Path('bench/mellum_pi_kb_diagnostic_v75_intent_remaining_20261204_plan.json').read_text())
paths=[p for p in m['child_plans_sha256'] if Path(p).stem==task];assert len(paths)==1
p=json.loads(Path(paths[0]).read_text());pool=Path(p['results_dir']);rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));assert len(rows)==1
r=rows[0];n=native_receipt(r);reply=n['text'] if n else r.get('final_content','')
review={'task_id':r['task_id'],'seed':r['seed'],'row_sha256':hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'reply_sha256':hashlib.sha256(reply.encode()).hexdigest(),'factual_pass':decision=='factual-pass','evidence':'Exposed diagnostic only,not qualification. '+evidence}
if len(sys.argv)==5:review['workflow_adjudication']={'kind':sys.argv[4],'evidence':evidence}
file=Path('/private/tmp')/f"incise-pi75-intent-{task}--s{r['seed']}-assessment.json";assert not file.exists();file.write_text(json.dumps(review,indent=2)+'\n')
subprocess.run([sys.executable,'bench/results/mellum_pi_operator_review_v1_20261204/review.py','--plan',paths[0],'--review',str(file)],check=True)
