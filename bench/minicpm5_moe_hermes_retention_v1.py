#!/usr/bin/env python3
"""Compare actual Hermes first-request bytes for prior model identities; no model calls."""
import importlib.util,io,json,re,shutil,subprocess,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 evidence=ROOT/'bench/results/minicpm5_moe_hermes_retention001_20261206';evidence.mkdir()
 base=Path(tempfile.mkdtemp(prefix='incise-main-retention-')).resolve()
 archive=subprocess.check_output(['git','archive','3849b54d800a98a0e601d7970202e48aebf907e6','plugins/pi','plugins/hermes','corpus','bench/tasks','bench/mellum_checking_cli_v2.py'],cwd=ROOT)
 with tarfile.open(fileobj=io.BytesIO(archive)) as contents:contents.extractall(base,filter='data')
 (base/'plugins/pi/node_modules').symlink_to((ROOT/'plugins/pi/node_modules').resolve())
 for folder in ['debug','release']:
  (base/'target'/folder).mkdir(parents=True);(base/'target'/folder/'incise').symlink_to(ROOT/'target/release/incise')
 shutil.copy2(ROOT/'bench/minicpm5_moe_pi_trial_v1.mjs',base/'bench/minicpm5_moe_pi_trial_v1.mjs')
 (base/'bench/results').mkdir()
 spec=importlib.util.spec_from_file_location('host',ROOT/'bench/minicpm5_moe_rc_full_v1.py');host=importlib.util.module_from_spec(spec);spec.loader.exec_module(host)
 original_run=subprocess.run
 def profiled_run(*args,**kwargs):
  if host.MODEL=='mellum21-instruct-q8' and kwargs.get('env',{}).get('INCISE_PROFILE'):
   kwargs['env']={**kwargs['env'],'INCISE_PROFILE':'safe-routed'}
  return original_run(*args,**kwargs)
 host.subprocess.run=profiled_run
 cases=host.tasks();selected={key:cases[key] for key in ['add-row-aligned-repad','check-task-nested','rename-setext','delete-draft']}
 host.tasks=lambda:selected
 findings=[]
 def first_requests(pool):
  first={}
  for line in (pool/'wire.jsonl').read_text().splitlines():
   row=json.loads(line);first.setdefault(row['case'],row['request'])
  def normalize(value):
   if isinstance(value,str):return re.sub(r'/private/var/folders/[^\s`"<>]+/incise-minicpm5-moe-host-[^/\s`"<>]+','<TRIAL>',value)
   if isinstance(value,list):return [normalize(x) for x in value]
   if isinstance(value,dict):return {k:normalize(v) for k,v in value.items()}
   return value
  return normalize(first)
 for index,model in enumerate(['gemma4-direct-q8','ornith-1.1-8b-q8','minicpm5-2b-q8','sensenova-loop-9b-q8','inkling-2-mini-q3','mellum21-instruct-q8']):
  payloads={}
  for arm,root in [('control',base),('candidate',ROOT)]:
   host.ROOT=root;host.MODEL=model
   plan_path=root/'bench'/f'minicpm5_moe_hermes_retention001_{index}_{arm}_plan.json';host.prepare(plan_path)
   plan=json.loads(plan_path.read_text());plan.update(cases=list(selected),seeds=[8241],scope='CPU prior-model Hermes payload retention; no inference or refreshed performance claim. Mellum uses its explicit safe-routed profile; other identities use auto.')
   plan_path.write_text(json.dumps(plan,indent=2)+'\n');host.run(plan_path,'cpu','hermes')
   pool=root/'bench/results'/f'{plan_path.stem.removesuffix("_plan")}_cpu_hermes'
   destination=evidence/f'{index}_{arm}';shutil.copytree(pool,destination)
   payloads[arm]=first_requests(pool)
  for case in selected:
   if payloads['control'].get(case)!=payloads['candidate'].get(case):findings.append({'model':model,'case':case})
 summary={'scope':'Actual Hermes CLI first provider payloads at four structural families and six prior identities; same binary and CPU provider, no inference. Normalizes only isolated trial-directory paths. No earlier model performance claim refreshed.','comparisons':24,'findings':findings,'identical':not findings}
 (evidence/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
 if findings:raise SystemExit(1)
if __name__=='__main__':main()
