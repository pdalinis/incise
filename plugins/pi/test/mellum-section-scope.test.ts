import assert from "node:assert/strict";
import test from "node:test";
import { spawnSync } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm } from "node:fs/promises";
import { resolve } from "node:path";
import { tmpdir } from "node:os";
import { requestedAppendScopes } from "../extension/mellum-section-scope.ts";
import { MellumGrounding } from "../extension/mellum-grounding.ts";
import { prepareInvocation } from "../extension/normalize.ts";
import { runIncise, type Exec } from "../extension/runner.ts";
import { mellumActionTools } from "../extension/mellum-tools.ts";
const sections = ["Root","Root > Work","Root > Work log","Root > Index"].map(heading=>({heading,ordinal:0}));
test("append scope uses observed longest destination names and ignores quoted payload references",()=>{
	assert.deepEqual(requestedAppendScopes('Put "Packed." at the end of Work log. Then add "Ready." to Index.',sections),new Set(["Root > Work log","Root > Index"]));
	assert.deepEqual(requestedAppendScopes('Append "Ready." to "Root > Work".',sections),new Set(["Root > Work"]));
	assert.deepEqual(requestedAppendScopes('Append "Go to Work log." to Index.',sections),new Set(["Root > Index"]));
	assert.deepEqual(requestedAppendScopes('Append "Say \\"to Work log\\"." to Index.',sections),new Set(["Root > Index"]));
	assert.deepEqual(requestedAppendScopes('Append "Ready." to Root about Work.',sections),new Set(["Root"]));
	assert.equal(requestedAppendScopes('Append this paragraph to the note.',sections),undefined);
	assert.equal(requestedAppendScopes('Append this to the parent of Work.',sections),undefined);
	assert.equal(requestedAppendScopes('Append "Ready." to Work.',[...sections,{heading:"Other > Work",ordinal:0}]),undefined);
	assert.equal(requestedAppendScopes('Append "Ready." to Work.',[...sections,{heading:"Root > Work",ordinal:1}]),undefined);
});
test("actual normalized wrong-root append refuses before mutation and correct ordinary destination remains caller-owned",async()=>{
	const root=resolve(import.meta.dirname,"../../.."),binary=resolve(root,"target/debug/incise");
	const exec:Exec=async(c,a)=>{const r=spawnSync(c,a,{encoding:"utf8"});return {code:r.status??1,stdout:r.stdout??"",stderr:r.stderr??"",killed:false,truncated:false};};
	const schemas=JSON.parse(spawnSync(binary,["schema"],{encoding:"utf8"}).stdout),work=await mkdtemp(resolve(tmpdir(),"incise-append-scope-"));
	try {
		const path=resolve(work,"note.md");await copyFile(resolve(root,"bench/synthetic/mellum-kb-independent8-v1-20261204/station.md"),path);const before=await readFile(path,"utf8");
		const grounding=new MellumGrounding(schemas);grounding.reset('In `note.md`: Put a separate paragraph reading "Crate packed." at the end of Supply run. Then put a separate paragraph reading "Links checked." at the end of Observation index.',work);
		const outline=await runIncise(exec,binary,["outline",path]);await grounding.reader("md_outline",outline.payload,exec,binary);
		const payload={tools:mellumActionTools(schemas).map(op=>({type:"function",function:op.schema}))},saved=structuredClone(payload);
		const narrowed=grounding.narrow(payload)!;assert.deepEqual(payload,saved);
		const append=(narrowed.tools as any[]).find(t=>t.function.name==="section_append").function.parameters;
		assert.deepEqual(append.properties.section.properties.heading.enum,["Field station > Supply run","Field station > Observation index"]);
		const rename=(narrowed.tools as any[]).find(t=>t.function.name==="section_rename").function.parameters;
		assert.ok(JSON.stringify(rename).includes('"Field station"'));
		const bad=prepareInvocation("section_edit",{path,action:"append",section:{heading:"Field station"},text:"\nCrate packed."},work),original=structuredClone(bad.args);
		assert.throws(()=>grounding.guard("section_append",path,String(outline.payload.hash),"section-append",bad.args),/outside the explicit section destinations/);
		assert.deepEqual(bad.args,original);assert.equal(await readFile(path,"utf8"),before);
		const good=prepareInvocation("section_edit",{path,action:"append",section:{heading:"Supply run"},text:"Crate packed."},work);
		assert.doesNotThrow(()=>grounding.guard("section_append",path,String(outline.payload.hash),"section-append",good.args));
		const changed=await runIncise(exec,binary,["section-append",path,"--args",JSON.stringify(good.args),"--if-match",String(outline.payload.hash)]);assert.equal(changed.code,0);
		const checked=await runIncise(exec,binary,["check",path]);assert.equal(checked.payload.hash,changed.payload.hash);
		assert.equal(await readFile(path,"utf8"),before.replace("Collect supplies on Wednesday. The courier fee is 11 credits.","Collect supplies on Wednesday. The courier fee is 11 credits.\n\nCrate packed."));
	} finally {await rm(work,{recursive:true,force:true});}
});
