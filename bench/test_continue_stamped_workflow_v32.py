"""Continuation safety guards; no inference or historical-pool mutation."""
import tempfile
from pathlib import Path
import unittest

from continue_stamped_workflow_v32 import assert_inventory, check_prefix, inventory, require_unstarted


class ContinuationGuards(unittest.TestCase):
    def setUp(self):
        self.expected=[(f'task-{n//2}',str(n%2))for n in range(40)]

    def test_only_exact_prefix_can_continue(self):
        self.assertEqual(check_prefix(self.expected,self.expected[:39]),self.expected[39])
        for bad in (self.expected[:38],self.expected,self.expected[:38]+[self.expected[0]],list(reversed(self.expected[:39]))):
            with self.assertRaises(RuntimeError):check_prefix(self.expected,bad)

    def test_any_remaining_artifact_blocks_retry(self):
        with tempfile.TemporaryDirectory()as raw:
            path=Path(raw)/'pending';require_unstarted(path)
            path.mkdir()
            with self.assertRaises(RuntimeError):require_unstarted(path)
            path.rmdir();path.symlink_to(Path(raw)/'absent')
            with self.assertRaises(RuntimeError):require_unstarted(path)

    def test_retained_bytes_and_file_set_cannot_change(self):
        with tempfile.TemporaryDirectory()as raw:
            root=Path(raw);p=root/'record';p.write_bytes(b'original');sealed=inventory([root]);assert_inventory(sealed,[root])
            p.write_bytes(b'altered')
            with self.assertRaises(RuntimeError):assert_inventory(sealed,[root])
            p.write_bytes(b'original');(root/'extra').write_bytes(b'extra')
            with self.assertRaises(RuntimeError):assert_inventory(sealed,[root])


if __name__=='__main__':unittest.main()
