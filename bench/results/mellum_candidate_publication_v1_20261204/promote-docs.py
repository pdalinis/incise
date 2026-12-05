"""Prospective final documentation promotion; refuse before complete model gate."""
from pathlib import Path
import datetime,hashlib,json,re,subprocess
root=Path.cwd();out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
gate=read('bench/results/mellum_final200_release_gate_v2_20261204/model-verification.json');assert gate['model_qualification_gate'] and gate['n']==gate['pass']==200
freeze=read('bench/results/mellum_final_pi_source_freeze_v5_20261204.json');assert all(sha(n)==h for n,h in freeze['source_sha256'].items())
binary='/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise';draft=root/'target/release-prep/mellum';journal=out/'markdown-promotion-receipts.jsonl'
def call(command,path,args=None,guard=None):
 argv=[binary,command,str(path)];argv+=['--args',json.dumps(args)] if args is not None else [];argv+=['--if-match',guard] if guard else [];r=subprocess.run(argv+['--json'],capture_output=True,text=True);assert r.returncode==0,(argv,r.stdout,r.stderr);p=json.loads(r.stdout)
 with journal.open('a') as f:f.write(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'argv':argv,'result':p})+'\n')
 return p
def paths(outline):
 stack=[];result=[]
 for line in outline['text'].splitlines():
  if not line.startswith('  '):continue
  indent=len(line)-len(line.lstrip());label=line.strip().rsplit('   (',1)[0]
  while stack and stack[-1][0]>=indent:stack.pop()
  stack.append((indent,label));result.append(' > '.join(x[1] for x in stack))
 return result
def section(file,parent,title,body,anchor=None,position='after'):
 p=root/file;r=call('outline',p);target=parent+' > '+title;known=paths(r)
 if target in known:args={'section':target,'text':body,'overwrite':True};command='section-replace-body'
 else:args={'section':anchor or parent,'position':position if anchor else 'last-child','heading':title,'body':body};command='section-insert'
 e=call(command,p,args,r['hash']);c=call('check',p);assert c['hash']==e['hash']==sha(p);assert all(f['repair_class']=='explicit' for f in c['findings'])
 return c
