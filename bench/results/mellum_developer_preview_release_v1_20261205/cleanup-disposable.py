"""Remove only disposable trees made for this preview, after public verification."""
from pathlib import Path
import datetime,hashlib,json,os,shutil,subprocess
out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text())
assert (out/'github-artifact-verification.json').is_file()
assert (out/'public-cargo-verification.json').is_file()
assert (out/'local-verification.json').is_file()
prep=read(out/'preparation.json');snapshot=Path(prep['private_root'])
for rel,digest in {**prep['source_sha256'],**prep['final_docs']}.items():
 assert hashlib.sha256((snapshot/rel).read_bytes()).hexdigest()==digest,rel
paths=[snapshot,Path('/private/tmp/incise-dev-preview-public-cargo-home-20261205'),Path('/private/tmp/incise-dev-preview-public-cargo-target-20261205')]
records=[]
for p in paths:
 assert p.parent==Path('/private/tmp') and p.name.startswith('incise-dev-preview-') and p.is_dir() and not p.is_symlink()
 size=int(subprocess.check_output(['du','-sk',str(p)],text=True).split()[0])*1024
 records.append({'path':str(p),'allocated_bytes_before':size,'reason':'Reproducible release source snapshot/build or isolated Cargo download/build cache; repository evidence and installed artifacts retained.'})
(out/'cleanup-plan.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'paths':records,'retained':'All benchmark pools, private run fixtures, installed verification packages, public downloads, logs and user model/server. No broad /private/tmp glob deletion.'},indent=2)+'\n')
for p in paths:shutil.rmtree(p)
(out/'cleanup-verification.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'removed':records,'freed_allocated_bytes':sum(r['allocated_bytes_before'] for r in records),'all_removed':all(not Path(r['path']).exists() for r in records)},indent=2)+'\n')
print({'removed_directories':len(records),'freed_allocated_bytes':sum(r['allocated_bytes_before'] for r in records)})
