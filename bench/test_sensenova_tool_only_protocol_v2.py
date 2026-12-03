import copy
import struct
import unittest

from sensenova_tool_only_protocol_v2 import assess_raw


class RawEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"seed": 2101, "temperature": 1, "top_p": 0.95, "top_k": 0, "min_p": 0,
                        "repeat_penalty": 1, "presence_penalty": 0, "max_tokens": 4096}
        params = {key: value for key, value in self.payload.items() if key != "max_tokens"}
        for key in ["temperature", "top_p", "min_p", "repeat_penalty", "presence_penalty"]:
            params[key] = struct.unpack("f", struct.pack("f", params[key]))[0]
        params.update(n_predict=4096, generation_prompt="fixed header", grammar="native grammar")
        self.slot = {"is_processing": False, "prompt": "Original user context", "id_task": 31, "params": params,
                     "generated": "<tool_call>\n<function=action>\n</function>\n</tool_call>"}

    def test_capture_raw_output_and_actual_settings(self):
        result = assess_raw(self.slot, self.payload, "action", True)
        self.assertTrue(result["raw_endpoint_satisfied"])
        self.assertEqual(result["raw_generated_text"], self.slot["generated"])

    def test_false_prose_cannot_disappear_in_native_parsing(self):
        self.slot["generated"] = "The file is missing.\n" + self.slot["generated"]
        self.assertFalse(assess_raw(self.slot, self.payload, "action", True)["raw_endpoint_satisfied"])
        self.assertTrue(assess_raw(self.slot, self.payload, "action", False)["raw_endpoint_satisfied"])

    def test_wrong_raw_call_or_arguments_are_not_credited(self):
        for value in (self.slot["generated"].replace("action", "other"), self.slot["generated"] + " extra", ""):
            candidate = copy.deepcopy(self.slot)
            candidate["generated"] = value
            self.assertFalse(assess_raw(candidate, self.payload, "action", True)["raw_endpoint_satisfied"])

    def test_missing_capture_or_changed_sampler_fails(self):
        for key in ("prompt", "generated", "params"):
            candidate = copy.deepcopy(self.slot)
            candidate.pop(key)
            with self.assertRaises((AssertionError, KeyError)):
                assess_raw(candidate, self.payload, "action", True)
        self.slot["params"]["temperature"] = 0
        with self.assertRaises(AssertionError):
            assess_raw(self.slot, self.payload, "action", True)


if __name__ == "__main__":
    unittest.main()
