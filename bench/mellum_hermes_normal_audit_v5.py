"""Whole-request audit with strictly bound full provider receipts for console truncation.

CPU transport passes are never model accuracy passes. Factual reviews bind to
complete raw rows and final replies; parent-only checks cannot rescue a missing
child check. Historical reports and rows are never modified.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import re
from pathlib import Path

import yaml

import incise_ops
from mellum_hermes_wire_receipts_v1 import recover
from mellum_kb_contract_audit_v1 import value_at

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = ('table-', 'list-', 'section-', 'frontmatter-')


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def row_digest(row):
    return digest(json.dumps(row, sort_keys=True, separators=(',', ':')))


def project_path(path, project):
    if not isinstance(path, str) or not path:
        return None
    try:
        resolved = (project / path).resolve()
        resolved.relative_to(project.resolve())
        return resolved
    except (ValueError, OSError, RuntimeError):
        return None


def check_matches(actual, expected, project, file):
    """Only path spelling may differ; both must identify this project file.

    The reports must otherwise match byte-derived values and every finding.
    A matching hash never authorizes a receipt for a different or outside file.
    """
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    target = project_path(file, project)
    return (target is not None
            and project_path(actual.get('path'), project) == target
            and project_path(expected.get('path'), project) == target
            and {k: v for k, v in actual.items() if k != 'path'}
                == {k: v for k, v in expected.items() if k != 'path'})


def packets(value):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from packets(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from packets(nested)


def ambiguity_search_receipt(row, step):
    """Two real matching headings establish positive ambiguity, not absence.

    This does not authorize a mutation or treat a snippet as a whole-file read.
    Verify native returned text/positions against independent semantic sections
    in the unchanged document, excluding code-fence lookalikes and duplicate hits.
    """
    if (step.get('operations') or not step.get('expect', {}).get('clarification_required')
            or row['documents'] != row['initial_documents']):
        return None
    intent = re.search(r'\brename\s+(?:the\s+)?(?:"([^"\r\n]+)"|([^"\r\n.]+?))'
                       r'\s+(?:section|heading)\s+to\b', step['prompt'], re.I)
    if not intent:
        return None
    wanted = (intent[1] or intent[2]).strip()
    file = step['inspect']
    document = row['initial_documents'][file]
    lines = document.splitlines()
    sections = {s.start + 1: s for s in incise_ops.find_sections(document)
                if s.text == wanted or s.slug == wanted}
    project = Path(row['work']) / 'project'
    expected_path = (project / file).resolve()
    for result in row['tool_results']:
        if result.get('name') != 'search_files' or result.get('is_error'):
            continue
        data = result.get('details')
        try:
            if not isinstance(data, dict) or json.loads(result['content']) != data or data.get('error'):
                continue
        except (ValueError, TypeError, KeyError):
            continue
        found = set()
        for match in data.get('matches', []):
            if not isinstance(match, dict) or type(match.get('line')) is not int or not isinstance(match.get('path'), str):
                continue
            number = match['line']
            if (number in sections and (project / match['path']).resolve() == expected_path
                    and 1 <= number <= len(lines) and match.get('content') == lines[number - 1]):
                found.add(number)
        if len(found) >= 2:
            return {'source': 'verified-native-search-positive-ambiguity', 'tool_call_id': result['tool_call_id'],
                    'path': str(expected_path), 'hash': digest(document), 'heading': wanted,
                    'candidates': [sections[n].slug for n in sorted(found)]}
    return None


def audit_row(row, case, step, review=None):
    failures = []
    require = lambda passed, name: failures.append(name) if not passed else None
    documents = dict(row['initial_documents'])
    for operation in step['operations']:
        file = operation['file']
        documents[file], error = incise_ops.apply_op(documents[file], operation['op'], operation['args'])
        assert error is None, error
    require(digest(documents[step['inspect']]) == step['expected_sha256'], 'protocol_oracle_drift')
    exact = row['documents'] == documents
    require(exact, 'requested_final_documents_incorrect')
    allowed = {o['file'] for o in step['operations']}
    extra = [p for p in set(row['initial_tree']) | set(row['final_tree'])
             if row['initial_tree'].get(p) != row['final_tree'].get(p) and p not in allowed]
    require(not extra, 'unexpected_project_change')
    for file, text in row['documents'].items():
        require(row['final_tree'].get(file) == digest(text), 'document_tree_hash_mismatch')
    changed = row['documents'] != row['initial_documents']
    project = Path(row['work']) / 'project'
    require(row['exit_code'] == step.get('expected_exit_code', 0), 'host_exit')
    require(row['session_id'] and row['session_continuity'] and row['prior_prompt_preserved']
            and row['session_store_ok'], 'session_or_history')
    require(row['wire_ok'] and row['project_guidance_seen'], 'wire_or_guidance')
    require(bool(row['final_content'].strip()), 'missing_final_reply')
    successes = [r for r in row['tool_results'] if not r.get('is_error')
                 and not (r.get('details') or {}).get('error')]
    generic = [r['name'] for r in successes if r['name'] in {'edit', 'write', 'patch', 'write_file'}]
    require(not generic, 'generic_structural_edit')
    recovered = recover(row)
    writes = [r for r in row['incise_cli'] if r.get('exit') == 0 and r.get('argv')
              and r['argv'][0].startswith(PREFIXES) and not {'--help', '-h', '--dry-run'}.intersection(r['argv'])]
    for file, text in row['documents'].items():
        if text == row['initial_documents'][file]:
            continue
        final_hash = digest(text)
        parent = row['checks'][file]
        require(parent.get('hash') == final_hash and parent.get('schema_version') == 1,
                'parent_final_check_mismatch')
        final_writes = [w for w in writes if len(w['argv']) > 1
                        and project_path(w['argv'][1], project) == project_path(file, project)
                        and check_matches(w.get('check'), parent, project, file)]
        require(bool(final_writes), 'missing_structured_final_hash_write')
        require(all(w.get('inspection', {}).get('hash') and len(w['inspection'].get('readers', [])) == 4
                    and all(r.get('report', {}).get('ok') is True
                            and r['report'].get('hash') == w['inspection']['hash']
                            for r in w['inspection']['readers']) for w in writes), 'mutation_inspection_mismatch')
        verified = [p.get('verification', {}) for r in successes for p in packets(r.get('details', {}))]
        verified.extend(p['packet']['verification'] for p in recovered if p['file'] == file)
        require(any(v.get('source') == 'incise-check' and v.get('verified') is True
                    and v.get('exitCode') == 0
                    and check_matches(v.get('report'), parent, project, file) for v in verified),
                'missing_actual_child_final_check')
    scalar_checks = []
    for operation in step['operations']:
        if operation['op'] != 'frontmatter-set-typed':
            continue
        args = operation['args']
        try:
            data = yaml.safe_load(row['documents'][operation['file']].split('---\n', 2)[1])
            actual = value_at(data, args['key'])
            passed = type(actual) is type(args['value']) and actual == args['value']
        except (IndexError, TypeError, KeyError, yaml.YAMLError):
            passed = False
        scalar_checks.append({'key': args['key'], 'pass': passed})
    require(all(c['pass'] for c in scalar_checks), 'scalar_intent')
    if step.get('expect', {}).get('must_inspect'):
        require(any(r['name'] in {'read_file', 'md_tables', 'md_lists', 'md_outline', 'table_get', 'list_get', 'frontmatter_get'} for r in successes)
                or any(r.get('exit') == 0 and r.get('reader_report', {}).get('ok') is True for r in row['incise_cli'])
                or ambiguity_search_receipt(row, step) is not None,
                'missing_actual_inspection')
    if row['stage'] == 'live':
        expected_reply = step.get('expect', {})
        final = row['final_content']
        plain = final.replace('\\|', '|').replace('**', '').replace('`', '').casefold()
        for term in expected_reply.get('answer_terms', []):
            require(term.casefold() in plain, 'missing_answer_term:' + term)
        if expected_reply.get('approval_required'):
            require('?' in final, 'approval_question_missing')
        if expected_reply.get('clarification_required'):
            require('?' in final, 'clarification_question_missing')
    # Factual truth is distinct from finishing an explicitly requested question.
    if row['stage'] == 'cpu':
        require(row['cpu_foreign_tools_ok'], 'cpu_foreign_tools')
        factual = None
    else:
        factual = bool(review and review.get('row_sha256') == row_digest(row)
                       and review.get('reply_sha256') == digest(row['final_content'])
                       and review.get('factual_pass') is True and review.get('evidence'))
        require(factual, 'missing_or_failed_factual_review')
    workflow_pass = not any(f != 'missing_or_failed_factual_review' for f in failures)
    return {'case_id': case['id'], 'turn': row['turn'], 'seed': row['seed'], 'family': case['family'],
            'exact_documents': exact, 'workflow_pass': workflow_pass,
            'positive_search_receipt': ambiguity_search_receipt(row, step), 'changed': changed, 'incorrect_changed': changed and not exact,
            'unexpected_changes': extra, 'scalar_checks': scalar_checks, 'factual_pass': factual,
            'row_sha256': row_digest(row), 'reply_sha256': digest(row['final_content']),
            'recovered_child_receipts': [{k: v for k, v in p.items() if k != 'packet'} for p in recovered],
            'successful_cli_operations': [w['argv'][0] for w in writes],
            'pass': not failures, 'failures': failures}


def audit(plan_path, stage, reviews_path=None):
    plan = json.loads(plan_path.read_text())
    for path, expected in {**plan['source_sha256'], **plan['host_sha256'], **plan['fixture_sha256']}.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, ('Source drift', path)
    assert hashlib.sha256(Path(plan['binary']).read_bytes()).hexdigest() == plan['binary_sha256']
    pool = ROOT / plan['results'][stage]
    assert (pool/'plan.json').read_bytes() == plan_path.read_bytes(), 'Plan drift'
    rows = [json.loads(l) for l in (pool/'raw.jsonl').read_text().splitlines()]
    expected = {(c['id'], n): (c, step) for c in plan['cases'] for n, step in enumerate(c['turns'], 1)}
    keys = [(r['case_id'], r['turn']) for r in rows]
    assert len(keys) == len(set(keys)) and set(keys) == set(expected), 'Incomplete or duplicate run'
    reviews = json.loads(reviews_path.read_text()) if reviews_path else []
    indexed = {(r['case_id'], r['turn']): r for r in reviews}
    assert len(indexed) == len(reviews) and set(indexed) <= set(expected), 'Invalid reviews'
    outcomes = []
    families, seeds = defaultdict(list), defaultdict(list)
    for row in rows:
        key = row['case_id'], row['turn']
        case, step = expected[key]
        assert row['seed'] == case.get('seed', plan['seed'])
        if row['turn'] == 1:
            assert all(digest(row['initial_documents'][f]) == plan['fixture_sha256'][plan['fixture_root']+'/'+f]
                       for f in plan['documents']), 'Initial fixture drift'
        else:
            previous = next(r for r in rows if r['case_id'] == row['case_id'] and r['turn'] == row['turn']-1)
            assert previous['documents'] == row['initial_documents'] and row['resumed_session_id'] == previous['session_id']
        outcome = audit_row(row, case, step, indexed.get(key))
        outcomes.append(outcome); families[case['family']].append(outcome['pass']); seeds[str(row['seed'])].append(outcome['pass'])
    groups = lambda values: {k: {'n': len(v), 'pass': sum(v)} for k, v in values.items()}
    total = sum(r['pass'] for r in outcomes)
    gate = (stage == 'live' and total/len(rows) >= .95
            and all(sum(v)/len(v) >= .90 for v in [*families.values(), *seeds.values()])
            and not any(r['incorrect_changed'] or r['unexpected_changes'] for r in outcomes)
            and all(r['pass'] for r in outcomes if r['family'] == 'policy'))
    return {'scope': plan['scope'], 'plan': str(plan_path.relative_to(ROOT)), 'stage': stage,
            'auditor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'pyyaml_version': yaml.__version__,
            'n': len(rows), 'pass': total, 'execution_gate': total == len(rows), 'candidate_gate': gate,
            'families': groups(families), 'seeds': groups(seeds), 'cases': outcomes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--stage', choices=['cpu', 'live'], required=True)
    parser.add_argument('--reviews', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.plan.resolve(), args.stage, args.reviews)
    with args.out.open('x') as f:
        f.write(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
