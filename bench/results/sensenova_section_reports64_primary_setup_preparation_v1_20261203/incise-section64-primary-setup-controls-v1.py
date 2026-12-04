"""Small setup controls only; no actual plan/pool or real package mutation."""
import ast,hashlib,importlib.util,json,tempfile
from pathlib import Path
helper=Path('/private/tmp/incise-section64-primary-bootstrap-v1.py')
s=importlib.util.spec_from_file_location('bootstrap64_controls',helper);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
try:m.prerequisites()
except FileNotFoundError as exc:
 assert 'broader25_v3_closeout' in str(exc)
else:raise AssertionError('Expected currently missing closed broader25 refusal')
with tempfile.TemporaryDirectory(prefix='incise-primary64-byte-controls-',dir='/private/tmp') as tmp:
 root=Path(tmp);manifest={'hosts':{}}
 for host in ['hermes','pi']:
  d=root/host;d.mkdir();f=d/'fixture.py';f.write_bytes(b'fixture only\n');archive=root/(host+'.archive');archive.write_bytes(b'archive fixture')
  manifest['hosts'][host]={'plugin_package':str(d),'package_sha256':{'fixture.py':m.sha(f)},'plugin_archive':str(archive),'plugin_archive_sha256':m.sha(archive)}
 for key in ['binary','cli_archive','native_archive']:
  f=root/key;f.write_bytes(b'artifact fixture');manifest[key]=str(f);manifest[key+'_sha256']=m.sha(f)
 m.package_bytes(manifest);checks=['exact synthetic package maps accepted']
 for host in ['hermes','pi']:
  d=root/host;f=d/'fixture.py';old=f.read_bytes()
  for action in ['missing','changed','extra','archive']:
   if action=='missing':f.unlink()
   elif action=='changed':f.write_bytes(b'changed')
   elif action=='extra':(d/'extra.py').write_bytes(b'extra')
   else:Path(manifest['hosts'][host]['plugin_archive']).write_bytes(b'changed archive')
   try:m.package_bytes(manifest)
   except AssertionError:checks.append(host+' '+action+' refused')
   else:raise AssertionError(('Accepted synthetic drift',host,action))
   f.write_bytes(old)
   if (d/'extra.py').exists():(d/'extra.py').unlink()
   Path(manifest['hosts'][host]['plugin_archive']).write_bytes(b'archive fixture')
 assert len(checks)==9
helpers={}
for n in ['bootstrap','controller','freeze']:
 p=Path('/private/tmp/incise-section64-primary-'+n+'-v1.py');ast.parse(p.read_text());helpers[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
print(json.dumps({'decision':'PASS scoped primary setup preparation controls only','missing_broader_parent_refused':True,'package_fixture_checks':checks,'helpers_ast_checked_sha256':helpers,'scope':'No primary plans/pools, service switch, model hash or inference. Synthetic package fixtures only; real packages unchanged. Not full controller/runtime/primary qualification.'}))
