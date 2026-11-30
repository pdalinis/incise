"""Record V41's actual calendar stop without opening model outcomes."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path('/private/tmp/incise-lfm3-constant-catalog-system-refs-v40-20261123')
POOL = Path('/private/tmp/incise-constant-catalog-original-v41-live-v1')
DEST = Path('/private/tmp/incise-constant-catalog-original-v41-closure-v1')
sys.path.insert(0, str(ROOT/'bench'))
import constant_catalog_original_live_v41 as study


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def main():
    assert not DEST.exists()
    assert sha(POOL/'manifest.json') == 'd9e9f7db9c6b5c77e8168358bc03bd5a61a185d493b6b26953aad94d72c9d2c3'
    assert not (POOL/'stage-1.json').exists()
    assert subprocess.check_output(['git', 'rev-parse', '--short=8', 'HEAD'], cwd=ROOT, text=True).strip() == 'ad92b33b'
    try:
        study.verify_frozen(POOL)
    except AssertionError as error:
        assert str(error) == 'Frozen local day changed'
        guard_error = str(error)
    else:
        raise AssertionError('The original date guard unexpectedly admitted this pool')
    _, slots = study.model_guard()
    assert len(slots) == 1 and slots[0]['is_processing'] is False
    progress, manifest = load(POOL/'progress.json'), load(POOL/'manifest.json')
    work = Path(manifest['work'])
    _, pack = study.intake.load_prepared(work)
    expected = [(task['id'], arm) for n, task in enumerate(pack['tasks'])
                for arm in (('candidate', 'control') if (n+1) % 2 else ('control', 'candidate'))]
    rows = {}
    for path in (POOL/'stage-1').rglob('collection-row.json'):
        row = load(path)
        key = row['task_id'], row['condition']
        assert key not in rows
        rows[key] = path, row
    assert len(rows) == 36 and set(rows) == set(expected[:36]) and progress['completed'] == 35
    for key in expected[:36]:
        path, row = rows[key]
        trace = path.parent
        result, cleanup, request = [load(trace/name) for name in ('result.json', 'cleanup.json', 'input.json')]
        assert row['mode'] == 'live' and row['seed'] == 2417 and cleanup['idle'] is True
        assert result['cpu_scripted'] is False and result['scripted_prefix_requests'] == 0
        assert result['model_requests'] == result['recorded_requests'] == row['model_requests'] == row['recorded_requests']
        assert request['mode'] == 'live' and request['endpoint'] == 'http://127.0.0.1:8082/v1'
        assert not any(key in request for key in ('mockCalls', 'prefixCalls', 'prefixCount', 'rubric', 'goldens', 'expected_files', 'tasks'))
    assert sum(rows[key][1]['model_requests'] for key in expected[:35]) == progress['model_requests'] == 650
    assert sum(value[1]['model_requests'] for value in rows.values()) == 674
    files = []
    for folder in (POOL, work/'snapshot'):
        for path in folder.rglob('*'):
            assert not path.is_symlink()
            if path.is_file():
                files.append(path)
    files += [work/name for name in ('tasks.json', 'snapshot-manifest.json', 'intake-seal.json', 'intake-refresh-v19.json')]
    log = Path('/private/tmp/incise-constant-catalog-original-v41-collect-stage1-v1.log')
    files.append(log)
    inventory = {str(path): sha(path) for path in sorted(set(files))}
    digest = hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    DEST.mkdir(mode=0o700)

    def save(name, data):
        with (DEST/name).open('x') as stream:
            json.dump(data, stream, indent=2, allow_nan=False)
            stream.write('\n')

    save('raw-file-inventory.json', inventory)
    save('captured-row-bindings.json', {'rows': [dict(ordinal=i+1, collection_row_path=str(rows[key][0]),
         collection_row_sha256=sha(rows[key][0]), post_attempt_frozen_checks_completed=i < 35)
         for i, key in enumerate(expected[:36])]})
    save('slots-after-stop.json', slots)
    proof = dict(schema_version=41, study='lfm3-constant-catalog-original-v41',
        closed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        actual_local_day=subprocess.check_output(['date', '+%F'], text=True).strip(),
        recorded_intake_day=load(work/'intake-refresh-v19.json')['new_date'],
        closure_script_sha256=sha(__file__), collector_terminal_exit_code=1,
        stop_reason=guard_error, frozen_root_head='ad92b33b', frozen_manifest_sha256=sha(POOL/'manifest.json'),
        original_noncalendar_admission_checks_revalidated=True, current_owned_runtime_idle=True,
        review_environment='Recorded LANG/PATH reproduced explicitly; actual current calendar retained. No collector setting, source, evidence or model runtime changed.',
        review_environment_difference_proof_sha256=sha('/private/tmp/incise-v41-closure-environment-v1.json'),
        model_attempts_captured=36, attempts_with_all_original_post_checks=35, attempts_unstarted=4,
        actual_model_requests=674, requests_in_postchecked_attempts=650,
        worker_failure_files=len(list(POOL.rglob('worker-failure.json'))), complete_cohort_exists=False,
        all_captured_attempts_idle_cleanup=True, captured_rows_match_fixed_population_prefix=True,
        scripted_or_prefixed_attempts=0, raw_evidence_files=len(inventory), raw_evidence_sha256=digest,
        private_inventory_sha256=sha(DEST/'raw-file-inventory.json'),
        private_row_bindings_sha256=sha(DEST/'captured-row-bindings.json'), collector_log_sha256=sha(log),
        review_status='No factual/policy/answer/call/efficacy review. Native/parser/source/checkpoint/effect evidence still unaudited. Full40 historical admission remains ineligible.',
        support_claims_changed=False, release_qualified=False, product_promoted=False, stage2_authorized=False)
    save('closure-proof.json', proof)
    print(json.dumps(proof, indent=2))


if __name__ == '__main__':
    main()
