import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import test from "node:test";
import { compile } from "@earendil-works/pi-schema";
import { MellumGrounding } from "../extension/mellum-grounding.ts";
import { mellumArgumentRemedy } from "../extension/mellum-arguments.ts";
import { runIncise, type Exec } from "../extension/runner.ts";
import type { ToolSchema } from "../extension/schemas.ts";
import { inspectBeforeEdit } from "../extension/workflow-inspection.ts";
import { mellumActionTools } from "../extension/mellum-tools.ts";

const binary = resolve(import.meta.dirname,"../../../target/debug/incise");
const exec: Exec = async (command,args) => {
	const result = spawnSync(command,args,{encoding:"utf8"});
	return {code:result.status ?? 1,stdout:result.stdout ?? "",stderr:result.stderr ?? String(result.error ?? ""),killed:false,truncated:false};
};
const measured: ToolSchema[] = JSON.parse(spawnSync(binary,["schema"],{encoding:"utf8"}).stdout);
const tools = measured.map(schema => ({type:"function",function:structuredClone(schema)}));
const payload = () => ({messages:[],tools:structuredClone(tools)});
const valid = (request: any,name: string,args: unknown) => compile(request.tools.find((t: any) => t.function.name === name).function.parameters).check(args);
const fixture = "# Notebook\n\n## Prep\n\n1. [ ] Open room\n   1. [x] Wipe desk\n2. [ ] Lock door\n\n## Projects\n\n### Atlas\n\n#### Sources\n\nSource.\n\n##### Review\n\nReview.\n\n#### Record\n\nRecord.\n\n## Catalogue\n\n| Work | Count | Owner |\n| --- | --- | --- |\n| Dusk \\| Dawn | 2 | Rae |\n| Notebook | 1 | Sol |\n";

async function setup() {
	const root=await mkdtemp(join(tmpdir(),"incise-mellum-grounding-"));
	const path=join(root,"note.md");await writeFile(path,fixture);
	const grounding=new MellumGrounding(measured);grounding.reset('In `note.md`: apply the requested edit.',root);
	const read=async (name: string,command: string) => {
		const result=await runIncise(exec,binary,[command,path]);assert.equal(result.code,0);
		return grounding.reader(name,result.payload,exec,binary);
	};
	return {root,path,grounding,read};
}

test("private action unions require set-checked's boolean without changing public schemas", () => {
	const before=structuredClone(measured),grounding=new MellumGrounding(measured),request=payload();
	const narrowed=grounding.narrow(request);
	const args={path:"note.md",action:"set-checked",list:{heading:"Prep"},match:"Wipe desk",checked:false};
	assert.equal(valid(narrowed,"list_edit",args),true);
	assert.equal(valid(narrowed,"list_edit",{...args,checked:undefined}),false);
	const {checked,...withoutChecked}=args;
	assert.equal(valid(narrowed,"list_edit",{...withoutChecked,action:"remove-item"}),true);
	assert.deepEqual(measured,before);assert.deepEqual(request,payload());
});

