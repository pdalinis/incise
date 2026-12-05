"""Publishable developer-preview docs;explicit user scope,not model qualification."""
from pathlib import Path
import datetime,json,hashlib,subprocess
root=Path.cwd();out=Path(__file__).resolve().parent;b='/private/tmp/incise-dev-preview-010p2-build-20261205/release/incise';records=[]
def call(cmd,file,args=None,guard=None):
 a=[b,cmd,str(file)]+(['--args',json.dumps(args)] if args is not None else [])+(['--if-match',guard] if guard else [])+['--json'];r=json.loads(subprocess.check_output(a,text=True));records.append({'argv':a,'result':r});return r
def paths(r):
 stack=[];found=[]
 for line in r['text'].splitlines():
  if not line.startswith('  '):continue
  indent=len(line)-len(line.lstrip());label=line.strip().rsplit('   (',1)[0]
  while stack and stack[-1][0]>=indent:stack.pop()
  stack.append((indent,label));found.append(' > '.join(x[1] for x in stack))
 return found
def section(file,parent,title,body,anchor=None):
 p=root/file;r=call('outline',p);target=parent+' > '+title
 if target in paths(r):cmd='section-replace-body';args={'section':target,'text':body,'overwrite':True}
 else:cmd='section-insert';args={'section':anchor or parent,'position':'before' if anchor else 'last-child','heading':title,'body':body}
 e=call(cmd,p,args,r['hash']);c=call('check',p);assert c['hash']==e['hash'] and all(x['repair_class']=='explicit' for x in c['findings'])
