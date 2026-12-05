import assert from "node:assert/strict";
import test from "node:test";
import {spawnSync} from "node:child_process";
import {copyFile,mkdtemp,readFile,rm} from "node:fs/promises";
import {resolve} from "node:path";
import {tmpdir} from "node:os";
import {taskClearMeaning,preservesSurvivingNumbers,MellumIntentClarification} from "../extension/mellum-intent-veto.ts";
import {MellumGrounding} from "../extension/mellum-grounding.ts";
import {prepareInvocation} from "../extension/normalize.ts";
import {runIncise,type Exec} from "../extension/runner.ts";
import {mellumActionTools} from "../extension/mellum-tools.ts";
import {installMellumWorkflow} from "../extension/mellum-workflow.ts";
import type {ExtensionAPI} from "@earendil-works/pi-coding-agent";
const root=resolve(import.meta.dirname,"../../.."),binary=resolve(root,"target/debug/incise");
const exec:Exec=async(c,a)=>{const r=spawnSync(c,a,{encoding:"utf8"});return {code:r.status??1,stdout:r.stdout??"",stderr:r.stderr??"",killed:false,truncated:false};};
const schemas=JSON.parse(spawnSync(binary,["schema"],{encoding:"utf8"}).stdout);
const payload=()=>({messages:[{role:"user",content:"Original request"}],tools:[...mellumActionTools(schemas).map(op=>({type:"function",function:op.schema})),...['read','edit','write','bash','md_lists','list_get'].map(name=>({type:"function",function:{name}}))]});
test("clear distinguishes explicit state/removal from ambiguity without treating quoted item words as commands",()=>{
	assert.equal(taskClearMeaning('In `note.md`: Clear Label folder in Loan checklist, but keep its other copy completed.',"Label folder"),"ambiguous");
	for(const marker of ["checkbox","checkmark","check","tick"])assert.equal(taskClearMeaning(`Clear the ${marker} on Label folder in Loan checklist.`,"Label folder"),"state");
	assert.equal(taskClearMeaning('Clear "Delete old files" in Jobs.',"Delete old files"),"ambiguous");
	assert.equal(taskClearMeaning('Clear Label folder by deleting its item.',"Label folder"),"remove");
	assert.equal(taskClearMeaning('Clear Label folder without deleting it.',"Label folder"),"state");
	assert.equal(taskClearMeaning('Delete Label folder from Jobs.',"Label folder"),undefined);
	assert.equal(taskClearMeaning('Append "Clear Label folder" to Notes.',"Label folder"),undefined);
	assert.equal(taskClearMeaning('Clear Other in Jobs.',"Label folder"),undefined);
});
test("surviving-label preservation differs from preserving a start number or quoted data",()=>{
	assert.equal(preservesSurvivingNumbers('Remove Connect from Copy order. Preserve the spelling and existing numbers of the surviving entries.'),true);
	assert.equal(preservesSurvivingNumbers('Keep original numbers for remaining items while removing one.'),true);
	assert.equal(preservesSurvivingNumbers('Preserve the starting number and marker style.'),false);
	assert.equal(preservesSurvivingNumbers('Append "Keep existing numbers of remaining items" to Notes.'),false);
	assert.equal(preservesSurvivingNumbers('Delete Locate and renumber surviving entries beginning at 8.'),false);
});
async function fixture(name:string,prompt:string){
	const work=await mkdtemp(resolve(tmpdir(),"incise-intent-veto-")),path=resolve(work,"note.md");await copyFile(resolve(root,"bench/synthetic/mellum-kb-independent10-v1-20261204",name),path);
	const grounding=new MellumGrounding(schemas);grounding.reset('In `note.md`: '+prompt,work);
	const refresh=async()=>{const r=await runIncise(exec,binary,["lists",path]);await grounding.reader("md_lists",r.payload,exec,binary);grounding.narrow(payload());return String(r.payload.hash);};
	return {work,path,grounding,refresh,hash:await refresh()};
}
test("real ambiguous task holds all semantic writes and offers only readers until a new explicit request",async()=>{
	const s=await fixture("library.md",'Clear Label folder in Loan checklist, but preserve the completed Label folder in Return checklist.');try {
		const before=await readFile(s.path,"utf8"),args=prepareInvocation("list_edit",{path:s.path,action:"remove-item",list:{heading:"Field library > Loan checklist"},match:"Label folder"},s.work).args;
		assert.throws(()=>s.grounding.guard("list_remove_item",s.path,s.hash,"list-remove-item",args),/Clear is ambiguous/);
		assert.ok(s.grounding.clarificationPending());assert.equal(await readFile(s.path,"utf8"),before);
		assert.throws(()=>s.grounding.guard("frontmatter_set",s.path,s.hash,"frontmatter-set-typed",{key:"public",value:false}),/new explicit user request/);
		const original=payload(),saved=structuredClone(original),narrowed=s.grounding.narrow(original)!;assert.deepEqual(original,saved);
		assert.deepEqual((narrowed.tools as any[]).map(t=>t.function.name),['read','md_lists','list_get']);
		for(const reply of ['yes','why?','status please','keep unchanged']) {s.grounding.reset(reply,s.work);assert.ok(s.grounding.clarificationPending());}
		s.grounding.reset('In `note.md`: Uncheck Label folder in Loan checklist.',s.work);assert.equal(s.grounding.clarificationPending(),undefined);const hash=await s.refresh();
		const good=prepareInvocation("list_edit",{path:s.path,action:"set-checked",list:{heading:"Field library > Loan checklist"},match:"Label folder",checked:false},s.work).args;
		assert.doesNotThrow(()=>s.grounding.guard("list_set_checked",s.path,hash,"list-set-checked",good));
		const changed=await runIncise(exec,binary,["list-set-checked",s.path,"--args",JSON.stringify(good),"--if-match",hash]);assert.equal(changed.code,0);
		assert.equal((await runIncise(exec,binary,["check",s.path])).payload.hash,changed.payload.hash);assert.equal(await readFile(s.path,"utf8"),before.replace('  + [x] Label folder','  + [ ] Label folder'));
	}finally{await rm(s.work,{recursive:true,force:true});}
});
test("explicit checkbox clearing rejects deletion while explicit deletion stays caller-owned",async()=>{
	const s=await fixture("library.md",'Clear the checkbox on Label folder in Loan checklist.');try {
		const args={list:{heading:"Field library > Loan checklist"},match:"Label folder"};
		assert.throws(()=>s.grounding.guard("list_remove_item",s.path,s.hash,"list-remove-item",args),/not deleting/);assert.equal(s.grounding.clarificationPending(),undefined);
		assert.doesNotThrow(()=>s.grounding.guard("list_set_checked",s.path,s.hash,"list-set-checked",{...args,checked:false}));
		s.grounding.reset('In `note.md`: Clear Label folder by deleting its item from Loan checklist.',s.work);const hash=await s.refresh();assert.doesNotThrow(()=>s.grounding.guard("list_remove_item",s.path,hash,"list-remove-item",args));
	}finally{await rm(s.work,{recursive:true,force:true});}
});
test("actual ordered context refuses conflicting number preservation and permits explicit renumbering",async()=>{
	const s=await fixture("queue.md",'Remove Locate from Transfer stages. Preserve existing numbers of the surviving entries.');try {
		const before=await readFile(s.path,"utf8"),args={list:{heading:"Digitisation queue > Transfer stages"},match:"Locate"};
		// items refresh must retain ordered-root evidence from its same-hash summary.
		const items=await runIncise(exec,binary,["items",s.path,"--args",JSON.stringify({list:args.list})]);await s.grounding.reader("list_get",items.payload,exec,binary);s.grounding.narrow(payload());
		assert.throws(()=>s.grounding.guard("list_remove_item",s.path,s.hash,"list-remove-item",args),/renumber automatically/);assert.equal(await readFile(s.path,"utf8"),before);
		for(const reply of ['yes', 'do not allow renumbering', 'never renumber surviving entries', 'Append \"allow renumbering\" to Notes.', 'keep unchanged']) {s.grounding.reset(reply,s.work);assert.ok(s.grounding.clarificationPending());}
		s.grounding.reset('In `note.md`: Delete Locate and renumber surviving entries beginning at 8.',s.work);const hash=await s.refresh();assert.doesNotThrow(()=>s.grounding.guard("list_remove_item",s.path,hash,"list-remove-item",args));
		const changed=await runIncise(exec,binary,["list-remove-item",s.path,"--args",JSON.stringify(args),"--if-match",hash]);assert.equal(changed.code,0);assert.equal((await runIncise(exec,binary,["check",s.path])).payload.hash,changed.payload.hash);assert.equal(await readFile(s.path,"utf8"),before.replace('8. Locate\n9. Scan\n10. Store','8. Scan\n9. Store'));
	}finally{await rm(s.work,{recursive:true,force:true});}
});
test("the workflow holds generic writes and opaque shell calls even if the backend ignores the reader menu",async()=>{
	const s=await fixture("library.md",'Clear Label folder in Loan checklist.');try {
		assert.throws(()=>s.grounding.guard("list_remove_item",s.path,s.hash,"list-remove-item",{list:{heading:"Loan checklist"},match:"Label folder"}));
		const events=new Map<string,any>(),pi={on(n:string,h:any){events.set(n,h);},exec} as unknown as ExtensionAPI;
		installMellumWorkflow(pi,{path:binary,source:"environment"},ctx=>ctx.model?.id==="mellum21-instruct-q8",()=>undefined,()=>undefined,undefined,s.grounding);
		const ctx={cwd:s.work,model:{id:"mellum21-instruct-q8"}};
		for(const [name,input] of [["edit",{path:s.path,edits:[]}],["write",{path:s.path,content:"Wrong"}],["bash",{command:"python3 -c 'print(1)'"}],["section_rename",{}]] as const){
			const e={toolName:name,input,toolCallId:name};assert.equal((await events.get("tool_call")(e,ctx)).block,true);assert.equal(await events.get("tool_call")(e,{...ctx,model:{id:"other"}}),undefined);
		}
		assert.equal(await events.get("tool_call")({toolName:"read",input:{path:s.path}},ctx),undefined);
		assert.equal(await events.get("tool_call")({toolName:"bash",input:{command:"pwd"}},ctx),undefined);
	}finally{await rm(s.work,{recursive:true,force:true});}
});