test("pre-choice schemas use real source without presenting a JSON replacement document",async()=>{
	const s=await setup();try {
		const request={messages:[{role:"system",content:"Original system."}],tools:mellumActionTools(measured).map(op=>({type:"function",function:op.schema}))};
		const before=structuredClone(request),bytes=await readFile(s.path);let calls=0;
		const counting: Exec=async(...args)=>{calls++;return exec(...args);};
		await s.grounding.preload(request,counting,binary);const after=s.grounding.narrow(request) as any;
		assert.ok(calls>=6);const count=calls;await s.grounding.preload(request,counting,binary);assert.equal(calls,count);
		assert.deepEqual(after.messages,request.messages);
		assert.match(JSON.stringify(after.tools),/Notebook > Projects > Atlas > Record/);
		assert.match(JSON.stringify(after.tools),/Wipe desk/);assert.match(JSON.stringify(after.tools),/Dusk/);
		assert.match(JSON.stringify(after.tools),/actual table column order/);
		assert.equal(valid(after,"list_set_checked",{path:s.path,list:{heading:"Notebook > Prep"},match:"Wipe desk",checked:false}),true);
		assert.equal(valid(after,"list_set_checked",{path:s.path,list:{heading:"Notebook > Prep"},match:"Wipe desk', ",checked:false}),false);
		assert.deepEqual(request,before);assert.deepEqual(await readFile(s.path),bytes);
		const outline=await runIncise(exec,binary,["outline",s.path]);
		const changed=await runIncise(exec,binary,["section-append",s.path,"--args",JSON.stringify({section:"Notebook > Projects > Atlas > Record",text:"Recorded."}),"--if-match",String(outline.payload.hash)]);assert.equal(changed.code,0);
		assert.equal((await runIncise(exec,binary,["check",s.path])).payload.hash,changed.payload.hash);
		s.grounding.changed(s.path,String(changed.payload.hash));await s.grounding.preload(request,counting,binary);assert.ok(calls>count);
		const refreshed=calls;await s.grounding.preload(request,counting,binary);assert.equal(calls,refreshed);
		s.grounding.narrow(request);assert.doesNotThrow(()=>s.grounding.guard("section_append",s.path,String(changed.payload.hash)));
		assert.throws(()=>s.grounding.guard("section_append",s.path,String(outline.payload.hash)),/bytes changed/);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("preloading never reads for prepared bindings or explicit no-read instructions",async()=>{
	const s=await setup();try {
		const fail: Exec=async()=>{throw new Error("Unexpected file read");};
		await s.grounding.preload({tools:[{type:"function",function:{name:"section_append_target"}}]},fail,binary);
		s.grounding.reset('In `note.md`: Do not read or inspect this file yet.',s.root);
		await s.grounding.preload(payload(),fail,binary);
		assert.equal((s.grounding.narrow(payload()) as any).messages.length,0);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("fallback payload and negative-operation guards preserve explicit compound edits",()=>{
	for(const text of ["One\nTwo","One\rTwo","3. Existing", "- [ ] Existing", "[x] Existing", "[ ]"])
		assert.match(mellumArgumentRemedy('Add a new item.',"list_edit",{action:"add-item",text})!,/one unmarked line/);
	assert.match(mellumArgumentRemedy('Clear the tick on "Polish" in Prep. Leave Backup intact.',"list_edit",{action:"add-item",text:"Polish"})!,/existing checkbox/);
	assert.match(mellumArgumentRemedy('Erase just "Polish" from the nested prep list.',"list_edit",{action:"add-item",text:"Start"})!,/removes existing/);
	assert.match(mellumArgumentRemedy('Remove Old from Jobs. Retain the two remaining rows.',"table_edit",{action:"update-cell",value:"REMOVED"})!,/whole table row/);
	assert.match(mellumArgumentRemedy('Raise Review to heading level4.',"section_edit",{action:"rename",new_heading:"New"})!,/heading levels/);
	assert.equal(mellumArgumentRemedy('Mark "Polish" checked and add "Put away" as a new item.',"list_edit",{action:"add-item",text:"Put away"}),undefined);
	assert.equal(mellumArgumentRemedy('Remove Old row and update New cell to5.',"table_edit",{action:"update-cell",value:"5"}),undefined);
	assert.equal(mellumArgumentRemedy('Raise Review and rename it to Results.',"section_edit",{action:"rename",new_heading:"Results"}),undefined);
	assert.match(mellumArgumentRemedy('Rewrite only the opening body of Project to "New." Leave children intact.',"edit",{path:"note.md"})!,/section_edit action replace-body/);
	assert.equal(mellumArgumentRemedy('Correct spelling inside the existing paragraph.',"edit",{path:"note.md"}),undefined);
});

test("actual outline shows full sibling paths, levels and constrained source addresses",async () => {
	const s=await setup();try {
		const view=await s.read("md_outline","outline"),text=String(view.text);
		assert.match(text,/Notebook > Projects > Atlas > Record/);
		assert.doesNotMatch(text,/Sources > Review > Record/);
		const request=s.grounding.narrow(payload());
		const args={path:s.path,action:"rename",section:{heading:"Notebook > Projects > Atlas > Record"},new_heading:"Log"};
		assert.equal(valid(request,"section_edit",args),true);
		assert.equal(valid(request,"section_edit",{...args,section:{heading:"Notebook > Prep > Projects > Atlas > Record"}}),false);
		assert.match(text,/"level":5/);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("actual items narrow exact selectors and preserve checked, nesting and parent metadata",async () => {
	const s=await setup();try {
		const view=await s.read("md_lists","lists"),text=String(view.text);
		assert.match(text,/"text":"Wipe desk","depth":1,"parent":0,"checked":true/);
		assert.deepEqual((view.grounding as any).readers,["lists","items"]);
		const request=s.grounding.narrow(payload());
		const args={path:s.path,action:"set-checked",list:{heading:"Notebook > Prep"},match:"Wipe desk",checked:false};
		assert.equal(valid(request,"list_edit",args),true);
		for(const match of ["Wipe desk', ","[x] Wipe desk","Wipe desk`", "Unknown"])
			assert.equal(valid(request,"list_edit",{...args,match}),false);
		assert.equal(valid(request,"list_edit",{...args,checked:undefined}),false);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("actual source cells constrain selector columns and retain escaped literal pipes",async () => {
	const s=await setup();try {
		const view=await s.read("md_tables","tables");assert.ok((view.grounding as any).reports.length);
		const request=s.grounding.narrow(payload());
		const args={path:s.path,action:"update-cell",table:{heading:"Notebook > Catalogue"},where:{Work:"Dusk \\| Dawn"},column:"Owner",value:"Kai"};
		assert.equal(valid(request,"table_edit",args),true);
		assert.equal(valid(request,"table_edit",{...args,where:{Owner:"Dusk \\| Dawn"}}),false);
		assert.equal(valid(request,"table_edit",{...args,where:{Work:"Dusk | Dawn"}}),false);
		assert.equal(valid(request,"table_edit",{...args,column:"Person"}),false);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("hash-bound grounding rejects changed files and another path, without writing",async () => {
	const s=await setup();try {
		const view=await s.read("md_lists","lists");s.grounding.narrow(payload());
		assert.doesNotThrow(()=>s.grounding.guard("list_edit",s.path,String(view.hash)));
		assert.throws(()=>s.grounding.guard("list_edit",join(s.root,"other.md"),String(view.hash)),/No edit was attempted/);
		await s.read("md_lists","lists");s.grounding.narrow(payload());
		// External-update simulation: this is deliberately outside the operation under test.
		await writeFile(s.path,fixture+"\nConcurrent update.\n");
		const bytes=await readFile(s.path),hash=createHash("sha256").update(bytes).digest("hex");
		assert.throws(()=>s.grounding.guard("list_edit",s.path,hash),/bytes changed/);
		assert.deepEqual(await readFile(s.path),bytes);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("real inspection and guarded mutation change one existing nested checkbox and check final bytes",async()=>{
	const s=await setup();try {
		const beforeCheck=await runIncise(exec,binary,["check",s.path]);assert.equal(beforeCheck.code,0);
		await s.read("md_lists","lists");s.grounding.narrow(payload());
		const args={list:{heading:"Notebook > Prep",ordinal:0},match:"Wipe desk",checked:false};
		const inspection=await inspectBeforeEdit(exec,binary,"list-set-checked",s.path,args,undefined,
			(reader,packet)=>s.grounding.reader(reader,packet,exec,binary,undefined,args));
		s.grounding.guard("list_edit",s.path,inspection.hash);
		const result=await runIncise(exec,binary,["list-set-checked",s.path,"--args",JSON.stringify(args),"--if-match",inspection.hash]);
		assert.equal(result.code,0);s.grounding.changed(s.path,String(result.payload.hash));
		assert.equal(await readFile(s.path,"utf8"),fixture.replace("1. [x] Wipe desk","1. [ ] Wipe desk"));
		const checked=await runIncise(exec,binary,["check",s.path]);
		assert.equal(checked.code,0);assert.equal(checked.payload.hash,result.payload.hash);
		assert.equal(checked.payload.status,beforeCheck.payload.status);
		assert.deepEqual(checked.payload.findings,beforeCheck.payload.findings);
		// Another call from that same model batch must not reuse its old source enums.
		assert.throws(()=>s.grounding.guard("list_edit",s.path,String(result.payload.hash)),/bytes changed/);
		assert.throws(()=>s.grounding.guard("section_edit",s.path,String(result.payload.hash)),/bytes changed/);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("grounding requires the one explicit requested document and rejects mixed-hash enrichment",async () => {
	const s=await setup();try {
		const original=await runIncise(exec,binary,["lists",s.path]);
		const other={...original.payload,path:join(s.root,"other.md")};
		assert.deepEqual(await s.grounding.reader("md_lists",other,exec,binary),other);
		const changed: Exec=async (command,args,options)=>{
			const result=await exec(command,args,options);const p=JSON.parse(result.stdout);p.hash="f".repeat(64);
			return {...result,stdout:JSON.stringify(p)};
		};
		assert.deepEqual(await s.grounding.reader("md_lists",original.payload,changed,binary),original.payload);
		const request=s.grounding.narrow(payload());
		assert.equal(valid(request,"list_edit",{path:s.path,action:"set-checked",list:{heading:"Unobserved"},match:"Unknown",checked:false}),true);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("item erasure and repositioning never authorize whole-section replacement",()=>{
	for(const prompt of ['Erase just "Wipe desk" from the nested prep list.','Place Rest between Bake and Cool, keeping consecutive numbers.',
		'Drop the completed child item but retain its parent.','Do not replace the body; change one task.'])
		assert.match(mellumArgumentRemedy(prompt,"section_edit",{action:"replace-body",text:"rewritten",overwrite:true})!,/not executed/);
	for(const body of ["## Prep\n\nNew.","Title\n=====\n\nNew."])
		assert.match(mellumArgumentRemedy("Replace the Prep section body.","section_edit",{action:"replace-body",text:body,overwrite:true})!,/cannot contain a heading/);
	assert.equal(mellumArgumentRemedy("Replace the Prep section body.","section_edit",{action:"replace-body",text:"```md\n## Example\n```",overwrite:true}),undefined);
	for(const prompt of ['Don’t rewrite the body; just remove one item.','Avoid replacing the body.','Never completely rewrite the body.'])
		assert.match(mellumArgumentRemedy(prompt,"section_edit",{action:"replace-body",text:"rewritten",overwrite:true})!,/not executed/);
});

test("duplicate full section paths require actual ordinals and skipped heading levels stay valid",async()=>{
	const s=await setup();try {
		await writeFile(s.path,"## Root\n\n#### Repeated\n\nFirst.\n\n#### Repeated\n\nSecond.\n");
		await s.read("md_outline","outline");const request=s.grounding.narrow(payload());
		const args={path:s.path,action:"rename",section:{heading:"Root > Repeated",ordinal:1},new_heading:"Other"};
		assert.equal(valid(request,"section_edit",args),true);
		assert.equal(valid(request,"section_edit",{...args,section:{heading:"Root > Repeated"}}),false);
		assert.equal(valid(request,"section_edit",{...args,section:{heading:"Root > Repeated",ordinal:2}}),false);
		const result=await runIncise(exec,binary,["section-rename",s.path,"--args",JSON.stringify({section:args.section,heading:"Other"})]);
		assert.equal(result.code,0);assert.equal(await readFile(s.path,"utf8"),"## Root\n\n#### Repeated\n\nFirst.\n\n#### Other\n\nSecond.\n");
		const check=await runIncise(exec,binary,["check",s.path]);assert.equal(check.code,0);assert.equal(check.payload.hash,result.payload.hash);
	} finally {await rm(s.root,{recursive:true,force:true});}
});

test("a table_get for ordinal1 never supplies ordinal0's source enum",async()=>{
	const s=await setup();try {
		await writeFile(s.path,fixture+"\nSeparate record.\n\n| Work | Count | Owner |\n| --- | --- | --- |\n| Second | 9 | Tao |\n");
		const args={table:{heading:"Notebook > Catalogue",ordinal:1}};
		const result=await runIncise(exec,binary,["rows",s.path,"--args",JSON.stringify(args)]);assert.equal(result.code,0);
		await s.grounding.reader("table_get",result.payload,exec,binary,undefined,args);
		const request=s.grounding.narrow(payload()),call={path:s.path,action:"update-cell",table:args.table,where:{Work:"Second"},column:"Owner",value:"Kai"};
		assert.equal(valid(request,"table_edit",call),true);
		assert.equal(valid(request,"table_edit",{...call,table:{...args.table,ordinal:0}}),false);
	} finally {await rm(s.root,{recursive:true,force:true});}
});
