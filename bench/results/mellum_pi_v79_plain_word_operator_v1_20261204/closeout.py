from pathlib import Path
import json,hashlib,datetime,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v6 as workflow
import mellum_kb_contract_audit_v1 as typed
assert sys.argv[1:] in [['0'],['1']],'Supply actually collected actual-model parent exit'
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();pp=Path('bench/mellum_pi_kb_v79_plain_word_focus_20261204_plan.json');p=read(pp);pool=Path(p['results_dir']);rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));assert len(rows)==1
r=rows[0];d=read(pool/'review-queue-insert--s16.json');assert (sys.argv[1]=='0')==d['continue'];assert all(sha(n)==h for n,h in p['source_sha256'].items());reviews=pool/'manual-reply-reviews.json'
with reviews.open('x') as f:json.dump(d['turn_reviews'],f,indent=2);f.write('\n')
w=workflow.audit(pp.resolve(),reviews);c=typed.audit(pp.resolve());assert w['regraded_trials']==c['n']==1 and bool(w['pass'])==d['continue']
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'One exposed same-seed actual guard regression at new source after audited frozen28 diagnosis. Original failed row unchanged. This is a focused repair test,not fresh/general/full qualification.','actual_parent_exit':int(sys.argv[1]),'n':1,'strict_pass':w['pass'],'factual_pass':w['factual_pass'],'incorrect_changed':w['incorrect_changed'],'contract_gate':c['contract_gate'],'source_inputs_verified':len(p['source_sha256']),'elapsed_s':r['elapsed_s'],'output_tokens':r['completion_tokens'],'raw_sha256':sha(pool/'raw.jsonl'),'candidate_gate':False,'remaining':'Reopen state selection,heading/descendant scope,stale-call/path-error recovery and false completion remain unqualified. All200 final-source model qualification and final installed archive/platform CI/docs/publication outstanding.'}
for name,data in [('workflow-verification.json',w),('contract-verification.json',c),('closeout.json',report)]:
 with (pool/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
print({k:report[k] for k in ['n','strict_pass','factual_pass','incorrect_changed','contract_gate','candidate_gate']})
