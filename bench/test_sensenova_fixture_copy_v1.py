import stat
from pathlib import Path
import tempfile
import unittest
from sensenova_fixture_copy_v1 import copy_fixture


class FixtureCopyTests(unittest.TestCase):
    def test_frozen_source_stays_readonly_and_copied_bytes_become_writable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            nested = source / 'nested'
            nested.mkdir(parents=True)
            payload = nested / 'payload.bin'
            data = b'\x00\r\n[unchanged]  \r\n'
            payload.write_bytes(data)
            payload.chmod(0o444)
            nested.chmod(0o555)
            source.chmod(0o555)
            try:
                destination = root / 'project'
                copy_fixture(source, destination)
                self.assertEqual((destination / 'nested/payload.bin').read_bytes(), data)
                self.assertEqual(stat.S_IMODE(payload.stat().st_mode), 0o444)
                self.assertEqual(stat.S_IMODE(nested.stat().st_mode), 0o555)
                self.assertEqual(stat.S_IMODE((destination / 'nested').stat().st_mode), 0o755)
                self.assertEqual(stat.S_IMODE((destination / 'nested/payload.bin').stat().st_mode), 0o644)
                (destination / '.git').mkdir()
            finally:
                source.chmod(0o755)
                nested.chmod(0o755)

    def test_executable_copy_keeps_execute_and_existing_destination_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            source.mkdir()
            script = source / 'script.bin'
            script.write_bytes(b'unchanged executable bytes\n')
            script.chmod(0o555)
            destination = root / 'project'
            copy_fixture(source, destination)
            self.assertEqual(stat.S_IMODE((destination / 'script.bin').stat().st_mode), 0o755)
            with self.assertRaises(FileExistsError):
                copy_fixture(source, destination)
            self.assertEqual((destination / 'script.bin').read_bytes(), script.read_bytes())


if __name__ == '__main__':
    unittest.main()
