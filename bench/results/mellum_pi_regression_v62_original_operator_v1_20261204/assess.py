from pathlib import Path
import json,hashlib,subprocess,sys
sys.path.insert(0,'bench')
from mellum_native_receipt_v2 import native_receipt
planpath=Path('bench/mellum_pi_kb_regression_v62_original_20261204_plan.json');p=json.loads(planpath.read_text());pool=Path(p['results_dir']);r=json.loads((pool/'raw.jsonl').read_text().splitlines()[-1]);n=native_receipt(r);reply=n['text'] if n else r.get('final_content','')
assert sys.argv[1] in ['factual-pass','factual-fail'] and sys.argv[2].strip()
review={'task_id':r['task_id'],'seed':r['seed'],'row_sha256':hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'reply_sha256':hashlib.sha256(reply.encode()).hexdigest(),'factual_pass':sys.argv[1]=='factual-pass','evidence':'Final-source regression_v62_original component,not global RC. '+sys.argv[2]}
file=Path('/private/tmp')/f"incise-regression_v62_original-{r['task_id']}--s{r['seed']}.json"
with file.open('x') as f:json.dump(review,f,indent=2);f.write('\n')
subprocess.run([sys.executable,'bench/results/mellum_pi_operator_review_v1_20261204/review.py','--plan',str(planpath),'--review',str(file)],check=True)
