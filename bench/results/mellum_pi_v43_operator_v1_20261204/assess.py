"""Write an explicit operator assessment only after inspecting the displayed row."""
from pathlib import Path
import hashlib,json,subprocess,sys
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
planpath=Path('bench/mellum_pi_kb_regression_v43_original_20261204_plan.json');plan=json.loads(planpath.read_text());pool=Path(plan['results_dir']);row=json.loads((pool/'raw.jsonl').read_text().splitlines()[-1]);native=native_receipt(row);reply=native['text'] if native else row.get('final_content','')
assert len(sys.argv) in (2,3) and sys.argv[1].strip()
review={'task_id':row['task_id'],'seed':row['seed'],'row_sha256':hashlib.sha256(json.dumps(row,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'reply_sha256':hashlib.sha256(reply.encode()).hexdigest(),'factual_pass':True,'evidence':sys.argv[1]}
if len(sys.argv)==3:review['workflow_adjudication']={'kind':sys.argv[3] if len(sys.argv)>3 else 'approval-confirmation-without-question-mark','evidence':sys.argv[2]}
file=Path('/private/tmp')/f"incise-pi43-original-review-{row['task_id']}--s{row['seed']}.json";assert not file.exists();file.write_text(json.dumps(review,indent=2)+'\n')
subprocess.run([sys.executable,'bench/results/mellum_pi_operator_review_v1_20261204/review.py','--plan',str(planpath),'--review',str(file)],check=True)