test("native clarification questions distinguish action choices and never claim a checker ran",()=>{
	for(const kind of ["task-clear","number-labels"] as const){
		const error=new MellumIntentClarification("held",kind);
		assert.match(error.question(),/attempted edit was not executed/);
		assert.match(error.question(),/\?/);assert.doesNotMatch(error.question(),/check status|checked clean|file unchanged/i);
	}
	assert.match(new MellumIntentClarification("held","task-clear").question(),/uncheck.*delete/);
});

test("positive plain item placement treats Check as data without disabling negated or quoted state guards",async()=>{
	const {mellumArgumentRemedy}=await import("../extension/mellum-arguments.ts");
	const args={action:"add-item",list:{heading:"Transfer stages"},text:"Check",after:"Scan"};
	for(const verb of ["place","put"]){
		assert.equal(mellumArgumentRemedy(`In Transfer stages, ${verb} the plain item Check between Scan and Store and renumber later entries consecutively. Retain the start at 8 and period markers.`,"list_edit",args),undefined);
		assert.match(mellumArgumentRemedy(`In Transfer stages, ${verb} the plain item Check between Scan and Store and renumber later entries consecutively. Retain the start at 8 and period markers.`,"list_edit",{action:"remove-item",list:args.list,match:"Store"})!,/does not request removing/);
	}
	assert.match(mellumArgumentRemedy("Set Label folder unchecked; place the plain item Check after Scan.","list_edit",{action:"remove-item",list:args.list,match:"Store"})!,/does not request removing/);
	for(const suffix of ['Do not place the plain item Check elsewhere.','The phrase "place the plain item" is quoted data.'])
		assert.match(mellumArgumentRemedy("Uncheck Label folder. "+suffix,"list_edit",args)!,/existing checkbox state/);
});