limits='Ordered-list edits renumber automatically. In a retained current-source experiment, the model did not reject a conflicting request to preserve individual surviving number labels and changed them. That invalid-oracle trial is not a qualification pass and remains a documented unsupported-intent limitation. Review such requests manually. Structural checks establish findings against actual bytes; they do not prove that an edit matches every user intent.'
stats=gate['editing_metrics'];status=f'''The `0.10.0-preview.2` Pi release candidate covers exact `mellum21-instruct-q8` with explicit `INCISE_PROFILE=safe-routed`. Mellum remains outside `auto`. Hermes is an experimental preview with unfinished full actual qualification.

Pi passes all 200 valid preregistered actual workflows at the recorded source and local recipe: independent72, Studio72 and original56. The independent corpus is developer-aware, not blinded. All full file/reply, policy, typed dispatch, wire and actual final-hash checks pass in those cohorts, with no incorrect changed documents in those cohorts. This is measured scope, not universal accuracy. The earlier focused26, invalid construction trial and other retained negative pools remain separately labelled.

{limits}'''
source=draft/'source-overlay/MELLUM.md';call('outline',source);text=source.read_text();chunks=text.split('\n## ')[1:];sections={part.split('\n',1)[0]:part.split('\n',1)[1].strip() for part in chunks};assert len(sections)==6
sections['Status and scope']=status
sections['Local server']=sections['Local server'].rsplit('\n\n',1)[0]+'\n\nThe valid independent10 cohort uses seeds16/17, Studio uses4/5 and original Atlas uses0/1. The exposed focused26 uses12/13. Independent content was developer-authored, not blinded, and sealed before model exposure; earlier exposed cohorts are not reused as fresh qualification. Provider examples use seed0.'
sections['Pi provider and launch']='Install the matching prerelease package with `pi install npm:pi-incise@0.10.0-preview.2`. The normal package resolver selects its bundled native binary. The source command below reproduces the isolated setup; build the matching checkout first. Merge provider configuration rather than replacing your existing providers.\n\n'+sections['Pi provider and launch']
sections['Hermes provider and launch']='Preview only: full current-source Mellum actual qualification in Hermes remains unfinished. Use the matching CLI and plugin, preserve existing providers/settings, and retain the explicit output-cap and parallel-call controls below.\n\n'+sections['Hermes provider and launch']
sections['Evidence and current limits']=f'''The complete Pi model proof is `bench/results/mellum_final200_release_gate_v2_20261204/model-verification.json`. It covers all 200 valid preregistered workflows; earlier failed or invalid pools are not converted into passes. Current source also passes 284 Pi tests plus five inspection tests, type checking and 61 installed-code scripted SDK sessions. The scripted sessions make zero model calls. Final release packages and platform CI are tracked separately.

The {stats['workflows']} editing workflows request {stats['requested_operations']} operations. Descriptive costs are {stats['mean_host_seconds_per_workflow']:.3f} mean child seconds and {stats['mean_output_tokens_per_workflow']:.3f} output tokens per editing workflow, or {stats['output_tokens_per_requested_operation']:.3f} output tokens per requested operation. Costs include retained refusals/recovery; parent review waits are excluded. Host time includes startup, prompt processing and tools. It is not server decode speed or a controlled comparison with other models or harnesses.

{limits}

The development report retains full chronology and negative evidence. Hermes terminal confinement in evaluation is not a universal terminal-write interceptor shipped by the plugin. Additional model aliases, harnesses and host compositions require their own evidence.'''
guide=root/'MELLUM.md';guide_title='Mellum 2.1 Instruct Q8 setup'
if not guide.exists():guide.write_text('# '+guide_title+'\n');call('check',guide)
assert paths(call('outline',guide))[0]==guide_title
for title,body in sections.items():section('MELLUM.md',guide_title,title,body)
summary=f'''Mellum support is a Pi release candidate for exact local `mellum21-instruct-q8` with explicit `INCISE_PROFILE=safe-routed`, using matching `0.10.0-preview.2` packages. Pi passes all 200 valid preregistered workflows at the recorded source and recipe. Hermes remains an experimental preview with unfinished full actual qualification; other aliases and host compositions do not inherit these measurements.

Use the [Mellum setup guide](MELLUM.md), [Pi setup](plugins/pi/README.md#mellum-21-instruct-q8) and [Hermes preview setup](plugins/hermes/README.md#mellum-21-instruct-q8). Mellum is not selected by `auto`. See [development evidence and known limits](bench/MELLUM_20261204.md); conflicting ordered-number-preservation requests were not safely rejected in a retained experiment, so this is not a universal intent-safety claim.'''
section('README.md','Incise — semantic Markdown editing for AI agents','Mellum 2.1 Instruct Q8 (preview)',summary,anchor='Incise — semantic Markdown editing for AI agents > SenseNova Loop 9B in Pi and Hermes',position='before')
section('plugins/pi/README.md','pi-incise','Mellum 2.1 Instruct Q8',f'''Install matching `0.10.0-preview.2` with `pi install npm:pi-incise@0.10.0-preview.2`. Select exact `mellum21-instruct-q8` and explicit `INCISE_PROFILE=safe-routed`; Mellum is not selected by `auto`. Merge [the provider example](examples/mellum-models.json) into existing settings. See [the full local recipe](../../MELLUM.md#pi-provider-and-launch).

The recorded Pi composition passes all 200 valid preregistered actual workflows, including independent72 and newly measured Studio72/original56 regressions. The independent corpus is developer-aware, not blinded. Qualification includes exact files, factual full completions, typed operations, policy/wire controls and actual final-hash checks. Scripted SDK and package checks are separate from model accuracy. Additional extensions/tools and aliases need their own evidence.

{limits}

A final checker status `info` may retain explicit alignment findings and does not mean clean. Inspect actual operation results and changed content before trusting completion summaries.''',anchor='pi-incise > SenseNova Loop 9B Q8',position='before')
section('plugins/hermes/README.md','Incise for Hermes','Mellum 2.1 Instruct Q8',f'''Experimental preview for exact `mellum21-instruct-q8` and explicit `INCISE_PROFILE=safe-routed`, using matching `0.10.0-preview.2` CLI and plugin. Full current-source actual Mellum qualification in Hermes remains unfinished. Pi qualification does not transfer to this host.

Merge [the provider example](examples/mellum-models.json), keep `INCISE_HERMES_MAX_TOKENS=2048` and `INCISE_HERMES_PARALLEL_TOOL_CALLS=false`, and follow [the Hermes setup recipe](../../MELLUM.md#hermes-provider-and-launch). The observed server can still emit multiple calls despite that flag. Respect source-hash refusals and inspect actual outcomes. Run `hermes plugins doctor --ci incise` in the same environment.

{limits}

Host-specific focused/package checks and earlier performance remain descriptive; they do not establish full model reliability. See [the development record](../../bench/MELLUM_20261204.md).''',anchor='Incise for Hermes > SenseNova Loop 9B Q8 qualification',position='before')
checks={str(p.relative_to(root)):call('check',p) for p in [guide,root/'README.md',root/'plugins/pi/README.md',root/'plugins/hermes/README.md']}
assert all(sha(n)==h for n,h in freeze['source_sha256'].items())
with (out/'markdown-promotion.json').open('x') as f:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Final model-gated semantic documentation promotion only;not registry publication. Known current unsupported-intent violation remains explicit.','model_gate_sha256':sha('bench/results/mellum_final200_release_gate_v2_20261204/model-verification.json'),'files_sha256':{p:sha(p) for p in checks},'checks':checks,'candidate_gate':False},f,indent=2);f.write('\n')
print({'markdown_files':len(checks),'semantic_receipts':str(journal),'source_unchanged':True})
