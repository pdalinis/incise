from pathlib import Path
import datetime,hashlib,json,shutil
root=Path.cwd();read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=Path('bench/mellum_pi_kb_independent5_v46_20261204_plan.json');d=read(p);pool=Path(d['results_dir']);rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];r=rows[-1]
assert len(rows)==3 and (r['task_id'],r['seed'])==('equipment-pipe',6)
assert r['initial_sha256']==r['final_sha256'] and not r['incorrect_changed'] and r['capped'] and not r.get('final_content') and not r['workflow_pass']
assert all(read(pool/f"review-{x['task_id']}--s{x['seed']}.json")['continue'] for x in rows[:-1])
negative=read(pool/'review-equipment-pipe--s6.json');assert not negative['continue']
terminal=read(pool/'run-review-terminal.json');assert terminal['reviewed_cases']==['equipment-add--s6','equipment-count--s6'] and terminal['stopped']
assert all(sha(f)==h for f,h in d['source_sha256'].items()) and sha(d['binary'])==d['binary_sha256']
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Stopped independent5 Pi46 cohort. First exposure retained;not full accuracy estimate or release qualification.','process_exit':1,'planned':72,'recorded':3,'reviewed_passes':2,'failed_case':'equipment-pipe--s6','failure':'Missing requested edit,turn cap,host/provider errors and no final reply after invalid escaped-pipe selectors and unmatched generic edits. Document unchanged;no incorrect changed document and no false success statement.','failed_raw_failures':r['failures'],'failed_final_reply':'','failed_row_sha256':hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'initial_sha256':r['initial_sha256'],'final_sha256':r['final_sha256'],'source_still_matches':True,'source_inputs_verified':len(d['source_sha256']),'raw_sha256':sha(pool/'raw.jsonl'),'negative_review_sha256':sha(pool/'review-equipment-pipe--s6.json'),'terminal_sha256':sha(pool/'run-review-terminal.json'),'exposure':'Independent5 is now model-exposed. Repair retests must be labelled exposed and new fresh corpus needed if Pi runtime changes.','release_window':'Seven-hour window still active;deadline2026-12-05T12:55:47Z. Pi fallback still requires actual independent qualification;no quality gate relaxed.','candidate_gate':False}
with (pool/'stopped-closeout.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
shutil.copyfile('/private/tmp/incise-pi46-negative-review-v1.py',pool/'negative-review-producer.py')
print(json.dumps(report,indent=2))
