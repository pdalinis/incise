from pathlib import Path
import json,subprocess,hashlib,tarfile,datetime,shutil
out=Path(__file__).resolve().parent;draft=Path('target/release-prep/mellum');binary='/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise';records=[]
p=draft/'source-overlay/plugins/pi/README.md';text=p.read_text();before=text.split('## Mellum 2.1 Instruct Q8\n',1)[1].split('\n## ',1)[0];parts=before.strip().split('\n\n');assert parts[2].startswith('The revised source passes280')
parts[2]='Current source passes282 Pi tests, five inspection tests, type checking and60 ordinary scripted SDK sessions with the matching CLI and zero model inference. Current-source actual focused and full200 qualification remains incomplete. The completed earlier diagnostic passes21/26 strict workflows with three incorrect changed documents and four failed factual reviews. Its successor stopped on the first wrong-target append and false completion;25 workflows remained unstarted. Earlier full results and package checks do not qualify this source. See [the retained development evidence](../../bench/MELLUM_20261204.md).'
r=json.loads(subprocess.check_output([binary,'outline',str(p),'--json'],text=True));title=r['text'].splitlines()[1].strip().split('   (')[0];records.append({'file':str(p),'reader':r})
e=json.loads(subprocess.check_output([binary,'section-replace-body',str(p),'--args',json.dumps({'section':title+' > Mellum 2.1 Instruct Q8','text':'\n\n'.join(parts),'overwrite':True}),'--if-match',r['hash'],'--json'],text=True));records.append({'edit':e})
for p in [draft/'SETUP.md',*(draft/'source-overlay').rglob('*.md')]:
 c=json.loads(subprocess.check_output([binary,'check',str(p),'--json'],text=True));assert c['hash']==hashlib.sha256(p.read_bytes()).hexdigest();assert not any(f['repair_class'] in ['automatic','manual'] for f in c['findings']);records.append({'file':str(p),'check':c})
(out/'final-markdown-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))
s=Path('bench/results/mellum_release_docs_draft_v8_20261204/check-site.py').read_text().replace('mellum_release_docs_draft_v8_20261204','mellum_release_docs_draft_v9_20261204');(out/'check-site.py').write_text(s)
subprocess.run(['python3',str(out/'check-site.py')],check=True)
paths=[draft/'SETUP.md',*(draft/'source-overlay').rglob('*'),*(draft/'site').rglob('*')];paths=[p for p in paths if p.is_file()];archive=Path(str(out)+'.tar.gz')
with tarfile.open(archive,'x:gz') as t:
 for p in paths:t.add(p,arcname=str(p.relative_to(draft)),recursive=False)
manifest={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Unpublished source/site drafts only. Current tests282+5/SDK60 have zero model calls;prior diagnostic and focused failures explicitly retained. Current actual entry/full200 pending. Not root docs promotion or publication.','archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'members_sha256':{str(p.relative_to(draft)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'candidate_gate':False}
with (out/'manifest.json').open('x') as f:json.dump(manifest,f,indent=2);f.write('\n')
print({'files':len(paths),'archive':str(archive),'candidate_gate':False})
