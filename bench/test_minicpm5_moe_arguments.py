"""MiniCPM-specific frontend encodings; independent of the core edit oracle."""
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('hermes_plugin_checks',ROOT/'plugins/hermes/test_plugin.py')
checks=importlib.util.module_from_spec(spec);spec.loader.exec_module(checks)
adapter=checks.plugin.safe_routed

for value,expected in [('a|b',r'a\|b'),(r'a\|b',r'a\|b'),(r'a\\|b',r'a\\\|b'),('plain','plain')]:
 original={'action':'update-cell','value':value}
 assert adapter.minicpm5_arguments('table_edit',original)['value']==expected
 assert original['value']==value
assert adapter.minicpm5_arguments('table_edit',{'action':'add-row','values':['a|b',0]})['values']==[r'a\|b',0]
assert adapter.minicpm5_arguments('table_edit',{'action':'add-row','values':{'Name':'a|b'}})['values']=={'Name':r'a\|b'}
assert adapter.minicpm5_routing_prompt('Mark only the "Calibrate" task as done in the list under "Lab".')=='Mark the "Calibrate" task as done, in the list under "Lab".'
print('MiniCPM5 Hermes frontend encodings passed')
