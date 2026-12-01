import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from sensenova_hermes_inspection_v2 import build_plugin

ROOT=Path(__file__).resolve().parents[1]


class AutoProfileTests(unittest.TestCase):
    def test_exact_id_and_explicit_family_override(self):
        with tempfile.TemporaryDirectory() as directory:
            package=Path(directory)/'plugin';shutil.copytree(ROOT/'plugins/hermes',package,ignore=shutil.ignore_patterns('__pycache__'));build_plugin(package)
            spec=importlib.util.spec_from_file_location('auto_candidate_tests',package/'test_plugin.py')
            tests=importlib.util.module_from_spec(spec);spec.loader.exec_module(tests);plugin=tests.load()
            adapter=plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',standard_tools=['table_edit'],
                serialize_write=plugin._serialize_write,tool_error=plugin.tool_error,tool_result=plugin.tool_result)
            with patch.dict(os.environ,{'INCISE_MODEL_FAMILY':''}):
                self.assertEqual(plugin.safe_routed.model_family('sensenova-loop-9b-q8'),'sensenova')
                self.assertTrue(adapter._enabled('sensenova-loop-9b-q8'));self.assertTrue(adapter._sense_nova('sensenova-loop-9b-q8'))
                self.assertTrue(adapter._uses_discovery_bridge('sensenova-loop-9b-q8'))
                for name in ['sensenova-loop-9b-q4','provider/sensenova-loop-9b-q8','sensenova-loop-9b-q8-extra']:
                    self.assertEqual(plugin.safe_routed.model_family(name),'unknown');self.assertFalse(adapter._enabled(name));self.assertFalse(adapter._sense_nova(name))
            with patch.dict(os.environ,{'INCISE_MODEL_FAMILY':'unknown'}):
                self.assertFalse(adapter._enabled('sensenova-loop-9b-q8'));self.assertFalse(adapter._sense_nova('sensenova-loop-9b-q8'))
            with patch.dict(os.environ,{'INCISE_MODEL_FAMILY':'sensenova'}):
                self.assertTrue(adapter._enabled('sensenova-loop-9b-q8'));self.assertTrue(adapter._sense_nova('sensenova-loop-9b-q8'))


if __name__=='__main__':unittest.main()
