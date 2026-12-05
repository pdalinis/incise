from pathlib import Path
import datetime,hashlib,json
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=Path('bench/results/mellum_pi_kb_v50_nested_state_20261204');h=Path('bench/results/mellum_hermes_normal_v76_nested_state_20261204_live')
for folder in [p,h]:
 c=read(folder/'closeout.json');v=read(folder/'verification.json');assert c['n']==c['pass']==c['manual_reviews']==2 and c['process_exit']==0 and v['candidate_gate']
fpath=Path('bench/results/mellum_nested_state_focus_freeze_v1_20261204.json');f=read(fpath);assert all(sha(p)==v for p,v in f['source_union_sha256'].items())
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed failed-task-state recovery2perhost,seeds8/9. Admits further qualification only;not independent or release candidacy.','pi':{'n':2,'pass':2,'native_completions':2},'hermes':{'n':2,'pass':2},'source_union_verified':len(f['source_union_sha256']),'freeze_sha256':sha(fpath),'evidence_sha256':{str(folder/name):sha(folder/name) for folder in [p,h] for name in ['closeout.json','verification.json','manual-reply-reviews.json']},'candidate_gate':True,'release_candidate_gate':False,'remaining':'Explicit old-population bridge or new complete regressions,new independent content/model qualification,final source/packages/docs/site/CI/publication.','producer_sha256':sha(__file__)}
with Path('bench/results/mellum_nested_state_focused_pair_v1_20261204.json').open('x') as stream:json.dump(r,stream,indent=2);stream.write('\n')
print(json.dumps(r,indent=2))
