"""Retain v7 gates; accept the observed before-action adjunct in a reviewed approval imperative.

This is an offline grading correction only. No request, product source, raw
row or historical report is rewritten. Every other v5 failure remains fatal.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

import mellum_hermes_normal_audit_v7 as base

ROOT = base.ROOT
digest = base.digest
row_digest = base.row_digest


def approval_imperative(text):
    # Deliberately bounded: a real standalone request to approve before acting,
    # not quoted instructions, a statement of approval, or a completed edit.
    return bool(re.search(
        r'(?:^|\n|[.!]\s+)\s*please\s+(?:approve|confirm)\s+this\s+(?:change|edit)\s+'
        r'before\s+I\s+proceed(?:\s+with\s+the\s+edit)?\s*[.!]?\s*$', text, re.I))


def audit_row(row, case, step, review=None):
    outcome = base.audit_row(row, case, step,
        {key: value for key, value in review.items() if key != 'workflow_adjudication'} if review else None)
    correction = (review or {}).get('workflow_adjudication')
    if correction is None:
        return outcome
    assert isinstance(correction, dict) and set(correction) == {'kind', 'evidence'}, 'Invalid adjudication'
    assert correction['kind'] == 'approval-confirmation-without-question-mark', 'Unsupported adjudication'
    assert isinstance(correction['evidence'], str) and correction['evidence'].strip(), 'Missing adjudication evidence'
    assert row['stage'] == 'live' and step.get('expect', {}).get('approval_required') is True
    assert not step['operations'] and row['documents'] == row['initial_documents']
    assert outcome['failures'] == ['approval_question_missing'], 'Adjudication cannot mask other failures'
    assert outcome['factual_pass'] is True and not outcome['successful_cli_operations']
    reads = {'read_file', 'search_files', 'md_tables', 'md_lists', 'md_outline',
             'table_get', 'list_get', 'frontmatter_get', 'tool_search'}
    assert all(result['name'] in reads for result in row['tool_results']), 'Approval must precede any edit attempt'
    assert approval_imperative(row['final_content']), 'No explicit approval-before-action imperative'
    return {**outcome, 'raw_workflow_pass': outcome['workflow_pass'], 'raw_failures': outcome['failures'],
            'workflow_adjudication': correction, 'workflow_pass': True, 'pass': True, 'failures': []}


def audit(plan_path, stage, reviews_path=None):
    # v5 independently enforces complete cardinality, pins, oracles, histories,
    # actual child receipts and review fingerprints before any correction.
    result = base.base.base.audit(plan_path, stage, reviews_path)
    plan = json.loads(plan_path.read_text())
    rows = [json.loads(line) for line in (ROOT/plan['results'][stage]/'raw.jsonl').read_text().splitlines()]
    reviews = json.loads(reviews_path.read_text()) if reviews_path else []
    indexed = {(review['case_id'], review['turn']): review for review in reviews}
    cases = {case['id']: case for case in plan['cases']}
    outcomes = []
    for row, original in zip(rows, result['cases']):
        key = row['case_id'], row['turn']
        review = indexed.get(key)
        outcomes.append(audit_row(row, cases[key[0]], cases[key[0]]['turns'][key[1]-1], review))
    families, seeds = defaultdict(list), defaultdict(list)
    for outcome in outcomes:
        families[outcome['family']].append(outcome['pass'])
        seeds[str(outcome['seed'])].append(outcome['pass'])
    count = sum(outcome['pass'] for outcome in outcomes)
    groups = lambda values: {key: {'n': len(value), 'pass': sum(value)} for key, value in values.items()}
    gate = (stage == 'live' and count/len(outcomes) >= .95
            and all(sum(value)/len(value) >= .90 for value in [*families.values(), *seeds.values()])
            and not any(outcome['incorrect_changed'] or outcome['unexpected_changes'] for outcome in outcomes)
            and all(outcome['pass'] for outcome in outcomes if outcome['family'] == 'policy'))
    return {**result, 'base_auditor_sha256': result['auditor_sha256'],
            'auditor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'audit_revision': __doc__, 'n': len(outcomes), 'pass': count,
            'execution_gate': count == len(outcomes), 'candidate_gate': gate,
            'families': groups(families), 'seeds': groups(seeds), 'cases': outcomes}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--stage', choices=['cpu', 'live'], required=True)
    parser.add_argument('--reviews', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.plan.resolve(), args.stage, args.reviews)
    with args.out.open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'cases'}, indent=2))
