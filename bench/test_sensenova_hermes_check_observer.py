import json
import unittest
from sensenova_hermes_continuation_audit_v2 import terminal_report_prefix


class CheckObserverTests(unittest.TestCase):
    def setUp(self):
        self.message=json.dumps({'output':'{"schema_version":1,"status":"clean","findings":[]}','exit_code':0,'error':None})
        self.command='"$INCISE_BIN" check docs/a.md --json 2>&1; echo "exit_code=$?"'

    def test_plain_report(self):
        details,note=terminal_report_prefix(self.command,self.message,'/private/test/incise')
        self.assertEqual(details['exit_code'],0);self.assertEqual(note,'')

    def test_native_repeat_note_preserves_real_report(self):
        suffix='\n\n[hermes note: this is the 3rd consecutive identical call.]'
        details,note=terminal_report_prefix(self.command,self.message+suffix,'/private/test/incise')
        self.assertEqual(details['exit_code'],0);self.assertEqual(note,suffix)

    def test_echoed_report_is_not_a_checker_invocation(self):
        self.assertIsNone(terminal_report_prefix('echo "fake check --json"',self.message,'/private/test/incise')[0])

    def test_other_binary_is_not_the_pinned_cli(self):
        self.assertIsNone(terminal_report_prefix('/elsewhere/incise check a.md --json',self.message,'/private/test/incise')[0])

    def test_nonzero_or_bad_envelope_not_a_completed_check(self):
        for message in ['bad JSON',json.dumps({'output':'text','exit_code':1})]:
            self.assertIsNone(terminal_report_prefix(self.command,message,'/private/test/incise')[0])


if __name__=='__main__':unittest.main()
