"""v6 gates plus actual positive ambiguity search for noun-free rename wording.

Only expected-target parsing changes. Search hits must still match actual
semantic headings, exact file/line/content and native returned details.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

import mellum_hermes_normal_audit_v6 as base

ROOT, digest, row_digest = base.ROOT, base.digest, base.row_digest


def ambiguity_search_receipt(row, step):
    original = base.base.ambiguity_search_receipt(row, step)
    if original:
        return original
    if (step.get('operations') or not step.get('expect', {}).get('clarification_required')
            or row['documents'] != row['initial_documents']):
        return None
    text = re.sub(r'^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*', '', step['prompt'].strip(), flags=re.I)
    found = re.match(r'^rename\s+(?:the\s+)?("(?:[^"\\\r\n]|\\.)*"|[^"\r\n.]+?)'
                     r'\s+(?:(?:section|heading)\s+)?to\s+"', text, re.I)
    if not found:
        return None
    wanted = json.loads(found[1]) if found[1].startswith('"') else found[1].strip()
    file = step['inspect']
    document = row['initial_documents'][file]
    lines = document.splitlines()
    sections = {section.start+1: section for section in base.base.incise_ops.find_sections(document)
                if section.text == wanted or section.slug == wanted}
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
            return {'source': 'verified-native-search-positive-ambiguity', 'tool_call_id': result['tool_call_id'],
                    'path': str(expected), 'hash': digest(document), 'heading': wanted,
                    'candidates': [sections[line].slug for line in sorted(hits)]}
    return None


def audit_row(row, case, step, review=None):
    outcome = base.audit_row(row, case, step, review)
    receipt = ambiguity_search_receipt(row, step)
    if receipt is None or 'missing_actual_inspection' not in outcome['failures']:
        return outcome
    failures = [failure for failure in outcome['failures'] if failure != 'missing_actual_inspection']
    return {**outcome, 'v6_workflow_pass': outcome['workflow_pass'], 'v6_failures': outcome['failures'],
            'positive_search_receipt': receipt,
            'workflow_pass': not any(failure != 'missing_or_failed_factual_review' for failure in failures),
            'pass': not failures, 'failures': failures}


def audit(plan_path, stage, reviews_path=None):
    result = base.audit(plan_path, stage, reviews_path)
    plan = json.loads(plan_path.read_text())
    rows = [json.loads(line) for line in (ROOT/plan['results'][stage]/'raw.jsonl').read_text().splitlines()]
    indexed = {(r['case_id'], r['turn']): r for r in json.loads(reviews_path.read_text())} if reviews_path else {}
    cases = {case['id']: case for case in plan['cases']}
    outcomes = [audit_row(row, cases[row['case_id']], cases[row['case_id']]['turns'][row['turn']-1],
                          indexed.get((row['case_id'], row['turn']))) for row in rows]
    families, seeds = defaultdict(list), defaultdict(list)
    for outcome in outcomes:
        families[outcome['family']].append(outcome['pass'])
        seeds[str(outcome['seed'])].append(outcome['pass'])
    total = sum(outcome['pass'] for outcome in outcomes)
    groups = lambda values: {key: {'n': len(value), 'pass': sum(value)} for key, value in values.items()}
    gate = (stage == 'live' and total/len(outcomes) >= .95
            and all(sum(value)/len(value) >= .90 for value in [*families.values(), *seeds.values()])
            and not any(outcome['incorrect_changed'] or outcome['unexpected_changes'] for outcome in outcomes)
            and all(outcome['pass'] for outcome in outcomes if outcome['family'] == 'policy'))
    return {**result, 'v6_auditor_sha256': result['auditor_sha256'],
            'auditor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'audit_revision': __doc__,
            'n': len(outcomes), 'pass': total, 'execution_gate': total == len(outcomes), 'candidate_gate': gate,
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
