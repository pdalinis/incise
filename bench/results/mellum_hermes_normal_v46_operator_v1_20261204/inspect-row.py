import difflib,json
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()/'bench'))
from mellum_hermes_normal_audit_v6 import row_digest,digest
p=Path('bench/results/mellum_hermes_normal_v46_repeated_clarification_20261204_live')
rows=list(map(json.loads,(p/'raw.jsonl').read_text().splitlines())) if (p/'raw.jsonl').exists() else []
reviews=list(p.glob('review-*.json'))
print('Completed turns',len(rows),'reviewed turns',sum(len(json.loads(f.read_text())['turn_reviews']) for f in reviews),'reviewed cases',len(reviews))
for r in rows:
 if (p/f"review-{r['case_id']}.json").exists():continue
 print('CASE',r['case_id'],'TURN',r['turn'],'PROMPT',r['prompt'],'\nFINAL',repr(r['final_content']))
 print('STATE',r['elapsed_s'],'exit',r['exit_code'],'wrong',r['wrong_documents'],'extra',r['unexpected_changes'],'unchanged',r['documents']==r['initial_documents'])
 print('FINGERPRINTS',json.dumps({'turn':r['turn'],'reply_sha256':digest(r['final_content']),'row_sha256':row_digest(r)}))
 for n,doc in r['documents'].items():
  before=r['initial_documents'][n]
  if doc!=before:print('DIFF',n,'\n'+''.join(difflib.unified_diff(before.splitlines(keepends=True),doc.splitlines(keepends=True))))
 for t in r['tool_results']:
  print('TOOL',t['name'],'error',t['is_error'])
  try:v=json.loads(t['content'])
  except (ValueError,TypeError):print('OUTPUT',t['content']);continue
  print('RESULT',{k:v[k] for k in ('description','error','changed','hash','route','resolvedArguments','text','rows') if k in v})
  if 'verification' in v:
   w=v['verification'];report=w.get('report',{})
   print('CHILD CHECK',w.get('source'),w.get('verified'),w.get('exitCode'),report.get('hash'),report.get('status'),[f['code'] for f in report.get('findings',[])])
 for w in r['incise_cli']:
  if w.get('check'):print('CLI WRITE',w['argv'][0],w['argv'][3:],'exit',w.get('exit'))
  elif not r['tool_results'] and w.get('reader_report') and w['argv'][0]=='outline':print('HOST OUTLINE',w['reader_report'])
 print('CHECKS',{n:{'hash':v.get('hash'),'status':v.get('status'),'findings':[f['code'] for f in v.get('findings',[])]} for n,v in r['checks'].items()})
