"""Readiness and tiny package controls; no inference/service/model hashing."""
import ast,hashlib,importlib.util,json,tempfile
from pathlib import Path
p=Path('/private/tmp/incise-section64-primary-bootstrap-v2.py');s=importlib.util.spec_from_file_location('bootstrap64_v2_controls',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
ready=m.prerequisites();assert ready[1].name=='result.json'
checks=[]
with tempfile.TemporaryDirectory(prefix='incise-primary64-package-roots-',dir='/private/tmp') as tmp:
 root=Path(tmp);manifest={'hosts':{}}
 for host in ['hermes','pi']:
  d=root/host;d.mkdir();f=d/'fixture.py';f.write_bytes(b'fixture\n');a=root/(host+'.archive');a.write_bytes(b'archive')
  manifest['hosts'][host]={'plugin_package':str(d),'package_sha256':{'fixture.py':m.sha(f)},'plugin_archive':str(a),'plugin_archive_sha256':m.sha(a)}
 for key in ['binary','cli_archive','native_archive']:
  f=root/key;f.write_bytes(b'artifact');manifest[key]=str(f);manifest[key+'_sha256']=m.sha(f)
 m.package_bytes(manifest);checks.append('exact candidate fixture roots accepted')
 for host in ['hermes','pi']:
  d=root/host;f=d/'fixture.py';old=f.read_bytes();archive=Path(manifest['hosts'][host]['plugin_archive'])
  for action in ['missing','changed','extra','archive']:
   if action=='missing':f.unlink()
   elif action=='changed':f.write_bytes(b'changed')
   elif action=='extra':(d/'extra.py').write_bytes(b'extra')
   else:archive.write_bytes(b'changed')
   try:m.package_bytes(manifest)
   except AssertionError:checks.append(host+' '+action+' refused')
   else:raise AssertionError(('Accepted candidate drift',host,action))
   f.write_bytes(old)
   if (d/'extra.py').exists():(d/'extra.py').unlink()
   archive.write_bytes(b'archive')
 d=root/'actual-pi';d.mkdir();f=d/'fixture.py';f.write_bytes(b'fixture\n');extras=[('pi',str(d))];m.package_bytes(manifest,extras);checks.append('exact additional execution fixture root accepted')
 for action in ['missing','changed','extra']:
  if action=='missing':f.unlink()
  elif action=='changed':f.write_bytes(b'changed')
  else:(d/'extra.py').write_bytes(b'extra')
  m.package_bytes(manifest) # Candidate root alone remains intact.
  try:m.package_bytes(manifest,extras)
  except AssertionError:checks.append('extra execution root '+action+' refused')
  else:raise AssertionError(('Accepted execution-root drift',action))
  f.write_bytes(b'fixture\n')
  if (d/'extra.py').exists():(d/'extra.py').unlink()
assert len(checks)==13
helpers={}
for name in ['bootstrap-v2','controller-v2','freeze-v3']:
 p=Path('/private/tmp/incise-section64-primary-'+name+'.py');ast.parse(p.read_text());helpers[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
print(json.dumps({'decision':'PASS scoped actual readiness and13 tiny package-root controls','closed_broader25_prerequisite_verified':str(ready[1]),'execution_packages':m.execution_packages(),'fixture_controls':checks,'helpers_ast_checked_sha256':helpers,'scope':'Readiness source/raw/archive/check verification only, not full controller runtime or original336 qualification. Tiny synthetic fixture files only; real artifacts unchanged. No model digest, service switch, new actual plans or provider requests.'}))
