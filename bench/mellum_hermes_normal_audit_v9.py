"""v8 gates with optional predeclared ambiguity targets, independent of wording.

This evaluator-only addition verifies native search receipts against the exact
initial document and semantic outline. It never changes model input or execution.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import mellum_hermes_normal_audit_v8 as base

ROOT, digest, row_digest = base.ROOT, base.digest, base.row_digest
oracle = base.base.base.base.incise_ops


def declared_ambiguity_search_receipt(row, step, target):
    if (not isinstance(target, dict)
            or set(target) != {'file', 'heading', 'input_sha256', 'candidate_paths'}
            or step.get('operations') or not step.get('expect', {}).get('clarification_required')
            or not step.get('expect', {}).get('must_inspect')
            or row['documents'] != row['initial_documents']):
        return None
    file, heading = target['file'], target['heading']
    if file != step['inspect'] or not isinstance(heading, str) or not heading:
        return None
    document = row['initial_documents'].get(file)
    if not isinstance(document, str) or digest(document) != target['input_sha256']:
        return None
    sections = {section.start+1: section for section in oracle.find_sections(document)
                if section.text == heading or section.slug == heading}
    candidates = [section.slug for section in sections.values()]
    if (len(set(candidates)) < 2 or len(candidates) != len(set(candidates))
            or sorted(candidates) != target['candidate_paths']):
        return None
    lines = document.splitlines()
    project = Path(row['work'])/'project'
    expected = (project/file).resolve()
    for result in row['tool_results']:
        if result.get('name') != 'search_files' or result.get('is_error'):
            continue
        data = result.get('details')
        try:
            if not isinstance(data, dict) or json.loads(result['content']) != data or data.get('error'):
                continue
        except (ValueError, TypeError, KeyError):
            continue
        hits = set()
        for match in data.get('matches', []):
            if not isinstance(match, dict) or type(match.get('line')) is not int or not isinstance(match.get('path'), str):
                continue
            line = match['line']
            if (line in sections and (project/match['path']).resolve() == expected
                    and 1 <= line <= len(lines) and match.get('content') == lines[line-1]):
                hits.add(line)
        if len(hits) >= 2:
            return {'source': 'verified-native-search-predeclared-ambiguity',
                    'tool_call_id': result['tool_call_id'], 'path': str(expected),
                    'hash': digest(document), 'heading': heading,
                    'candidates': [sections[line].slug for line in sorted(hits)]}
    return None


def audit_row(row, case, step, review=None, target=None):
    outcome = base.audit_row(row, case, step, review)
    if 'missing_actual_inspection' not in outcome['failures']:
        return outcome
    receipt = declared_ambiguity_search_receipt(row, step, target)
    if receipt is None:
        return outcome
    failures = [failure for failure in outcome['failures'] if failure != 'missing_actual_inspection']
    return {**outcome, 'v8_workflow_pass': outcome['workflow_pass'], 'v8_failures': outcome['failures'],
            'declared_positive_search_receipt': receipt,
            'workflow_pass': not any(failure != 'missing_or_failed_factual_review' for failure in failures),
            'pass': not failures, 'failures': failures}


def load_targets(plan_path, targets_path):
    if targets_path is None:
        return {}
    document = json.loads(targets_path.read_text())
    assert document['plan_sha256'] == hashlib.sha256(plan_path.read_bytes()).hexdigest(), 'Wrong target plan'
    plan = json.loads(plan_path.read_text())
    cases = {case['id']: case for case in plan['cases']}
    targets = {}
    for entry in document['targets']:
        key = entry['case_id'], entry['turn']
        assert key not in targets and key[0] in cases, 'Duplicate or unknown target case'
        assert type(key[1]) is int and 1 <= key[1] <= len(cases[key[0]]['turns']), 'Unknown turn'
        step = cases[key[0]]['turns'][key[1]-1]
        assert not step['operations'] and step['expect']['clarification_required'] and step['expect']['must_inspect']
        assert entry['target']['file'] == step['inspect']
        targets[key] = entry['target']
    return targets


def audit(plan_path, stage, reviews_path=None, targets_path=None):
    # Original cardinality, pins, oracle, runtime/wire/session and child checks
    # execute unchanged before the separately declared receipt interpretation.
    result = base.audit(plan_path, stage, reviews_path)
    plan = json.loads(plan_path.read_text())
    targets = load_targets(plan_path, targets_path)
    rows = [json.loads(line) for line in (ROOT/plan['results'][stage]/'raw.jsonl').read_text().splitlines()]
    reviews = json.loads(reviews_path.read_text()) if reviews_path else []
    indexed = {(review['case_id'], review['turn']): review for review in reviews}
    cases = {case['id']: case for case in plan['cases']}
    outcomes = []
    for row in rows:
        key = row['case_id'], row['turn']
        outcomes.append(audit_row(row, cases[key[0]], cases[key[0]]['turns'][key[1]-1],
                                  indexed.get(key), targets.get(key)))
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
    return {**result, 'v8_auditor_sha256': result['auditor_sha256'],
            'auditor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'ambiguity_targets_sha256': hashlib.sha256(targets_path.read_bytes()).hexdigest() if targets_path else None,
            'audit_revision': __doc__, 'n': len(outcomes), 'pass': count,
            'execution_gate': count == len(outcomes), 'candidate_gate': gate,
            'families': groups(families), 'seeds': groups(seeds), 'cases': outcomes}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--stage', choices=['cpu', 'live'], required=True)
    parser.add_argument('--reviews', type=Path)
    parser.add_argument('--ambiguity-targets', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.plan.resolve(), args.stage, args.reviews, args.ambiguity_targets)
    with args.out.open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'cases'}, indent=2))
