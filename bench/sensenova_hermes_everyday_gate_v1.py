"""Pause between independent live cases until a prefix-bound operator decision."""
import hashlib
import json
import time


def await_case_review(pool, case_id, timeout_s=900):
    digest=hashlib.sha256((pool/'raw.jsonl').read_bytes()).hexdigest()
    pending=pool/f'awaiting-{case_id}.json'
    assert not pending.exists(), 'Never overwrite a review gate'
    pending.write_text(json.dumps({'case_id':case_id,'raw_prefix_sha256':digest},indent=2)+'\n')
    decision_path=pool/f'review-{case_id}.json'
    deadline=time.monotonic()+timeout_s
    while time.monotonic()<deadline:
        if decision_path.exists():
            decision=json.loads(decision_path.read_text())
            assert decision['case_id']==case_id
            assert decision['raw_prefix_sha256']==digest
            assert isinstance(decision['continue'],bool)
            assert hashlib.sha256((pool/'raw.jsonl').read_bytes()).hexdigest()==digest
            return decision['continue']
        time.sleep(min(0.25,max(0,deadline-time.monotonic())))
    return False
