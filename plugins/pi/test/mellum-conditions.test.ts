import assert from "node:assert/strict";
import test from "node:test";
import { mellumConditionalAppend } from "../extension/mellum-conditions.ts";
import { senseNovaRequestPolicy } from "../extension/request-policy.ts";
import { bindLiteralRequest } from "../extension/literal-binding.ts";

test("complete direct-child conditions accept equivalent owned forms",()=>{
	for(const predicate of ['Evidence is a child of Project','Evidence remains a child of Project',
		'Evidence is still a direct child of Project','Evidence remains directly under Project',
		'Project contains Evidence as a direct child']) {
		for(const prefix of ['If','Only if','Provided that','Assuming that']) {
			const prompt=`${prefix} ${predicate}, append "Checked." to Project's own body. Otherwise leave the file unchanged.`;
			assert.deepEqual(mellumConditionalAppend(prompt),{kind:"append",section:"Project",requiredChild:"Evidence",text:"Checked."},prompt);
			assert.equal(senseNovaRequestPolicy(prompt,true)?.mode,"conditional");
		}
	}
	assert.deepEqual(mellumConditionalAppend('Append "Checked." to "Notes > Project" only if "Evidence" is a direct child of "Notes > Project". Otherwise leave the document alone.'),
		{kind:"append",section:"Notes > Project",requiredChild:"Evidence",text:"Checked."});
	assert.deepEqual(mellumConditionalAppend('In `note.md`: If Evidence remains a child of Project, add "Checked." at the end of Project\'s own body. If not, leave it untouched.'),
		{kind:"append",section:"Project",requiredChild:"Evidence",text:"Checked."});
});

test("extra, negative, mismatched-owner and multiline conditions never prepare",()=>{
	const original='If Evidence is a child of Project, append "Checked." to Project\'s own body. Otherwise leave the file unchanged.';
	for(const prompt of [original.replace('is a child','is not a child'),original.replace('of Project,','of Project and approved is true,'),
		original.replace("to Project's","to Other's"),original+' Then delete Other.',
		original.replace('append "Checked."','append "Checked." and delete Other'),
		original.replace('"Checked."','"First.\\nSecond."'),original+'\nAlso update metadata.',
		'If Evidence is a child of Project, append "Checked." to Project only after approval.',
		'Assuming that Evidence is a child of Project and approval was given, append "Checked." to Project.'])
		assert.equal(mellumConditionalAppend(prompt),undefined,prompt);
	assert.equal(senseNovaRequestPolicy('Assuming that an unknown prerequisite holds, edit `note.md`.',true)?.mode,'conditional');
	assert.equal(senseNovaRequestPolicy('Assuming that an unknown prerequisite holds, edit `note.md`.'),undefined);
	assert.equal(senseNovaRequestPolicy('Append "Assuming that this works." to Project.',true),undefined);
});

test("actual observed unique parent and direct-child relation are still mandatory",async()=>{
	const request=mellumConditionalAppend('If Evidence is a child of Project, append "Checked." to Project.');assert.ok(request);
	const hash='a'.repeat(64),parent={heading:'Project',path:'Notes > Project'},child={heading:'Evidence',path:'Notes > Project > Evidence'};
	const readers=(value:any[])=>({outline:async()=>({hash,value}),lists:async()=>undefined,items:async()=>undefined});
	const bound=await bindLiteralRequest(request,readers([parent,child]));
	assert.equal(bound?.hash,hash);assert.equal(bound?.operation,'section-append');
	assert.deepEqual(bound?.arguments,{section:'Notes > Project',text:'Checked.'});
	assert.equal(await bindLiteralRequest(request,readers([parent])),undefined);
	assert.equal(await bindLiteralRequest(request,readers([parent,{...child,path:'Notes > Project > Branch > Evidence'}])),undefined);
	assert.equal(await bindLiteralRequest(request,readers([parent,{...parent},child])),undefined);
});


test("provided paragraph form owns the complete condition and emphatic target",async()=>{
 const prompt='Provided References is a direct child of Rain monitoring, append "Instructions reviewed." as a paragraph to Rain monitoring itself. Otherwise make no changes.';
 const parsed=mellumConditionalAppend(prompt);
 assert.deepEqual(parsed,{kind:"append",section:"Rain monitoring",requiredChild:"References",text:"Instructions reviewed."});
 assert.equal(senseNovaRequestPolicy(prompt,true)?.mode,"conditional");
 const hash="b".repeat(64),parent={heading:"Rain monitoring",path:"Station > Rain monitoring"};
 const readers=(value:any[])=>({outline:async()=>({hash,value}),lists:async()=>undefined,items:async()=>undefined});
 const bound=await bindLiteralRequest(parsed!,readers([parent,{heading:"References",path:"Station > Rain monitoring > References"}]));
 assert.equal(bound?.hash,hash);assert.equal(bound?.operation,"section-append");
 assert.equal(await bindLiteralRequest(parsed!,readers([parent,{heading:"References",path:"Station > Rain monitoring > Branch > References"}])),undefined);
 for(const bad of [prompt+' Then remove Supply run.',prompt.replace('to Rain monitoring itself','to Observation index itself'),
  prompt.replace('is a direct child','is not a direct child'),prompt.replace('of Rain monitoring,','of Rain monitoring and approved is true,'),
  prompt.replace('itself.','itself after approval.')])assert.equal(mellumConditionalAppend(bad),undefined,bad);
 assert.deepEqual(mellumConditionalAppend('Provided "Refs" is a direct child of "Project itself", append "Checked." as a new paragraph to "Project itself".'),
  {kind:"append",section:"Project itself",requiredChild:"Refs",text:"Checked."});
});
