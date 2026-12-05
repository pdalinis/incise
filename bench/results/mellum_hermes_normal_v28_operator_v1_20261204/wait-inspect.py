from pathlib import Path
import json,subprocess,sys,time
pool=Path('bench/results/mellum_hermes_normal_v28_full_20261204_live');deadline=time.monotonic()+55
while time.monotonic()<deadline:
 try:
  rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
  if rows:
   case=rows[-1]['case_id']
   if (pool/f'awaiting-{case}.json').exists() and not (pool/f'review-{case}.json').exists():
    subprocess.run([sys.executable,'/private/tmp/inspect-mellum-v28-full-small.py'],check=True);break
  if (pool/'summary.json').exists():
   print('Controller summary:',(pool/'summary.json').read_text());break
 except (FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(.5)
else:print('No new complete review case within observation window; preserve and re-poll the actual controller.')
