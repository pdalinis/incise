from pathlib import Path
import json,subprocess,sys,time
index=int(sys.argv[1]);plan=json.loads(Path('bench/mellum_pi_kb_regression_v45_original_20261204_plan.json').read_text());pool=Path(plan['results_dir']);deadline=time.monotonic()+30
while time.monotonic()<deadline:
 try:
  rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
  if len(rows)>index:
   row=rows[index]
   if (pool/f"awaiting-{row['task_id']}--s{row['seed']}.json").exists():
    subprocess.run([sys.executable,'/Users/peter/projects/fastmd/bench/results/mellum_pi_v45_operator_v1_20261204/inspect-compact.py',str(index),str(index+1)],check=True);break
 except (FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(.5)
else:print('No new complete review row within observation window; do not restart the actual controller.')
