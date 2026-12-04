"""Unchanged native Pi v5 execution with prefix-bound review after every saved row.

The parent waits before starting another case. No linguistic approval heuristics,
model-request changes, raw regrading or automatic candidate qualification.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import mellum_kb_pi_v5 as previous
from sensenova_hermes_everyday_gate_v1 import await_case_review


class ReviewStopped(RuntimeError):
    pass


class CaseReviewGate:
    def __init__(self, pool, append):
        self.pool = Path(pool).resolve()
        self.append_original = append
        self.reviewed = []

    def append(self, path, row):
        self.append_original(path, row)
        if Path(path).resolve() != self.pool/'raw.jsonl':
            return
        case_id = f"{row['task_id']}--s{row['seed']}"
        if not await_case_review(self.pool, case_id):
            raise ReviewStopped('Operator review declined or timed out: ' + case_id)
        self.reviewed.append(case_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['cpu', 'run'])
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    base = previous.base
    pool = base.ROOT/plan['results_dir']
    original_append = base.shared.append
    gate = CaseReviewGate(pool, original_append)
    base.shared.append = gate.append
    stopped = None
    try:
        base.main()
    except ReviewStopped as error:
        stopped = str(error)
    except BaseException as error:
        stopped = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        base.shared.append = original_append
        if pool.is_dir():
            report = {'at': datetime.now(timezone.utc).isoformat(), 'scope': __doc__,
                      'mode': args.mode, 'reviewed_cases': gate.reviewed, 'stopped': stopped,
                      'candidate_gate': False}
            with (pool/(args.mode+'-review-terminal.json')).open('x') as output:
                json.dump(report, output, indent=2)
                output.write('\n')
    return 1 if stopped else 0


if __name__ == '__main__':
    raise SystemExit(main())
