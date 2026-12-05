import assert from "node:assert/strict";
import test from "node:test";
import { spawnSync } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm } from "node:fs/promises";
import { resolve } from "node:path";
import { tmpdir } from "node:os";
import { compile } from "@earendil-works/pi-schema";
import { MellumGrounding } from "../extension/mellum-grounding.ts";
import { mellumArgumentRemedy, mellumTaskInsertionRequested } from "../extension/mellum-arguments.ts";
import { mellumActionTools } from "../extension/mellum-tools.ts";
import { runIncise, type Exec } from "../extension/runner.ts";
import { inspectBeforeEdit } from "../extension/workflow-inspection.ts";
import type { ToolSchema } from "../extension/schemas.ts";

const root=resolve(import.meta.dirname,"../../.."),binary=resolve(root,"target/debug/incise");
const exec:Exec=async(command,args)=>{const r=spawnSync(command,args,{encoding:"utf8"});return {code:r.status??1,stdout:r.stdout??"",stderr:r.stderr??"",killed:false,truncated:false};};
const schemas:ToolSchema[]=JSON.parse(spawnSync(binary,["schema"],{encoding:"utf8"}).stdout);

test("only affirmative task intent permits introducing a checkbox into a plain list",()=>{
	for(const prompt of ['Add an unchecked task to Steps.','Insert a checked checkbox after Build.','Add a task after Build.'])assert.equal(mellumTaskInsertionRequested(prompt),true,prompt);
	for(const prompt of ['Insert "pending" after Build in Steps.','Insert Wait without a checkbox.','Insert Wait, not as a checked task.','Add an item in "Task queue".'])assert.equal(mellumTaskInsertionRequested(prompt),false,prompt);
	for(const prompt of ['Insert Wait after Build in Steps.','Add "Remove me" to Steps. Do not remove other items.'])
		assert.match(mellumArgumentRemedy(prompt,"list_edit",{action:"remove-item",match:"Wait"})!,/does not request removing/);
	for(const prompt of ['Insert Wait and remove Old in Steps.','Replace Old with Wait in Steps.'])
		assert.equal(mellumArgumentRemedy(prompt,"list_edit",{action:"remove-item",match:"Old"}),undefined,prompt);
});

test("real list readers constrain plain checked arguments without changing caller data or explicit task intent",async()=>{
	const work=await mkdtemp(resolve(tmpdir(),"incise-plain-list-"));
	try {
		const path=resolve(work,"note.md");await copyFile(resolve(root,"bench/synthetic/mellum-kb-independent8-v1-20261204/station.md"),path);
		const grounding=new MellumGrounding(schemas),list={heading:"Field station > Sampling sequence",ordinal:0};
		const args={list,text:"Pause",after:"Measure",checked:false},original=structuredClone(args),before=await readFile(path,"utf8");
		const packet=()=>({tools:[...schemas,...mellumActionTools(schemas).map(op=>op.schema)].map(schema=>({type:"function",function:structuredClone(schema)}))});
		const refresh=async(prompt:string)=>{
			grounding.reset(prompt,work);
			const read=await runIncise(exec,binary,["lists",path]);assert.equal(read.code,0);
			await grounding.reader("md_lists",read.payload,exec,binary);
			return grounding.narrow(packet()) as any;
		};
		const request=await refresh('In `note.md`: Insert "pending" after Measure in Sampling sequence.');
		const valid=(name:string,args:unknown)=>compile(request.tools.find((t:any)=>t.function.name===name).function.parameters).check(args);
		assert.equal(valid("list_add_item",{path,...args}),false);
		assert.equal(valid("list_edit",{path,action:"add-item",...args}),false);
		const {checked,...plain}=args;
		assert.equal(valid("list_add_item",{path,...plain}),true);
		assert.equal(valid("list_add_item",{path,...args,list:{heading:"Field station > Opening checks",ordinal:0}}),false); // anchor belongs to a different list
		assert.equal(valid("list_add_item",{path,...args,after:"Start recorder",list:{heading:"Field station > Opening checks",ordinal:0}}),true);
		const actual=await inspectBeforeEdit(exec,binary,"list-add-item",path,args,undefined,
			(name,payload)=>grounding.reader(name,payload,exec,binary));
		assert.throws(()=>grounding.guard("list_add_item",path,actual.hash,"list-add-item",args),/checked:false creates an unchecked task/);
		assert.throws(()=>grounding.guard("list_edit",path,actual.hash,"list-add-item",args),/plain list/);
		assert.deepEqual(args,original);assert.equal(await readFile(path,"utf8"),before);
		assert.doesNotThrow(()=>grounding.guard("list_add_item",path,actual.hash,"list-add-item",plain));
		const added=await runIncise(exec,binary,["list-add-item",path,"--args",JSON.stringify(plain),"--if-match",actual.hash]);assert.equal(added.code,0);
		const checkedResult=await runIncise(exec,binary,["check",path]);assert.equal(checkedResult.payload.hash,added.payload.hash);
		assert.equal(await readFile(path,"utf8"),before.replace("5) Measure\n6) Disconnect","5) Measure\n6) Pause\n7) Disconnect"));
		const taskRequest=await refresh('In `note.md`: Add an unchecked task after Measure in Sampling sequence.');
		const taskArgs={...args,text:"Check meter"};
		assert.equal(compile(taskRequest.tools.find((t:any)=>t.function.name==="list_add_item").function.parameters).check({path,...taskArgs}),true);
		const fresh=await runIncise(exec,binary,["lists",path]);
		assert.doesNotThrow(()=>grounding.guard("list_add_item",path,String(fresh.payload.hash),"list-add-item",taskArgs));
		const task=await runIncise(exec,binary,["list-add-item",path,"--args",JSON.stringify(taskArgs),"--if-match",String(fresh.payload.hash)]);assert.equal(task.code,0);
		assert.equal((await runIncise(exec,binary,["check",path])).payload.hash,task.payload.hash);
		assert.equal(await readFile(path,"utf8"),before.replace("5) Measure\n6) Disconnect","5) Measure\n6) [ ] Check meter\n7) Pause\n8) Disconnect"));
	}finally{await rm(work,{recursive:true,force:true});}
});
