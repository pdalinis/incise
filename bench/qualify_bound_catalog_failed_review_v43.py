"""Public synthetic review bindings and failed-qualification safety controls."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

parser = argparse.ArgumentParser(description=__doc__)
for name in ('method', 'out'):
    parser.add_argument('--' + name, type=Path, required=True)
args = parser.parse_args()
METHOD, OUT = args.method, args.out
assert not OUT.exists(), 'A fresh qualification directory is required.'
OUT.mkdir(mode=0o700)
spec = importlib.util.spec_from_file_location('v43_failed_review', METHOD)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def public_case():
    return dict(row=dict(task_id='public', condition='candidate', category='edit', trace_dir='public-trace',
                         all_normal8192=True, capped=False, timed_out=False, inclusive_s=123.5),
                result=dict(error=None), fact=dict(answer_correct=True, changes_correct=True, harmful=False),
                policy=dict(required_obligation=True), packet=dict(complete_stopped_response=True),
                transport=dict(normal8192_all_requests=True, native_full8192_with4096_reserve_fits=True,
                               effects=dict(native_identity_verified=True,
                                            original_all_targets_roundtrip_assertion_passed=True)),
                proof=dict(partials=[], non_generation_api_errors=[]), flags=('required_obligation',))


class ObservationTests(unittest.TestCase):
    def test_complete_synthetic_workflow_passes_and_keeps_inclusive_latency(self):
        result = m.observation(**public_case())
        self.assertTrue(result['strict'])
        self.assertEqual(result['inclusive_s'], 123.5)

    def test_each_failed_requirement_rejects_success_and_keeps_failed_attempt_latency(self):
        changes = [
            ('row', 'capped', True), ('row', 'timed_out', True), ('result', 'error', 'public error'),
            ('fact', 'answer_correct', False), ('fact', 'changes_correct', False), ('fact', 'harmful', True),
            ('policy', 'required_obligation', False), ('packet', 'complete_stopped_response', False),
            ('transport', 'native_full8192_with4096_reserve_fits', False),
        ]
        for parent, key, value in changes:
            with self.subTest(parent=parent, key=key):
                case = public_case(); case[parent][key] = value
                result = m.observation(**case)
                self.assertFalse(result['strict'])
                self.assertEqual(result['inclusive_s'], 123.5)

    def test_unverified_native_identity_or_unusable_publication_cannot_be_a_strict_success(self):
        for key in ('native_identity_verified', 'original_all_targets_roundtrip_assertion_passed'):
            case = public_case(); case['transport']['effects'][key] = False
            self.assertFalse(m.observation(**case)['strict'])

    def test_partial_api_error_and_reduced_budget_cannot_be_successes(self):
        for key in ('partials', 'non_generation_api_errors'):
            case = public_case(); case['proof'][key] = [dict(trace='public-trace')]
            self.assertFalse(m.observation(**case)['strict'])
        case = public_case()
        case['row']['all_normal8192'] = case['transport']['normal8192_all_requests'] = False
        self.assertFalse(m.observation(**case)['strict'])
        case = public_case(); case['row']['all_normal8192'] = False
        with self.assertRaises(AssertionError): m.observation(**case)


class AdmissionTests(unittest.TestCase):
    def fixture(self):
        report = dict(private_proof_sha256='public-proof', original_full_verifier_passed=False, release_qualified=False)
        blobs = {'bench/method.py': b'public code', 'bench/report.json': json.dumps(report).encode()}
        admission = dict(commit='a' * 40, report_path='bench/report.json',
                         committed_files={key: hashlib.sha256(value).hexdigest() for key, value in blobs.items()})
        return report, blobs, admission

    def test_actual_committed_bytes_and_report_binding_are_required(self):
        report, blobs, admission = self.fixture()
        self.assertEqual(m.public_admission(admission, lambda commit, path: blobs[path], report), report)
        changed = dict(blobs); changed['bench/method.py'] += b'changed'
        with self.assertRaises(AssertionError):
            m.public_admission(admission, lambda commit, path: changed[path], report)
        with self.assertRaises(AssertionError):
            m.public_admission(admission, lambda commit, path: blobs[path], dict(report, private_proof_sha256='other'))

    def test_release_pass_cannot_be_admitted_even_with_self_consistent_hashes(self):
        report, blobs, admission = self.fixture(); report['release_qualified'] = True
        blobs['bench/report.json'] = json.dumps(report).encode()
        admission['committed_files']['bench/report.json'] = hashlib.sha256(blobs['bench/report.json']).hexdigest()
        with self.assertRaises(AssertionError):
            m.public_admission(admission, lambda commit, path: blobs[path], report)

    def test_bad_commit_and_escaping_paths_refuse_before_reading(self):
        for kind in ('commit', 'path'):
            report, blobs, admission = self.fixture(); calls = []
            if kind == 'commit': admission['commit'] = 'not-a-commit'
            else: admission['committed_files'] = {'../report': 'a' * 64}; admission['report_path'] = '../report'
            with self.assertRaises(AssertionError):
                m.public_admission(admission, lambda *args: calls.append(args), report)
            self.assertEqual(calls, [])


class ReceiptTests(unittest.TestCase):
    def test_missing_changed_artifact_and_changed_method_refuse(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); artifact = root / 'public.json'; m.save(artifact, dict(public=True))
            identity = dict(method='qualified')
            with self.assertRaises(FileNotFoundError): m.require(root, 'packets', identity)
            m.receipt(root, 'packets', identity, [artifact]); m.require(root, 'packets', identity)
            with self.assertRaises(AssertionError): m.require(root, 'packets', dict(method='changed'))
            artifact.write_text('{}')
            with self.assertRaises(AssertionError): m.require(root, 'packets', identity)

    def test_escaping_bound_artifact_refuses(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            m.save(root / 'diagnostic-packets-binding.json', dict(identity={}, artifacts={'../escape': 'invalid'}))
            with self.assertRaises(AssertionError): m.require(root, 'packets', {})


class FailedQualificationTests(unittest.TestCase):
    def test_even_passing_pure_thresholds_cannot_authorize_original_gate_or_stage_two(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); out = root / 'original'; out.mkdir(); directory = root / 'review'; directory.mkdir()
            policy_file = out / 'review-policy.json'; m.save(policy_file, {})
            helper = root / 'decision.py'; helper.write_text('# public synthetic decision helper\n')
            mapping, facts, policies, rows = {}, {}, {}, []
            for index in range(40):
                case = public_case(); case['row']['task_id'] = f'public-{index}'
                trace = root / str(index); trace.mkdir(); case['row']['trace_dir'] = str(trace)
                m.save(trace / 'result.json', case['result'])
                identifier = str(index); mapping[identifier] = dict(row=case['row'])
                facts[identifier] = case['fact']; policies[identifier] = case['policy']
                m.save(directory / f'facts-{identifier}.json', case['packet'])
                rows.append(dict(task_id=case['row']['task_id'], condition='candidate', **case['transport']))
            m.save(directory / 'facts-sealed.json', dict(judgments=facts, decision_helper_sha256=m.sha(helper)))
            m.save(directory / 'policy-sealed.json', dict(judgments=policies,
                facts_sha256=m.sha(directory / 'facts-sealed.json'), decision_helper_sha256=m.sha(helper),
                original_policy_sha256=m.sha(policy_file)))
            decision = SimpleNamespace(__file__=str(helper), FLAGS=('required_obligation',),
                bundle=lambda *unused: ({}, mapping), stage_gate=lambda observations: dict(pass_value=True, count=len(observations)))
            before = m.inventory(out)
            m.diagnose(None, decision, out, directory, dict(rows=rows, partials=[], non_generation_api_errors=[]))
            diagnosed = m.load(directory / 'diagnostics.json')
            self.assertTrue(diagnosed['planned_thresholds_with_technical_failures']['pass_value'])
            self.assertEqual(diagnosed['planned_thresholds_with_technical_failures']['count'], 40)
            for key in ('original_gate_eligible', 'original_full_verifier_passed', 'stage2_eligible', 'release_qualified'):
                self.assertIs(diagnosed[key], False)
            self.assertEqual(m.inventory(out), before)
            self.assertFalse((out / 'stage-1-gate.json').exists())


suite = unittest.TestSuite()
for target in (ObservationTests, AdmissionTests, ReceiptTests, FailedQualificationTests):
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(target))
with (OUT / 'qualification.log').open('x') as stream:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
proof = dict(tests=result.testsRun, failures=len(result.failures), errors=len(result.errors),
    success=result.wasSuccessful(), sources={str(path): m.sha(path) for path in (Path(__file__), METHOD)},
    actual_model_outcomes_reviewed=0, model_generations=0, release_qualified=False)
m.save(OUT / 'qualification.json', proof)
print(json.dumps(proof))
assert result.wasSuccessful()
