"""Record deterministic evidence and a strictly Hermes-only Pi source bridge."""
from pathlib import Path
import datetime
import hashlib
import json
import shutil
import sys

root = Path.cwd()
out = Path(__file__).resolve().parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
sys.path.insert(0, str(root / 'bench'))
import mellum_kb_audit_v5

planpath = Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')
plan = read(planpath)
assert len(plan['source_sha256']) == 138
assert all(sha(p) == h for p, h in plan['source_sha256'].items())
assert not any(p.startswith('plugins/hermes/') for p in plan['source_sha256'])
assert sha(plan['binary']) == plan['binary_sha256']
pool = Path(plan['results_dir'])
rechecked = mellum_kb_audit_v5.audit(planpath.resolve(), pool / 'manual-reply-reviews.json')
assert rechecked['candidate_gate'] and rechecked['regraded_trials'] == rechecked['pass'] == 72
assert read(pool / 'verification.json')['candidate_gate']
assert read(pool / 'contract-verification.json')['contract_gate']
shutil.copyfile('/private/tmp/incise-mellum-exact-patch-tests-v1.log', out / 'hermes-tests-v1.log')
log = (out / 'hermes-tests-v1.log').read_text()
assert log.rstrip().endswith('all checks passed.')
assert sum(line.startswith('  ok ') for line in log.splitlines()) == 1213
native = read(out / 'native-reproduction.json')
assert native['guarded_file_unchanged'] and not native['file_guards_stubbed']
source = {p: sha(p) for p in ['plugins/hermes/markdown_guard.py',
    'plugins/hermes/safe_routed.py', 'plugins/hermes/test_plugin.py']}
assert native['source_sha256'] == source
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'benchmark_impact': 'Composition-wide live Hermes remeasurement required. New refusal branches affect all Mellum generic Markdown patches; targeted recovery is entry only. Pi has no model-facing effect: all138 Pi source inputs, fixtures, workers, SDK inputs and B1 are byte-identical and the existing full72 grader passes unchanged.',
    'scope': 'Mellum explicit safe-routed only. No SenseNova or default-model behavior change. Exact narrow prose replace mode stays available; unprovable Markdown locators refuse before fuzzy native matching. Opaque non-replace patch modes are blocked for Mellum, including code V4A; exact replace mode for code remains unchanged. No new-file bootstrap write change.',
    'hermes_assertions': 1213, 'hermes_process_exit': 0,
    'native_reproduction_sha256': sha(out / 'native-reproduction.json'),
    'native_strategy_reproduced': native['native_fuzzy_strategy'],
    'source_sha256': source, 'binary_sha256': sha(plan['binary']),
    'pi_bridge': {'plan': str(planpath), 'plan_sha256': sha(planpath),
        'source_inputs_verified': 138, 'actual_workflows_retained': 72,
        'reviewed_passes': 72, 'raw_workflow_passes': 70, 'declared_adjudications': 2,
        'new_model_calls': 0, 'unchanged_grader_pass': True,
        'source_sha256': plan['source_sha256'],
        'historical_evidence_sha256': {str(pool / p): sha(pool / p) for p in [
            'raw.jsonl', 'closeout.json', 'manual-reply-reviews.json',
            'verification.json', 'contract-verification.json']},
        'limitation': 'Retains Pi Studio component only, not Hermes or full original/fresh qualification.'},
    'historical_hermes55': 'Failed after4passes on scoped-identity--s4; retained, never counted as qualified. Old future protocols H56/H57 and aggregate recipev2 still refer to failed source/entry and cannot qualify this repair.',
    'actual_model_calls': 0, 'candidate_gate': False,
    'operator_correction': 'Initial evidence producer expected n rather than the existing Pi grader regraded_trials field. It failed before writing a report. Corrected producer verifies the same existing72 rows; no model trial rerun or grader change.',
    'producer_sha256': sha(__file__),
}
with (out / 'verification.json').open('x') as handle:
    json.dump(report, handle, indent=2)
    handle.write('\n')
print(json.dumps({'hermes_assertions': 1213, 'pi_source_inputs_unchanged': 138,
                  'pi_studio_reviewed_passes_retained': 72, 'candidate_gate': False}))
