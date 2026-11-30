import copy
from pathlib import Path
from types import SimpleNamespace
import unittest

import lfm3_sampling_control as control


class SamplingTests(unittest.TestCase):
    def test_sampling_bundles_differ_only_in_preregistered_knobs(self):
        left, right = control.settings("original"), control.settings("recommended")
        self.assertEqual({k for k in left if left[k] != right[k]}, {"temperature", "top_k", "repeat_penalty"})
        self.assertEqual(left["repeat_last_n"], 64)
        self.assertEqual(right["temperature"], 0.1)

    def test_injection_builds_real_requests_and_restores_collector_even_after_failure(self):
        original = control.diagnostic.original.SAMPLING
        args = SimpleNamespace(endpoint="http://127.0.0.1:8082/v1")
        task = control.diagnostic.load_tasks()[0]
        with self.assertRaisesRegex(RuntimeError, "test failure"):
            with control.sampling_condition("recommended"):
                request = control.diagnostic.worker_request(args, Path("/tmp/probe"), task, "standard", 303)
                self.assertEqual(request["model"]["samplingParams"]["top_k"], 50)
                self.assertEqual(request["maxTurns"], 8)
                raise RuntimeError("test failure")
        self.assertIs(control.diagnostic.original.SAMPLING, original)

    def test_paired_request_check_rejects_changed_prompt_or_tool_definitions(self):
        left = {"messages": [{"role": "user", "content": "exact prompt"}], "tools": [{"name": "edit"}], **control.settings("original")}
        right = {**copy.deepcopy(left), **control.settings("recommended")}
        self.assertTrue(control.compare_pair(left, right))
        right["messages"][0]["content"] = "changed"
        self.assertFalse(control.compare_pair(left, right))

    def test_fresh_setting_values_are_not_mutated_by_callers(self):
        first = control.settings("original")
        first["chat_template_kwargs"]["enable_thinking"] = False
        self.assertTrue(control.settings("recommended")["chat_template_kwargs"]["enable_thinking"])


if __name__ == "__main__":
    unittest.main()
