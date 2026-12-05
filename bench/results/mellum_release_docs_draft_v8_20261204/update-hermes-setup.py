from pathlib import Path
import json,re,subprocess
out=Path(__file__).resolve().parent;receipts=[]
def change(path,heading,text):
 inspected=json.loads(subprocess.check_output(['target/debug/incise','outline',str(path),'--json'],text=True));receipts.append({'reader':inspected})
 edited=json.loads(subprocess.check_output(['target/debug/incise','section-replace-body',str(path),'--args',json.dumps({'section':{'heading':heading},'text':text,'overwrite':True}),'--if-match',inspected['hash'],'--json'],text=True));receipts.append({'edit':edited})
 checked=json.loads(subprocess.check_output(['target/debug/incise','check',str(path),'--json'],text=True));assert checked['hash']==edited['hash'];receipts.append({'check':checked})
change(Path('target/release-prep/mellum/source-overlay/plugins/hermes/README.md'),'Incise for Hermes > Mellum 2.1 Instruct Q8','''Development preview target: use exact `mellum21-instruct-q8` and explicit `INCISE_PROFILE=safe-routed` with matching prospective `0.10.0-preview.2` CLI and plugin source. No Mellum release candidate has shipped. Mellum is not selected by `auto`; other aliases, quantizations and harnesses remain unqualified.

Merge [the provider example](examples/mellum-models.json) into your existing configuration. The measured launch requires `INCISE_HERMES_MAX_TOKENS=2048` and `INCISE_HERMES_PARALLEL_TOOL_CALLS=false`, alongside the profile, with normal `incise,file,terminal,skills,todo` toolsets. A provider output setting alone does not establish actual wire values. See the [complete setup](../../MELLUM.md#hermes-provider-and-launch).

Full current-source actual Hermes regression and independent model qualification remain unfinished. Focused parent-state recovery passes both actual cases; current Hermes Studio and original scripted preflights each pass72 direct-dispatch cases, and1413 assertions pass. Extracted archive checks exercise22 modules with real installed guards. These focused, scripted and package proofs do not establish full model reliability. The release fallback is qualified Pi with explicitly preview Hermes; Pi gates remain unchanged.

Earlier failures include fuzzy raw-patch table corruption and an unchanged-file false completion. They remain recorded. Current guards refuse unmatched or ambiguous Markdown replacement locators before fuzzy fallback; opaque non-replace patch mode is blocked, including for code. Exact code replacement remains available; Markdown structure uses Incise. Disposable-project operating-system confinement used in evaluation is not a universal terminal-write interceptor shipped by this plugin.

Final-hash checker status is reported literally: `info` can retain alignment findings and does not mean clean. Structural checking does not establish requested content or truthful narration. See the [development evidence](../../bench/MELLUM_20261204.md) for retained negatives and source-specific scope.''')
source=Path('target/release-prep/mellum/source-overlay/MELLUM.md').read_text();parts=re.split(r'^## (.+)\n',source,flags=re.M)
for i in range(1,len(parts),2):
 if parts[i] not in ['Status and scope','Local server','Evidence and current limits']:continue
 change(Path('target/release-prep/mellum/SETUP.md'),'Mellum 2.1 Instruct Q8 setup (development draft) > '+parts[i],parts[i+1].strip('\n'))
(out/'hermes-setup-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts));print({'mutations':len(receipts)//3,'checker_statuses':[r['check']['status'] for r in receipts if 'check' in r]})
