from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench');import mellum_kb_audit_v5 as workflow
assert sys.argv[1:]==['130'],'Require actually collected interrupted parent exit130'
out=Path(__file__).resolve().parent;p=json.loads(Path('bench/mellum_pi_kb_independent9_v68_20261204_plan.json').read_text());pool=Path(p['results_dir']);sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
assert len(rows)==11 and rows[-1]['task_id']=='queue-remove' and all(sha(n)==h for n,h in p['source_sha256'].items())
for row in rows[:10]:
 d=json.loads((pool/f"review-{row['task_id']}--s{row['seed']}.json").read_text());assert d['continue'] and len(d['turn_reviews'])==1
 r=d['turn_reviews'][0];assert r['factual_pass'] and r['row_sha256']==workflow.digest_text(json.dumps(row,sort_keys=True,separators=(',',':'))) and r['reply_sha256']==workflow.digest_text(row['final_content'])
assert not(pool/'review-queue-remove--s14.json').exists()
assert '3) Capture\n4) Disconnect' in rows[-1]['final_document']
labels=0
for f in pool.glob('*--run-cli.jsonl'):
 for line in f.read_text().splitlines():
  r=json.loads(line)
  if 'binary_sha256'in r:assert r['binary_sha256']==p['binary_sha256'];labels+=1
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Construction-invalid independent9 qualification,interrupted prospectively before reviewing case11. Not a model accuracy rate or valid full cohort.','planned':72,'completed':11,'valid_reviewed_prefix':10,'unreviewed_invalid_case':'queue-remove--s14','remaining_unstarted':61,'actual_parent_exit':130,'source_inputs_verified':len(p['source_sha256']),'B2_reader_labels_verified':labels,'raw_sha256':sha(pool/'raw.jsonl'),'invalid_oracle':'Preserve existing surviving numbers requires Capture4/Disconnect5,but the frozen Python/CLI primitive oracle and observed semantic removal yield Capture3/Disconnect4. Ten earlier rows pass whole-file/factual reviews. The eleventh reply truthfully reports actual renumbering,but the invalid intent oracle cannot qualify the requested change.','decision':'No corpus,source,grade or result rewrite;no resume/retry in this pool. Studio69/original70 actual runs never admitted. A new preregistered independent corpus is needed,with manual instruction-to-final-oracle review.','candidate_gate':False}
with (pool/'construction-invalid-closeout-v1.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
with (pool/'model-parent-terminal.json').open('x') as f:json.dump({'at':report['at'],'exit_code':130,'raw_sha256':sha(pool/'raw.jsonl'),'reason':'Prospective operator interrupt due test-construction error'},f,indent=2);f.write('\n')
print({k:report[k] for k in ['completed','valid_reviewed_prefix','remaining_unstarted','actual_parent_exit','candidate_gate']})
