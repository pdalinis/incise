import copy
import unittest
from sensenova_hermes_framing_v1 import system_guidance, MARKER


class FramingTests(unittest.TestCase):
    def test_latest_user_request_remains_last_and_unmodified(self):
        messages=[{'role':'system','content':'Native instructions'}, {'role':'user','content':'Put the same values in other.md'}]
        before=copy.deepcopy(messages);result=system_guidance(messages)
        self.assertEqual(messages,before);self.assertEqual(result[-1],before[-1])
        self.assertEqual(sum(m['role']=='system' for m in result),1)
        self.assertEqual(result[0]['content'].count(MARKER),1)

    def test_repeated_filtering_is_idempotent(self):
        messages=[{'role':'system','content':'Native'}, {'role':'tool','content':'Actual result'}]
        result=system_guidance(messages)
        self.assertEqual(system_guidance(result),result)
        self.assertEqual(result[-1],messages[-1])

    def test_unexpected_native_prompt_refused(self):
        for messages in [[],[{'role':'user','content':'Only user'}],[{'role':'system','content':[]}]]:
            with self.assertRaises(ValueError):system_guidance(messages)


if __name__=='__main__':unittest.main()
