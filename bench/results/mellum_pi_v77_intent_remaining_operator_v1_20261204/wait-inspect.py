from pathlib import Path
import json,time,subprocess,sys
manifest=Path('bench/mellum_pi_kb_diagnostic_v77_intent_remaining_20261204_plan.json');m=json.loads(manifest.read_text());end=time.monotonic()+50
while time.monotonic()<end:
 for p in m['child_plans_sha256']:
  d=json.loads(Path(p).read_text());pool=Path(d['results_dir']);raw=pool/'raw.jsonl'
  if not raw.exists():continue
  r=json.loads(raw.read_text().splitlines()[-1]);key=f"{r['task_id']}--s{r['seed']}"
  if (pool/f'awaiting-{key}.json').exists() and not(pool/f'review-{key}.json').exists():
   subprocess.run([sys.executable,str(Path(__file__).with_name('inspect-row.py'))],check=True);raise SystemExit
 if (Path(m['results_dir'])/'closeout.json').exists():print((Path(m['results_dir'])/'closeout.json').read_text());raise SystemExit
 time.sleep(.5)
print('No complete pending row during observation window;do not restart actual case.')
