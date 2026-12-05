from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
out=Path(__file__).resolve().parent
for name in ['public-artifact-verification.json','public-install-verification.json']:assert (out/name).is_file()
source=Path('/private/tmp/incise-dev-preview-010p2-build-20261205/release/incise');tools=Path('/private/tmp/incise-dev-preview-verification-tools-20261205');tools.mkdir();backup=tools/'incise';shutil.copy2(source,backup)
assert hashlib.sha256(backup.read_bytes()).hexdigest()=='7575607b119fc3c3aa8ba886749e4f3138954b8b3e38a0e97b214d06637dde92'
paths=[source.parent.parent,Path('/private/tmp/incise-dev-preview-public-install-rwa37f0j'),Path('/private/tmp/incise-dev-preview-public-install-1oi6toz6')];records=[]
for p in paths:
 assert p.parent==Path('/private/tmp') and p.name.startswith('incise-dev-preview-') and p.is_dir() and not p.is_symlink()
 for index,log in enumerate(sorted((p/'npm-cache/_logs').glob('*.log'))):shutil.copy2(log,out/(p.name+'-debug-'+str(index)+'.log'))
 size=int(subprocess.check_output(['du','-sk',str(p)],text=True).split()[0])*1024
 records.append({'path':str(p),'allocated_bytes_before':size,'reason':'Finished local release build or failed npm propagation install; logs and hash-verified CLI retained.'})
for p in paths:shutil.rmtree(p)
(out/'cleanup-final-verification.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'removed':records,'freed_allocated_bytes':sum(r['allocated_bytes_before'] for r in records),'all_removed':all(not Path(r['path']).exists() for r in records),'preserved_local_cli':str(backup),'preserved_current_runs':True},indent=2)+'\n')
print({'removed_directories':len(records),'freed_allocated_bytes':sum(r['allocated_bytes_before'] for r in records)})
