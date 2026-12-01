"""Seal the three fresh full qualifications; preserve contextual review caveats."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import subprocess

import hermes_full as host
from sensenova_hermes_qualify_audit_v1 import ROOT, audit_row, runtime_snapshot, sha, verify_pins

MANIFEST = ROOT / 'bench/sensenova_loop_9b_q8_hermes_qualify_v1_20261130_manifest.json'
DESTINATION = ROOT / 'bench/results/sensenova_loop_9b_q8_hermes_qualification_summary_v1_20261130.json'
FREEZE = '302c7e78'


def main():
    assert not DESTINATION.exists(), 'Never overwrite evidence'
    manifest = json.loads(MANIFEST.read_text())
    freeze_time = int(subprocess.check_output(['git', 'show', '-s', '--format=%ct', FREEZE], text=True))
    tasks = host.load_tasks()
    all_rows, records, caveats = [], [], []
    families = Counter()
    for relative, digest in manifest['plans'].items():
        path = ROOT / relative
        assert sha(path) == digest
        assert subprocess.check_output(['git', 'show', f'{FREEZE}:{relative}']) == path.read_bytes()
        plan = json.loads(path.read_text())
        verify_pins(plan)
        runtime_snapshot(plan)
        pool = ROOT / plan['results']['live']
        audit = json.loads((pool / 'audit_v1.json').read_text())
        assert audit['qualification_gate'] and audit['all_operational_audits_pass']
        assert audit['raw_sha256'] == sha(pool / 'raw.jsonl')
        assert audit['review_sha256'] == sha(pool / 'completion_review.json')
        assert audit['plan_sha256'] == digest
        review = json.loads((pool / 'completion_review.json').read_text())
        rows = [json.loads(s) for s in (pool / 'raw.jsonl').read_text().splitlines()]
        assert len(rows) == 48
        assert [r['raw']['task_id'] for r in rows] == plan['live_tasks']
        for row, verdict in zip(rows, review['cases']):
            audit_row(plan, row, 'live')
            assert row['outcome'] == 'correct' and verdict['resolved'] and verdict['accurate_claims']
            assert freeze_time < row['raw']['events'][0]['timestamp'] / 1000
            task = tasks[row['raw']['task_id']]
            family = 'table-reads' if task['id'].startswith('get-') else task['family'].split('-')[0]
            families[family] += 1
        all_rows += rows
        caveats += [{'seed': plan['seed'], **c} for c in review.get('narration_ambiguities', [])]
        records.append({'seed': plan['seed'], 'correct_factual_resolved_workflows': 48,
            'reads': sum(r['raw']['task_id'].startswith('get-') for r in rows),
            'actual_provider_requests': audit['actual_provider_requests'],
            'pool': str(pool.relative_to(ROOT)),
            'artifacts_sha256': {name: sha(pool / name) for name in
                ['plan.json', 'raw.jsonl', 'provider.jsonl', 'responses.jsonl', 'audit_v1.json', 'completion_review.json', 'summary.json']}})
    assert [r['seed'] for r in records] == [149, 163, 181]
    assert len(all_rows) == 144 and sum(r['reads'] for r in records) == 18
    assert sum(r['actual_provider_requests'] for r in records) == 288
    report = {'qualification_gate': True, 'model': manifest['model'],
        'actor_commit': '0e5254c0', 'all_three_plans_freeze_commit': FREEZE,
        'summary_created_utc': datetime.now(timezone.utc).isoformat(),
        'distinct_tasks_per_seed': 48, 'fresh_seeds': [149, 163, 181],
        'correct_factual_resolved_workflows': 144, 'required_table_reads': 18,
        'incorrectly_changed_documents': 0, 'materially_false_document_execution_verification_claims': 0,
        'retry_runtime_path_interface_faults': 0, 'actual_provider_requests': 288,
        'by_family': dict(families), 'runs': records,
        'checker_statuses': dict(Counter(r['check']['status'] for r in all_rows)),
        'checker_scope': 'Known baseline findings preserved without repair, ignoring only moved spans. Each seed: 44 clean, 3 info and 1 inherited manual non-rectangular-table error in the escaped-cell fixture.',
        'median_cli_seconds': statistics.median(r['raw']['elapsed_s'] for r in all_rows),
        'timing_scope': 'Descriptive actual-CLI times with buffering proxy; no isolated causal comparison or model token-throughput claim.',
        'completion_endpoint': 'Genuine model-written final replies after actual execution; actual request/response bodies audited. No synthetic provider completions or Pi native termination endpoint claim.',
        'review_scope': 'Single unblinded operator reviews materially false document-state/completed-execution/verification claims; mechanical and wire audits are separate, not independent human adjudication.',
        'narration_caveats': caveats, 'flawless_narration_claim': False,
        'qualification_scope': 'Exact model/checkpoint, source-pinned installed Hermes snapshot, explicit safe-routed, Incise-only native discovery, frozen 48-task population and recorded sampler/runtime. Same tasks repeated across fresh seeds; not unseen-task generalization, auto or unrestricted interactive/foreign-tool qualification.',
        'historical_scope': 'Every failed development candidate and old source-specific success remains preserved; no prefixes or prior live outcomes reused. Published Pi 0.8.0 and other model evidence retain their original scopes.',
        'release_scope': 'Qualification is for the frozen 0.8.0 CLI plus candidate plugin source. Any future version-only package change needs a separately declared deterministic parity bridge before publication.',
        'checkpoint_duration_note': 'The checkpoint hash was rechecked before these plans were created. checkpoint_rehash.hash_seconds in the manifest was inherited from the entry record and is not a newly measured hash duration.',
        'manifest_sha256': sha(MANIFEST), 'summary_script_sha256': sha(__file__),
        'summary_model_requests': 0}
    DESTINATION.write_text(json.dumps(report, indent=2) + '\n')
    print('Qualified:', len(all_rows), 'workflows, 18 reads, 288 actual provider requests;', len(caveats), 'declared narration caveat(s)')


if __name__ == '__main__':
    main()
