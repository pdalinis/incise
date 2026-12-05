from pathlib import Path
import json,time,subprocess,sys
p=json.loads(Path('bench/mellum_pi_kb_v67_append_recovery_focus_20261204_plan.json').read_text());pool=Path(p['results_dir']);end=time.monotonic()+50
while time.monotonic()<end:
 if (pool/'raw.jsonl').exists():
  r=json.loads((pool/'raw.jsonl').read_text().splitlines()[-1]);key=f"{r['task_id']}--s{r['seed']}"
  if (pool/('awaiting-'+key+'.json')).exists() and not(pool/('review-'+key+'.json')).exists():
   subprocess.run([sys.executable,str(Path(__file__).with_name('inspect-row.py'))],check=True);raise SystemExit
 if (pool/'run-review-terminal.json').exists():print((pool/'run-review-terminal.json').read_text());raise SystemExit
 time.sleep(.5)
print('No new complete focused row in observation window;preserve actual job.')