status='''**Experimental developer preview, not a qualified beta or release candidate.** Version `0.10.0-preview.2` adds opt-in Mellum support for exact model ID `mellum21-instruct-q8` with `INCISE_PROFILE=safe-routed`. Pi is the primary development target; Hermes remains a preview with unfinished full current-source actual-model qualification. Mellum is not selected by `auto`.

The preceding-source exposed Pi diagnostic passed **24/28** strict workflows,with **two incorrect changed documents** and **three false completion reports**. One pass used a predeclared punctuation-only permission correction. A fourth failure was our guard misreading the plain item Check as a checkbox command. That guard was separately corrected,and one actual post-fix regression passes. This does not refresh the old rate or establish general accuracy. The planned final-source200-workflow qualification is incomplete.

Known failures include interpreting reopen as adding a new task,changing an unrequested parent heading while missing the requested descendant change,and reporting success after a refused or partially completed operation. Review actual diffs and operation receipts on disposable notes or a version-controlled copy. A clean structural check does not prove the requested content is correct. Keep these limitations when sharing results.'''
source=root/'target/release-prep/mellum/source-overlay/MELLUM.md';call('outline',source);parts=source.read_text().split('\n## ')[1:];sections={x.split('\n',1)[0]:x.split('\n',1)[1].strip() for x in parts};assert len(sections)==6
sections['Status and scope']=status
sections['Pi provider and launch']='''Install the explicit preview with `pi install npm:pi-incise@0.10.0-preview.2`. The package includes the matching platform binary. Merge the provider configuration below into your existing Pi settings,and select `mellum21-instruct-q8` with `INCISE_PROFILE=safe-routed`. Start a fresh conversation after upgrading. Stable npm defaults do not select this preview.

The source launch below isolates the same Incise/read/edit/write composition for reproduction;the installed SDK runs do not establish an interactive CLI accuracy qualification.

'''+sections['Pi provider and launch']
sections['Hermes provider and launch']='''**Preview only.** Install `incise-cli` with `cargo install incise-cli --version 0.10.0-preview.2 --locked`,or use the matching prebuilt CLI archive. Extract the matching Hermes plugin asset from [this prerelease](https://github.com/pdalinis/incise/releases/tag/v0.10.0-preview.2) into your Hermes plugins directory as `incise`,preserving existing configuration. Follow the normal [Hermes installation instructions](plugins/hermes/README.md#installation). Full current-source actual-model qualification remains unfinished.

'''+sections['Hermes provider and launch']
sections['Evidence and current limits']='''The current implementation passes292 Pi tests,five integration checks,type checking and69 scripted ordinary SDK sessions with zero model inference. Those are implementation checks,not model-accuracy results. The exposed diagnostic24/28 and one post-fix actual regression have separate frozen records in [the development report](bench/MELLUM_20261204.md).

The model qualification gate remains false. This developer preview was explicitly requested for early testing with known failures disclosed;it does not waive the95% overall/90% family-and-seed floors,zero incorrect documents and truthful-completion requirements for a future qualified release. Hermes full actual qualification remains unfinished. Older timing results and package checks retain their original source/population scopes.

'''+sections['Evidence and current limits'].split('\n\n',1)[1]
guide=root/'MELLUM.md';title='Mellum 2.1 Instruct Q8 developer preview'
assert not guide.exists();guide.write_text('# '+title+'\n');call('check',guide)
for h,body in sections.items():section('MELLUM.md',title,h,body)
section('README.md','Incise — semantic Markdown editing for AI agents','Mellum 2.1 Instruct Q8 (developer preview)',status+'\n\nInstall the explicit preview with `pi install npm:pi-incise@0.10.0-preview.2`. See [Mellum setup](MELLUM.md),[Pi setup](plugins/pi/README.md#mellum-21-instruct-q8) and [Hermes preview setup](plugins/hermes/README.md#mellum-21-instruct-q8).',anchor='Incise — semantic Markdown editing for AI agents > SenseNova Loop 9B in Pi and Hermes')
section('plugins/pi/README.md','pi-incise','Mellum 2.1 Instruct Q8',status+'\n\nInstall with `pi install npm:pi-incise@0.10.0-preview.2`. Merge [the provider example](examples/mellum-models.json) into existing settings. Follow [the full setup recipe](../../MELLUM.md#pi-provider-and-launch),including the measured read/edit/write composition and excluded bash. Use `/incise-doctor` to verify the matching binary and active profile.',anchor='pi-incise > SenseNova Loop 9B Q8')
section('plugins/hermes/README.md','Incise for Hermes','Mellum 2.1 Instruct Q8','''**Experimental preview.** Exact `mellum21-instruct-q8` requires explicit `INCISE_PROFILE=safe-routed` and matching `0.10.0-preview.2` CLI/plugin. Full current-source actual Mellum qualification in Hermes remains unfinished. Pi results do not qualify Hermes.

Use the matching Hermes archive from [the prerelease](https://github.com/pdalinis/incise/releases/tag/v0.10.0-preview.2),merge [the provider example](examples/mellum-models.json),and follow [the complete setup](../../MELLUM.md#hermes-provider-and-launch). Keep `INCISE_HERMES_MAX_TOKENS=2048` and `INCISE_HERMES_PARALLEL_TOOL_CALLS=false`. Run `hermes plugins doctor --ci incise` in the same environment. The plugin does not install or change your model server.

Use disposable notes or a version-controlled copy and inspect actual diffs and receipts. Model-generated completion text can be wrong;the current Pi diagnostic retained incorrect documents and false reports,and Hermes qualification is unfinished. A structural checker finding is not proof of user-intent correctness. See [the retained evidence](../../bench/MELLUM_20261204.md).''',anchor='Incise for Hermes > SenseNova Loop 9B Q8 qualification')
notes=root/'.github/release-notes/v0.10.0-preview.2.md';nt='Incise 0.10.0-preview.2 — Mellum developer preview';assert not notes.exists();notes.write_text('# '+nt+'\n');call('check',notes)
section(str(notes.relative_to(root)),nt,'Status',status)
section(str(notes.relative_to(root)),nt,'Install','''Install explicit preview versions:

```bash
cargo install incise-cli --version 0.10.0-preview.2 --locked
pi install npm:pi-incise@0.10.0-preview.2
```

Matching macOS arm64/x64 and glibc Linux arm64/x64 CLI archives and the Hermes plugin are attached. Pi main/native packages publish under npm `next`;this GitHub prerelease does not replace the latest stable release. Select the exact model and explicit profile;start a fresh conversation after upgrading. See [Mellum setup](https://github.com/pdalinis/incise/blob/v0.10.0-preview.2/MELLUM.md).''')
section(str(notes.relative_to(root)),nt,'What to test','''Try tables,nested tasks,heading/subtree edits and typed YAML values on copied notes. Record exact model/runtime settings,request,tool results and a minimal document when reporting failures. Include the changed file rather than relying on the model summary.

Current source has292 Pi tests,five integration checks and69 scripted SDK sessions;the scripted sessions make zero model calls. The separate post-fix insertion regression passes. Final package/platform CI checks verify installation and deterministic behavior,not general Mellum reliability. [Full retained development evidence](https://github.com/pdalinis/incise/blob/v0.10.0-preview.2/bench/MELLUM_20261204.md).''')
with (out/'markdown-receipts.jsonl').open('x') as f:
 for r in records:f.write(json.dumps(r)+'\n')
files=['README.md','MELLUM.md','plugins/pi/README.md','plugins/hermes/README.md','.github/release-notes/v0.10.0-preview.2.md'];(out/'docs-promotion.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Developer-preview documentation only. No model qualification claimed.','files_sha256':{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files},'qualified_release_gate':False},indent=2)+'\n');print({'markdown_files':len(files),'semantic_receipts':len(records)})
