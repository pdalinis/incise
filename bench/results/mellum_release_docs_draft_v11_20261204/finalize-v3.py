from pathlib import Path
import json,subprocess,hashlib,tarfile,datetime,shutil
out=Path(__file__).resolve().parent;draft=Path('target/release-prep/mellum');binary='/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise';records=[]
subprocess.run(['python3',str(out/'check-site-v3.py')],check=True)
paths=[draft/'SETUP.md',*(draft/'source-overlay').rglob('*'),*(draft/'site').rglob('*')];paths=[p for p in paths if p.is_file()];archive=Path(str(out)+'.tar.gz')
with tarfile.open(archive,'x:gz') as t:
 for p in paths:t.add(p,arcname=str(p.relative_to(draft)),recursive=False)
manifest={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Unpublished source/site drafts only. Current292+5 tests and69 scripted sessions use zero model calls. One post-fix actual regression passes;preceding diagnostic24/28 retains two incorrect documents and three false completions. Packagev18 historical;full200 qualification incomplete. Not root docs promotion or publication.','archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'members_sha256':{str(p.relative_to(draft)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'candidate_gate':False}
with (out/'manifest.json').open('x') as f:json.dump(manifest,f,indent=2);f.write('\n')
print({'files':len(paths),'archive':str(archive),'candidate_gate':False})
