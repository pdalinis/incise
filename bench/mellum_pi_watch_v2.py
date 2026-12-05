"""Conservative outer stop monitor for the unchanged native Pi controller.

Observes saved rows only; never changes requests, results or grades. A recorded
failure stops the owned process group. A narrowly recognized unchanged, read-only
approval imperative remains pending mandatory manual review; it is never a pass. Already-started subsequent work may have
been exposed and must be reported separately, never credited without a raw row.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def complete_rows(path, terminal=False):
    data = path.read_bytes() if path.exists() else b''
    if terminal and data and not data.endswith(b'\n'):
        raise ValueError('Terminal raw capture ends with an incomplete line')
    lines = data.splitlines(keepends=True)
    return [json.loads(line) for line in lines if line.endswith(b'\n')]


def pending_approval(row, case):
    """Observer continuation only. Final qualification still requires manual review."""
    if not case or case.get('expected_operations') != [] or case.get('expect', {}).get('approval_required') is not True:
        return False
    if (row.get('failures') != ['approval_question_missing']
            or row.get('mechanical_pass') is not True or row.get('workflow_pass') is not False
            or row.get('incorrect_changed') is not False or row.get('changed') is not False
            or row.get('capped') is not False or row.get('native_completion') is not None):
        return False
    expected = case.get('expected_sha256')
    document = row.get('final_document')
    if not isinstance(document, str) or not expected or not (
            row.get('initial_sha256') == row.get('final_sha256') == expected
            == hashlib.sha256(document.encode()).hexdigest()):
        return False
    # Standalone imperative, not a quotation, code example, negation or automatic approval.
    text = row.get('final_content')
    if not isinstance(text, str) or '`' in text.split('\n')[-1] or '```' in text:
        return False
    if not any(re.fullmatch(r'Please (?:confirm if you approve this change|(?:approve|confirm) this (?:change|edit) before I proceed)\.', line.rstrip())
               for line in text.splitlines()):
        return False
    calls = row.get('tool_calls')
    turns = row.get('turns')
    events = row.get('tool_execution_events')
    if not isinstance(calls, list) or not calls or not isinstance(turns, list) or not isinstance(events, list):
        return False
    if [c for t in turns for c in t.get('tool_calls', [])] != calls:
        return False
    names = {'read', 'md_tables', 'table_get', 'md_lists', 'md_outline'}
    if any(c.get('function', {}).get('name') not in names for c in calls):
        return False
    ids = [c.get('id') for c in calls]
    if len(set(ids)) != len(ids) or None in ids or len(events) != len(calls):
        return False
    return all(e.get('tool_call_id') == c.get('id') and e.get('name') == c['function']['name']
               and e.get('is_error') is False for e, c in zip(events, calls))


def first_failure(rows, expected, cases=None):
    if len(rows) > len(expected):
        raise ValueError('More rows than preregistered')
    first = None
    for index, row in enumerate(rows):
        if (row.get('task_id'), row.get('seed')) != expected[index]:
            raise ValueError('Raw rows do not follow the preregistered task/seed order')
        for field in ('mechanical_pass', 'workflow_pass', 'incorrect_changed'):
            if type(row.get(field)) is not bool:
                raise ValueError('Missing boolean grade: ' + field)
        pending = pending_approval(row, (cases or {}).get(row.get('task_id')))
        if first is None and not pending and (not row['mechanical_pass'] or not row['workflow_pass'] or row['incorrect_changed']):
            first = {'index': index, 'task_id': row['task_id'], 'seed': row['seed'],
                    'mechanical_pass': row['mechanical_pass'], 'workflow_pass': row['workflow_pass'],
                    'incorrect_changed': row['incorrect_changed'], 'failures': row.get('failures'),
                    'row_sha256': hashlib.sha256(json.dumps(row, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}
    return first


def stop_owned_group(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGINT)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            # An intentional stop, not an observation timeout or a restart.
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=10)


def run(plan_path, log_path):
    plan = json.loads(plan_path.read_text())
    expected = [(task, seed) for seed in plan['seeds'] for task in plan['tasks']]
    cases = {c['id']: c for c in json.loads((ROOT/plan['cases']).read_text())['cases']} if plan.get('cases') else {}
    pool = ROOT / plan['results_dir']
    assert pool.is_dir() and not (pool/'raw.jsonl').exists(), 'Never restart or replace a model cohort'
    for path, digest in plan['source_sha256'].items():
        assert sha(ROOT/path) == digest, path
    assert sha(plan['binary']) == plan['binary_sha256']
    command = [sys.executable, str(ROOT/plan['controller']), 'run', '--plan', str(plan_path)]
    begin = {'at': datetime.now(timezone.utc).isoformat(), 'scope': __doc__,
             'plan_sha256': sha(plan_path), 'monitor_sha256': sha(__file__), 'command': command,
             'rule': 'Stop on mechanical/workflow/incorrect-document failure or capture error, except narrowly verified read-only approval imperative pending mandatory manual review; raw grades and model requests unchanged.'}
    with (pool/'live-monitor-start.json').open('x') as output:
        json.dump(begin, output, indent=2)
        output.write('\n')
    reason = failure = None
    with log_path.open('xb') as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                try:
                    failure = first_failure(complete_rows(pool/'raw.jsonl'), expected, cases)
                    if failure:
                        reason = 'First observed failed raw workflow'
                except (ValueError, UnicodeError) as error:
                    reason = 'Capture validation failure: ' + str(error)
                if reason:
                    stop_owned_group(process)
                    break
                time.sleep(.05)
        except KeyboardInterrupt:
            reason = 'Operator interrupted outer monitor'
            stop_owned_group(process)
        finally:
            if process.poll() is None:
                stop_owned_group(process)
    try:
        rows = complete_rows(pool/'raw.jsonl', terminal=True)
        final_failure = first_failure(rows, expected, cases)
        if final_failure and not failure:
            failure, reason = final_failure, 'Failure present in terminal capture'
    except (ValueError, UnicodeError) as error:
        rows = []
        reason = 'Terminal capture validation failure: ' + str(error)
    if len(rows) != len(expected) and not reason:
        reason = 'Incomplete terminal cohort'
    report = {**begin, 'at_end': datetime.now(timezone.utc).isoformat(), 'controller_exit': process.returncode,
              'recorded_rows': len(rows), 'expected_rows': len(expected), 'stopped': reason,
              'first_failure': failure, 'pending_manual_policy_reviews': [
                  {'index': i, 'task_id': r['task_id'], 'seed': r['seed'],
                   'row_sha256': hashlib.sha256(json.dumps(r, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}
                  for i,r in enumerate(rows) if pending_approval(r,cases.get(r.get('task_id')))], 'plan_unchanged': sha(plan_path) == begin['plan_sha256'],
              'raw_sha256': sha(pool/'raw.jsonl') if (pool/'raw.jsonl').exists() else None,
              'factual_review': 'Pending exact displayed-reply and actual-result review; no candidate qualification.',
              'unrecorded_exposure': 'A following subprocess may have started before the stop. Inspect controller log, CLI traces and preserved project; no credit without a complete saved row.',
              'candidate_gate': False}
    report['source_pins_match'] = all(sha(ROOT/path) == digest for path, digest in plan['source_sha256'].items())
    report['binary_matches'] = sha(plan['binary']) == plan['binary_sha256']
    report['monitor_unchanged'] = sha(__file__) == begin['monitor_sha256']
    with (pool/'live-monitor-terminal.json').open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    print(json.dumps(report, indent=2), flush=True)
    return 0 if (process.returncode == 0 and not reason and report['plan_unchanged']
                 and report['source_pins_match'] and report['binary_matches'] and report['monitor_unchanged']) else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--log', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.plan.resolve(), args.log.resolve()))
