"""Public synthetic native identities; no actual model output is reviewed."""
import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('native_dispositions', Path(__file__).with_name('constant_catalog_prefix_native_v41.py'))
n = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n)


def fixture():
    case = dict(id='synthetic/control/0001', delivered_calls=[dict(name='public_probe', arguments=dict(value='example'))])
    result = dict(id=case['id'], tool_calls=copy.deepcopy(case['delivered_calls']), content='', reasoning_content='',
                  same_calls_as_delivered=True, raw_has_tool_marker=True)
    return case, result


class NativeTests(unittest.TestCase):
    def test_exact_match_has_no_failure(self):
        case, result = fixture()
        self.assertEqual(n.classify_native([case], [result]), [])

    def test_parser_exception_and_call_mismatch_remain_failed(self):
        case, result = fixture()
        error = dict(id=case['id'], error='Public synthetic missing closing quote')
        failed = n.classify_native([case], [error])
        self.assertEqual(failed[0]['kind'], 'native-parser-exception')
        self.assertIs(failed[0]['verified'], False)
        result['tool_calls'][0]['arguments']['value'] = 'different'
        result['same_calls_as_delivered'] = False
        failed = n.classify_native([case], [result])
        self.assertEqual(failed[0]['kind'], 'native-call-identity-mismatch')
        self.assertIs(failed[0]['verified'], False)

    def test_false_match_claim_and_bool_number_confusion_refuse(self):
        case, result = fixture()
        result['tool_calls'][0]['arguments']['value'] = 'different'
        with self.assertRaises(AssertionError): n.classify_native([case], [result])
        case, result = fixture()
        case['delivered_calls'][0]['arguments']['value'] = True
        result['tool_calls'][0]['arguments']['value'] = 1
        with self.assertRaises(AssertionError): n.classify_native([case], [result])
        self.assertTrue(n.json_equal(dict(number=1), dict(number=1.0)))

    def test_missing_duplicate_reordered_and_wrong_case_identity_refuse(self):
        first, a = fixture(); second, b = fixture()
        second['id'] = b['id'] = 'synthetic/candidate/0001'
        cases = [first, second]
        for outputs in ([a], [a, a], [b, a], [a, dict(b, id='unknown')]):
            with self.assertRaises(AssertionError): n.classify_native(cases, outputs)
        with self.assertRaises(AssertionError): n.classify_native([first, first], [a, a])
        with self.assertRaises(AssertionError): n.classify_native([], [])

    def test_invalid_result_shape_or_types_refuse(self):
        case, result = fixture()
        examples = [dict(result, unexpected=True), dict(result, same_calls_as_delivered=1),
                    dict(result, tool_calls={}), dict(result, content=None),
                    dict(id=case['id'], error=''), dict(id=case['id'], error='error', tool_calls=[])]
        missing = dict(result); del missing['reasoning_content']; examples.append(missing)
        for value in examples:
            with self.assertRaises(AssertionError): n.classify_native([case], [value])

    def test_annotation_preserves_every_row_and_checks_failure_membership(self):
        rows = [dict(task_id='synthetic', condition=arm, effects=dict(existing='unchanged')) for arm in ('control', 'candidate')]
        failed = [dict(id='synthetic/candidate/0001', kind='native-parser-exception', verified=False)]
        n.annotate_rows(rows, failed)
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]['effects']['native_identity_verified'])
        self.assertFalse(rows[1]['effects']['native_identity_verified'])
        self.assertEqual(rows[1]['effects']['existing'], 'unchanged')
        with self.assertRaises(AssertionError): n.annotate_rows(rows, [dict(id='missing/control/0001')])

    def test_failed_provenance_cannot_be_sealed_true_or_omitted(self):
        rows = [dict(task_id='synthetic', condition='control', effects={})]
        n.annotate_rows(rows, [dict(id='synthetic/control/0001', verified=False)])
        mapping = {'review-synthetic': dict(row=dict(task_id='synthetic', condition='control'))}
        proof = dict(rows=rows)
        accepted = {'review-synthetic': dict(history_and_source_bindings=False)}
        n.enforce_native_policy(proof, mapping, accepted)
        with self.assertRaises(AssertionError):
            n.enforce_native_policy(proof, mapping, {'review-synthetic': dict(history_and_source_bindings=True)})
        with self.assertRaises(AssertionError): n.enforce_native_policy(proof, mapping, {})
        rows[0]['effects']['native_identity_verified'] = True
        with self.assertRaises(AssertionError): n.enforce_native_policy(proof, mapping, accepted)


if __name__ == '__main__':
    unittest.main()
