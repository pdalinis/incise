import copy
import io
import json
import struct
import unittest
import urllib.error
from unittest.mock import patch

from sensenova_tool_only_host_observer_v2 import ELIGIBLE, capture, sampling_matches


class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"seed": 2131, "temperature": 1, "top_p": .95, "top_k": 0, "min_p": 0,
                        "repeat_penalty": 1, "presence_penalty": 0, "max_tokens": 4096,
                        "chat_template_kwargs": {"enable_thinking": False}, "tool_choice": "auto"}
        self.plan = {"endpoint": "http://127.0.0.1:1/v1", "strict_tool_only": True,
                     "sampling": {key: self.payload[key] for key in ["temperature", "top_p", "top_k", "min_p", "repeat_penalty", "presence_penalty", "chat_template_kwargs"]}}
        params = {key: self.payload[key] for key in ["seed", "temperature", "top_p", "top_k", "min_p", "repeat_penalty", "presence_penalty"]}
        params = {key: value if key in {"seed", "top_k"} else struct.unpack("f", struct.pack("f", value))[0] for key, value in params.items()}
        params.update(n_predict=4096, grammar="", generation_prompt="fixed header")
        self.slot = {"id_task": 5, "is_processing": False, "params": params, "prompt": "Original user", "generated": "Ordinary answer"}

    def test_only_the_declared_selected_flag_is_accepted(self):
        self.assertTrue(sampling_matches(self.payload, self.plan))
        selected = copy.deepcopy(self.payload)
        selected["tool_choice"] = {"type": "function", "function": {"name": "section_append_target"}}
        self.assertFalse(sampling_matches(selected, self.plan))
        selected["chat_template_kwargs"]["incise_tool_only"] = True
        self.assertTrue(sampling_matches(selected, self.plan))
        selected["chat_template_kwargs"]["extra"] = "unexpected"
        self.assertFalse(sampling_matches(selected, self.plan))

    def test_new_write_flags_remain_exact_and_unbound_actions_are_rejected(self):
        for name in ["frontmatter_set_integer", "table_delete_row_target", "list_remove_target", "section_rename_target"]:
            payload = copy.deepcopy(self.payload)
            payload["tool_choice"] = {"type": "function", "function": {"name": name}}
            self.assertIn(name, ELIGIBLE)
            self.assertFalse(sampling_matches(payload, self.plan))
            payload["chat_template_kwargs"]["incise_tool_only"] = True
            self.assertTrue(sampling_matches(payload, self.plan))
            payload["top_p"] = .9
            self.assertFalse(sampling_matches(payload, self.plan))
        for name in ["read", "frontmatter_edit", "list_readback_target"]:
            payload = copy.deepcopy(self.payload)
            payload["tool_choice"] = {"type": "function", "function": {"name": name}}
            payload["chat_template_kwargs"]["incise_tool_only"] = True
            self.assertFalse(sampling_matches(payload, self.plan))

    def test_ordinary_unconstrained_generation_is_retained(self):
        record = {"payload": self.payload}
        with patch("sensenova_tool_only_host_observer_v2.urllib.request.urlopen", return_value=io.BytesIO(json.dumps([self.slot]).encode())):
            capture(record, self.plan)
        self.assertTrue(record["native_capture_ok"])
        self.assertEqual(record["native_slots"][0]["generated"], "Ordinary answer")

    def test_strict_raw_prose_is_retained_and_fails(self):
        self.payload["tool_choice"] = {"type": "function", "function": {"name": "section_append_target"}}
        self.payload["chat_template_kwargs"]["incise_tool_only"] = True
        self.slot["params"]["grammar"] = "strict native grammar"
        self.slot["generated"] = "The file is missing.\n<tool_call>\n<function=section_append_target>\n</function>\n</tool_call>"
        record = {"payload": self.payload}
        with patch("sensenova_tool_only_host_observer_v2.urllib.request.urlopen", return_value=io.BytesIO(json.dumps([self.slot]).encode())):
            capture(record, self.plan)
        self.assertFalse(record["native_capture_ok"])
        self.assertEqual(record["native_slots"][0]["generated"], self.slot["generated"])

    def test_observer_failure_does_not_discard_provider_response(self):
        record = {"payload": self.payload, "response": {"body": "Original provider output"}}
        with patch("sensenova_tool_only_host_observer_v2.urllib.request.urlopen", side_effect=urllib.error.URLError("test")):
            capture(record, self.plan)
        self.assertFalse(record["native_capture_ok"])
        self.assertEqual(record["response"]["body"], "Original provider output")


if __name__ == "__main__":
    unittest.main()
