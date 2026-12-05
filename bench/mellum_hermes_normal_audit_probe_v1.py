"""Fault-inject one actual CPU CLI record to test the normal-tool auditor."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from mellum_hermes_normal_audit_v1 import audit_row, row_digest, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    pool = Path(plan['results']['cpu'])
    row = json.loads((pool/'raw.jsonl').read_text().splitlines()[0])
    case = next(c for c in plan['cases'] if c['id'] == row['case_id'])
    step = case['turns'][row['turn']-1]
    assert audit_row(row, case, step)['pass']
    probes = []

    def probe(name, mutate, expected):
        modified = copy.deepcopy(row)
        mutate(modified)
        result = audit_row(modified, case, step)
        assert not result['pass'] and expected in result['failures'], result
        probes.append({'probe': name, 'caught_by': expected})

    probe('Missing child check despite parent/observer checks',
          lambda r: [t.update(details={}) for t in r['tool_results']], 'missing_actual_child_final_check')
    probe('Correct bytes without actual structured mutation',
          lambda r: r.update(incise_cli=[]), 'missing_structured_final_hash_write')
    probe('Successful generic structural edit',
          lambda r: r['tool_results'].append({'name': 'write_file', 'details': {}, 'is_error': False}),
          'generic_structural_edit')
    probe('Unchanged file with incomplete request',
          lambda r: r['documents'].update({'atlas.md': r['initial_documents']['atlas.md']}),
          'requested_final_documents_incorrect')
    probe('Extra file despite correct requested file',
          lambda r: r['final_tree'].update({'extra.txt': '0'*64}), 'unexpected_project_change')
    probe('Mutation inspection has mismatched reader hashes',
          lambda r: [w['inspection'].update(hash='0'*64) for w in r['incise_cli'] if w.get('inspection')],
          'mutation_inspection_mismatch')
    modified = copy.deepcopy(row)
    modified['stage'] = 'live'
    review = {'row_sha256': row_digest(modified), 'reply_sha256': digest(modified['final_content']),
              'factual_pass': True, 'evidence': 'Fault probe only; scripted reply accurately labelled.'}
    assert audit_row(modified, case, step, review)['pass']
    modified['final_content'] = 'False clean claim'
    assert 'missing_or_failed_factual_review' in audit_row(modified, case, step, review)['failures']
    probes.append({'probe': 'Changed reply invalidates original factual review',
                   'caught_by': 'missing_or_failed_factual_review'})
    files = [Path(__file__), Path(__file__).with_name('mellum_hermes_normal_audit_v1.py')]
    report = {'scope': 'Fault probes of actual scripted CLI record; zero model inference.',
              'source_sha256': {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
              'input_row_sha256': row_digest(row), 'fault_probes': probes}
    with args.out.open('x') as f:
        f.write(json.dumps(report, indent=2)+'\n')
    print(len(probes), 'fault probes caught')


if __name__ == '__main__':
    main()
