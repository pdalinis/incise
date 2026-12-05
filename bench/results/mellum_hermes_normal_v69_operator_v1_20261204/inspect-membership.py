"""Post-run operator reader,never model-issued inspection or a mutation."""
from pathlib import Path
import json,subprocess,sys
pool=Path('bench/results/mellum_hermes_normal_v69_named_row_20261204_live');case=sys.argv[1]
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];r=next(r for r in rows if r['case_id']==case)
p=Path(r['work'])/'project/studio.md'
result=subprocess.run(['target/debug/incise','rows',str(p),'--args',json.dumps({'table':{'heading':'Materials'}}),'--json'],capture_output=True,text=True,check=True)
d=json.loads(result.stdout);assert d['hash']==r['checks']['studio.md']['hash'] and d['rows']['total']==4 and d['rows']['rows'][-1]==['Cotton tape','4 spools','Shelf B','Noor']
with (pool/('membership-'+case+'.json')).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
print(json.dumps({'case':case,'hash':d['hash'],'actual_table_rows':d['rows']['total'],'last_row':d['rows']['rows'][-1],'operator_read_only':True}))
