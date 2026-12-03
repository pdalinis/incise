"""Counterfactual pure scope reach over recorded scripted native inputs; no edits/model."""
import copy,hashlib,importlib,json,os,sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
R=Path('/Users/peter/projects/fastmd');sys.path.insert(0,str(R/'bench'))
from sensenova_test_plugin_v1 import load_plugin
plugin=load_plugin();report=importlib.import_module(plugin.__name__+'.prepared_report')
pool=R/'bench/results/sensenova_hermes_current_tools63_full56_s307_native168_audit_v3_20261203_cpu'
raw=(pool/'raw.jsonl').read_bytes();rows=[json.loads(l) for l in raw.splitlines()];records=[]
for row in rows:
 for native in row['tool_results']:
  value=native.get('details',{})
  if value.get('route') not in report.prepared_scope.SECTIONS and value.get('route')!=report.KIND:continue
  tool=native['name'];functions=[t['function'] for q in row['provider_requests'] for t in q['payload'].get('tools',[]) if t.get('function',{}).get('name')==tool];assert functions
  operation=('section-set-level' if value['route']==report.KIND else report.prepared_scope.SECTIONS[value['route']][0]);args=copy.deepcopy(value['resolvedArguments']);spec=SimpleNamespace(kind=value['route'],path=value['path'],operation=operation,write=True,schema=functions[0],arguments=lambda _,a=args:copy.deepcopy(a));prompt=plugin.safe_routed.sensenova_routing_prompt(row['prompt']);cwd=str(Path(row['work'])/'project')
  with patch.dict(os.environ,{'INCISE_HERMES_VERIFIED_REPORT':'1'}):scope=report.scope_for_request(prompt,cwd,spec,'sensenova-loop-9b-q8')
  with patch.dict(os.environ,{'INCISE_HERMES_VERIFIED_REPORT':'0'}):assert report.scope_for_request(prompt,cwd,spec,'sensenova-loop-9b-q8') is None
  records.append({'case':row['case_id'],'turn':row['turn'],'route':value['route'],'new_scope':scope is not None,'old_scope':value['route']==report.KIND,'default_off_scope':False})
v={'scope':'Pure counterfactual scope reach from frozen candidate63 native scripted records, not current64 native execution, model inference, full wire equivalence or qualification. New scope uses actual recorded native arguments/tool declarations; no document or source outcome is regraded.','source_pool':str(pool.relative_to(R)),'raw_sha256':hashlib.sha256(raw).hexdigest(),'records':records,'eligible_section_records':len(records),'newly_scoped':sum(r['new_scope'] and not r['old_scope'] for r in records),'declined':[r for r in records if not r['new_scope']]}
p=Path('/private/tmp/incise-section64-scope-reach-v2.json');assert not p.exists();p.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v,indent=2))
