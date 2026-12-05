from pathlib import Path
import subprocess,json,hashlib,datetime
out=Path(__file__).resolve().parent;draft=Path('target/release-prep/mellum');binary='/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise';receipts=[]
def change(file,heading,text):
 path=draft/'source-overlay'/file
 r=json.loads(subprocess.check_output([binary,'outline',str(path),'--json'],text=True));receipts.append({'file':str(path),'reader':r})
 e=json.loads(subprocess.check_output([binary,'section-replace-body',str(path),'--args',json.dumps({'section':heading,'text':text,'overwrite':True}),'--if-match',r['hash'],'--json'],text=True));receipts.append({'edit':e})
 c=json.loads(subprocess.check_output([binary,'check',str(path),'--json'],text=True));assert c['hash']==e['hash']==hashlib.sha256(path.read_bytes()).hexdigest();receipts.append({'check':c})
status="""This unpublished guide covers exact model ID `mellum21-instruct-q8` and explicit `INCISE_PROFILE=safe-routed`, with prospective matching version `0.10.0-preview.2`. Mellum is not selected by `auto`, and no Mellum release candidate has shipped.

The completed earlier-source diagnostic passes21/26 strict workflows, with three incorrect changed documents and four failed factual completion reviews. The next revised-source focused run stopped on its first ordinary sequential canary: one paragraph went to the document heading instead of its requested section, and the reply falsely claimed correct placement. The other25 planned workflows remained unstarted. Serial-call guidance improved call sequencing in that case but did not establish target correctness.

A further source-bound guard refuses ordinary appends outside explicit section destinations resolved through the actual outline. It never selects or repairs arguments. Current source passes282 Pi tests, five inspection tests, type checking and60 ordinary SDK sessions with scripted responses, real guarded CLI calls and actual final-hash checks. Scripted sessions use zero model inference. A new26-workflow actual focused entry is pending; full200 final-source actual independent72, Studio72 and original56 workflows remain required.

Hermes is a preview target with unfinished full current-source actual qualification. The authorized fallback is qualified Pi with explicitly preview Hermes. A preview label does not waive Pi quality gates or imply full Hermes reliability. Final matching-source installed archives, CI, accurate documentation/site validation and publication remain outstanding. Earlier full accuracy, performance and package results describe their recorded sources."""
change('MELLUM.md','Mellum 2.1 Instruct Q8 setup (development draft) > Status and scope',status)
change('README.md','Incise — semantic Markdown editing for AI agents > Mellum 2.1 Instruct Q8 (development)',"""Mellum support is in development for exact local `mellum21-instruct-q8` with explicit `INCISE_PROFILE=safe-routed`. Prospective matching version is `0.10.0-preview.2`; no Mellum release candidate has shipped. The latest completed diagnostic passes21/26 strict workflows. A subsequent focused run stopped on its first wrong-target edit and false completion. Current-source actual focused and full200 qualification remain incomplete; scripted SDK checks are not model accuracy.

Hermes full actual qualification is unfinished; the fallback is qualified Pi with explicitly preview Hermes. Use matching candidate source and the [Mellum setup guide](MELLUM.md), [Pi setup](plugins/pi/README.md#mellum-21-instruct-q8) or [Hermes setup](plugins/hermes/README.md#mellum-21-instruct-q8). Mellum is not selected by `auto`. See the [development evidence](bench/MELLUM_20261204.md) and [qualification issue](https://github.com/pdalinis/incise/issues/78).""")
path=draft/'source-overlay/MELLUM.md';text=path.read_text();old=text.split('## Evidence and current limits\n',1)[1].strip();parts=old.split('\n\n');parts[0]='Current negative evidence is retained in `bench/MELLUM_20261204.md`, the completed remaining26 diagnostic and rejected focused65 prefix. Current source is tested through `bench/results/mellum_append_scope_sdk_v1_20261204/verification.json`; that is scripted SDK evidence with zero model calls. Earlier packagev16 is historical and requires replacement after final-source/docs changes. No current fresh independent cohort is claimed.'
parts[1]=parts[1].replace('The new focused10','An earlier focused10')
change('MELLUM.md','Mellum 2.1 Instruct Q8 setup (development draft) > Evidence and current limits','\n\n'.join(parts))
# SETUP is an existing review copy: replace only addressed section bodies.
source=(draft/'source-overlay/MELLUM.md').read_text();setup=draft/'SETUP.md'
for chunk in source.split('\n## ')[1:]:
 heading,body=chunk.split('\n',1)
 r=json.loads(subprocess.check_output([binary,'outline',str(setup),'--json'],text=True));receipts.append({'file':str(setup),'reader':r})
 e=json.loads(subprocess.check_output([binary,'section-replace-body',str(setup),'--args',json.dumps({'section':'Mellum 2.1 Instruct Q8 setup (development draft) > '+heading,'text':body.strip(),'overwrite':True}),'--if-match',r['hash'],'--json'],text=True));receipts.append({'edit':e})
 c=json.loads(subprocess.check_output([binary,'check',str(setup),'--json'],text=True));assert c['hash']==e['hash'];receipts.append({'check':c})
(out/'markdown-receipts-v2.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts))
print({'semantic_mutations':len(receipts)//3,'status':[r['check']['status'] for r in receipts if 'check'in r]})
