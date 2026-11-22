"""Pure context-v3 quality and inclusive cleanup-time gate arithmetic."""
from __future__ import annotations

import math

import wiki_navigation_analysis as navigation


CONDITIONS = ('baseline', 'candidate')
TO_LEGACY = dict(zip(CONDITIONS, navigation.CONDITIONS))


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def session_population(sessions):
    """No partial, duplicate, unknown-condition or unmatched task populations."""
    if not isinstance(sessions, list) or len(sessions) != 40:
        raise RuntimeError('Require all forty session rows')
    keyed = {}
    for row in sessions:
        if not isinstance(row, dict):
            raise RuntimeError('Session rows must be objects')
        task, condition = row.get('task_id'), row.get('condition')
        if not isinstance(task, str) or not task or condition not in CONDITIONS:
            raise RuntimeError('Unknown task or condition in session population')
        key = task, condition
        if key in keyed:
            raise RuntimeError('Duplicate session key')
        keyed[key] = row
    tasks = {key[0] for key in keyed}
    if len(tasks) != 20 or set(keyed) != {(task, arm) for task in tasks for arm in CONDITIONS}:
        raise RuntimeError('Require twenty paired tasks')
    return keyed


def inclusive_sessions(sessions, cleanup):
    """Copy rows; use inclusive wall time without rewriting the original ledger."""
    rows = session_population(sessions)
    if not isinstance(cleanup, list) or len(cleanup) != len(rows):
        raise RuntimeError('Require one cleanup record per session')
    ledger = {}
    for record in cleanup:
        if not isinstance(record, dict):
            raise RuntimeError('Cleanup records must be objects')
        task, arm = record.get('task_id'), record.get('condition')
        if not isinstance(task, str) or arm not in CONDITIONS:
            raise RuntimeError('Unknown cleanup key')
        key = task, arm
        if key not in rows or key in ledger:
            raise RuntimeError('Unknown or duplicate cleanup key')
        if record.get('idle') is not True or 'error' in record:
            raise RuntimeError('Failed cleanup prevents qualification')
        session = rows[key].get('elapsed_s')
        duration = record.get('slot_cleanup_elapsed_s')
        total = record.get('attempt_elapsed_including_cleanup_s')
        if not all(finite_nonnegative(value) for value in (session, duration, total)):
            raise RuntimeError('Require finite nonnegative session, cleanup and attempt times')
        if total < session or total < duration:
            raise RuntimeError('Inclusive attempt time is shorter than a measured component')
        ledger[key] = record
    if set(ledger) != set(rows):
        raise RuntimeError('Cleanup/session populations differ')
    return [{**row, 'session_elapsed_s': row['elapsed_s'],
             'slot_cleanup_elapsed_s': ledger[key]['slot_cleanup_elapsed_s'],
             'elapsed_s': ledger[key]['attempt_elapsed_including_cleanup_s']}
            for key, row in rows.items()]


def evaluate(tasks, sessions, cleanup, judgments, valid_evidence):
    """Inherit exact quality/math gates; apply every speed gate to full attempts."""
    inclusive = inclusive_sessions(sessions, cleanup)

    def legacy(rows):
        converted = []
        for row in rows:
            if not isinstance(row, dict) or row.get('condition') not in CONDITIONS:
                raise RuntimeError('Unknown review or session condition')
            converted.append({**row, 'condition': TO_LEGACY[row['condition']]})
        return converted

    result = navigation.evaluate(tasks, legacy(inclusive), legacy(judgments), valid_evidence)
    result['conditions'] = {arm: result['conditions'][old] for arm, old in TO_LEGACY.items()}
    result['baseline_correct_regressions'] = result.pop('full_correct_regressions')
    result['gates']['no_baseline_correct_regression'] = result['gates'].pop('no_full_correct_regression')
    result['gates']['valid_complete_cleanup_ledger'] = True
    paired = result['paired_correct_edits']
    paired['baseline_elapsed_s'] = paired.pop('full_elapsed_s')
    paired['candidate_elapsed_s'] = paired.pop('bounded_elapsed_s')
    by_task = {task['id']: task for task in tasks}
    for arm in CONDITIONS:
        selected = [row for row in inclusive if row['condition'] == arm]
        groups = {'all': selected, **{category: [row for row in selected
                    if by_task[row['task_id']]['category'] == category]
                    for category in navigation.CATEGORIES}}
        result['conditions'][arm]['timing_components'] = {
            group: {name: navigation.distribution([row[field] for row in rows])
                    for name, field in (
                        ('session_elapsed_s', 'session_elapsed_s'),
                        ('slot_cleanup_elapsed_s', 'slot_cleanup_elapsed_s'),
                        ('attempt_elapsed_including_cleanup_s', 'elapsed_s'))}
            for group, rows in groups.items()}
    result['speed_gate_time_basis'] = 'attempt_elapsed_including_cleanup_s'
    result['cleanup_records'] = len(cleanup)
    result['stage_gate_passed'] = all(result['gates'].values())
    # One private authored panel, even if perfect, cannot establish a release.
    result['release_gate_passed'] = False
    return result
