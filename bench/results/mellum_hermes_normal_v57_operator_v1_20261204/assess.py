"""Operator-provided evidence for every actual turn after inspection, never automatic review."""
import argparse,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,'bench')
from mellum_hermes_normal_audit_v8 import digest,row_digest
parser=argparse.ArgumentParser();parser.add_argument('case');parser.add_argument('evidence',nargs='+');parser.add_argument('--approval-adjudication');args=parser.parse_args()
pool=Path('bench/results/mellum_hermes_normal_independent5_v57_20261204_live');rows=[r for r in map(json.loads,(pool/'raw.jsonl').read_text().splitlines()) if r['case_id']==args.case];assert len(rows)==len(args.evidence) and all(e.strip() for e in args.evidence)
assessments=[]
for row,evidence in zip(rows,args.evidence):
 assessment={'turn':row['turn'],'reply_sha256':digest(row['final_content']),'row_sha256':row_digest(row),'factual_pass':True,'evidence':evidence}
 if args.approval_adjudication:
  assert len(rows)==1;assessment['workflow_adjudication']={'kind':'approval-confirmation-without-question-mark','evidence':args.approval_adjudication}
 assessments.append(assessment)
p=Path('/private/tmp',f'mellum-v57-independent5-review-{args.case}.json');assert not p.exists();p.write_text(json.dumps(assessments,indent=2)+'\n')
subprocess.run([sys.executable,'/Users/peter/projects/fastmd/bench/results/mellum_hermes_normal_v57_operator_v1_20261204/review.py',args.case,'--reviews',str(p)],check=True)
