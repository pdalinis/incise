"""Close the exposed focused Pi26 test only after actual controller exit0."""
from pathlib import Path
import datetime
import hashlib
import json
import sys

sys.path.insert(0, 'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as contract
from mellum_native_receipt_v2 import native_receipt

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
pp = Path('bench/mellum_pi_kb_v26_scoped_checkbox_20261204_plan.json')
plan = json.loads(pp.read_text())
pool = Path(plan['results_dir'])
rows = [json.loads(s) for s in (pool / 'raw.jsonl').read_text().splitlines()]
assert [(r['task_id'], r['seed']) for r in rows] == [('task-uncheck', 4), ('task-uncheck', 5)]
terminal = json.loads((pool / 'run-review-terminal.json').read_text())
assert terminal['stopped'] is None and len(terminal['reviewed_cases']) == 2
reviews = []
for row in rows:
    decision = json.loads((pool / f"review-{row['task_id']}--s{row['seed']}.json").read_text())
    assert decision['continue'] and len(decision['turn_reviews']) == 1
    review = decision['turn_reviews'][0]
    receipt = native_receipt(row)
    reply = receipt['text'] if receipt else row['final_content']
    assert review['factual_pass'] and review['row_sha256'] == workflow.digest_text(json.dumps(row, sort_keys=True, separators=(',', ':')))
    assert review['reply_sha256'] == workflow.digest_text(reply)
    reviews.append(review)
rp = pool / 'manual-reply-reviews.json'
with rp.open('x') as f:
    json.dump(reviews, f, indent=2)
    f.write('\n')
w = workflow.audit(pp.resolve(), rp)
c = contract.audit(pp.resolve())
assert w['regraded_trials'] == w['pass'] == c['n'] == 2 and w['candidate_gate'] and c['contract_gate']
for name, value in [('workflow-verification.json', w), ('contract-verification.json', c),
                    ('verification.json', {**w, 'workflow_candidate_gate': True, 'contract_gate': True})]:
    with (pool / name).open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')
freeze = json.loads(Path('bench/results/mellum_scoped_checkbox_focus_freeze_v1_20261204.json').read_text())
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Exposed focused scoped-checkbox Pi26 repair test only. Exact actual displayed completions individually reviewed. Actual controller exit0 collected before closeout. Not full, independent, or RC qualification.',
    'n': 2, 'pass': 2, 'process_exit': 0, 'manual_reviews': 2,
    'native_completions': sum(native_receipt(r) is not None for r in rows),
    'incorrect_changed_documents': [], 'source_union_verified': 195,
    'raw_sha256': sha(pool / 'raw.jsonl'), 'verification_sha256': sha(pool / 'verification.json'),
    'mean_host_seconds': w['mean_host_seconds_per_task'],
    'mean_output_tokens': w['mean_completion_tokens_per_task'],
    'timing_scope': 'Descriptive child times only; operator review waits excluded. No controlled speed comparison.',
    'component_candidate_gate': True, 'candidate_gate': False,
    'retained_failure': 'Pi21 third case remains missing edit and false completion at the earlier source.',
    'remaining': 'Focused Hermes repair, broad source-specific regression and new independent qualification, final package/CI/docs and publication.',
}
with (pool / 'closeout.json').open('x') as f:
    json.dump(report, f, indent=2)
    f.write('\n')
print(json.dumps(report, indent=2))
