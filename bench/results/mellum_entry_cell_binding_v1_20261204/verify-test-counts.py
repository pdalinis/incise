from pathlib import Path
import hashlib,json,re
out=Path(__file__).resolve().parent
text=(out/'pi-tests-v1.log').read_text();counts=[int(n) for n in re.findall(r'^ℹ tests (\d+)\s*$',text,re.M)];failures=[int(n) for n in re.findall(r'^ℹ fail (\d+)\s*$',text,re.M)]
assert counts==[233,5] and failures==[0,0]
report={'actual_pi_suite_counts':counts,'pi_tests':sum(counts),'failed':sum(failures),'pi_log_sha256':hashlib.sha256((out/'pi-tests-v1.log').read_bytes()).hexdigest(),'scope':'Actual full npm test command includes main suite and two existing benchmark guard test files;sum both terminal counts.'}
with (out/'test-count-verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps(report))
