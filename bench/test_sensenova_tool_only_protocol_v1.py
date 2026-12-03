import copy
import json
import unittest

from sensenova_tool_only_protocol_v1 import assess, payload_for


def stream(content="", name="action", arguments="{}", reasoning=None, done=True):
    chunks = [{"content": content}, {"tool_calls": [{"index": 0, "function": {"name": name, "arguments": arguments[:1]}}]},
              {"tool_calls": [{"index": 0, "function": {"arguments": arguments[1:]}}]}]
    if reasoning:
        chunks.append({"reasoning_content": reasoning})
    body = "".join("data: " + json.dumps({"choices": [{"index": 0, "delta": chunk}]}) + "\n\n" for chunk in chunks)
    body += 'data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}\n\n'
    return body + ("data: [DONE]\n\n" if done else "")


class ProtocolTests(unittest.TestCase):
    def test_only_declared_request_fields_change(self):
        original = {"messages": [{"role": "user", "content": [{"type": "text", "text": "Original literal"}]}],
                    "tools": [{"function": {"name": "action"}}], "seed": 2039,
                    "temperature": 1, "max_tokens": 4096, "parallel_tool_calls": False,
                    "chat_template_kwargs": {"enable_thinking": False}}
        before = copy.deepcopy(original)
        for strict in (False, True):
            payload = payload_for(original, 2101, strict)
            self.assertEqual(payload.pop("seed"), 2101)
            if strict:
                self.assertIs(payload["chat_template_kwargs"].pop("incise_tool_only"), True)
            expected = copy.deepcopy(original)
            expected.pop("seed")
            self.assertEqual(payload, expected)
        self.assertEqual(original, before)

    def test_empty_native_action_is_accepted(self):
        result = assess(stream(), "action", True)
        self.assertTrue(result["endpoint_satisfied"])
        self.assertEqual(result["message"]["tool_calls"][0]["function"]["arguments"], "{}")

    def test_all_prose_is_preserved_and_refused_in_strict_arm(self):
        text = "I don't have approval and the file is missing."
        result = assess(stream(text), "action", True)
        self.assertFalse(result["endpoint_satisfied"])
        self.assertEqual(result["message"]["content"], text)
        self.assertTrue(assess(stream(text), "action", False)["endpoint_satisfied"])

    def test_reasoning_is_not_silently_ignored(self):
        self.assertFalse(assess(stream(reasoning="Hidden false claim"), "action", True)["endpoint_satisfied"])

    def test_wrong_name_arguments_and_partial_stream_fail(self):
        for body in (stream(name="other"), stream(arguments='{"path":"other.md"}'), stream(done=False)):
            self.assertFalse(assess(body, "action", True)["endpoint_satisfied"])


if __name__ == "__main__":
    unittest.main()
