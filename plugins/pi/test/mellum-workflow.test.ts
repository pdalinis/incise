import assert from "node:assert/strict";
import { mkdtemp, open, rm, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

import { installMellumWorkflow, MELLUM_COMPLETION, MELLUM_LEVEL_COMPLETION } from "../extension/mellum-workflow.ts";
import { modelFamily, selectProfile } from "../extension/profiles.ts";

function setup(report: Record<string, unknown> = {}, policy?: Record<string, unknown>, prepared?: (name: string) => string | undefined,
	writeBinding?: () => string | undefined) {
	const events = new Map<string, any>(), calls: unknown[] = [];
	const pi = {
		on(name: string, handler: any) { events.set(name, handler); },
		async exec(command: string, args: string[]) {
			calls.push({ command, args });
			return { code: 0, stdout: JSON.stringify(report), stderr: "", killed: false };
		},
	} as unknown as ExtensionAPI;
	installMellumWorkflow(pi, { path: "/test/incise", source: "environment" },
		ctx => ctx.model?.id === "mellum21-instruct-q8", () => policy as any, prepared ?? (() => undefined), writeBinding);
	return { events, calls, ctx: { cwd: "/tmp", model: { id: "mellum21-instruct-q8" } } };
}

test("missing structural fragment refuses before native edit while inline prose and other models remain available",async()=>{
	const work=await mkdtemp(join(tmpdir(),"incise-fragment-"));try {
		const path=join(work,"note.md");await writeFile(path,"# Notes\n\nOriginal paragraph.\n");
		const {events,ctx}=setup();events.get("before_agent_start")({prompt:`In ${path}: add a paragraph.`,systemPrompt:"Original."},ctx);
		const event={toolCallId:"fragment",toolName:"edit",input:{path,edits:[{oldText:"Missing old paragraph.",newText:"Missing old paragraph.\n\nAdded paragraph."}]}};
		const refused=await events.get("tool_call")(event,ctx);assert.equal(refused.block,true);assert.match(refused.reason,/Markdown structure/);
		assert.equal(await events.get("tool_call")(event,{...ctx,model:{id:"other"}}),undefined);
		assert.equal(await events.get("tool_call")({...event,toolCallId:"inline",input:{path,edits:[{oldText:"Original",newText:"Revised"}]}},ctx),undefined);
	}finally{await rm(work,{recursive:true,force:true});}
});

test("Mellum identity is narrow and auto remains unpromoted during qualification", () => {
	assert.equal(modelFamily({ id: "mellum21-instruct-q8" }), "mellum");
	assert.equal(selectProfile("auto", { id: "mellum21-instruct-q8" }).effective, "standard");
	assert.equal(selectProfile("safe-routed", { id: "mellum21-instruct-q8" }).effective, "safe-routed");
	for (const id of ["mellum21-thinking-q8", "mellum2-instruct-q8", "mellum21-instruct-q4"])
		assert.equal(modelFamily({ id }), "unknown");
});

test("verified fallback results get concise factual guidance without altering prepared receipts",async()=>{
	const {events,ctx}=setup({schema_version:1,hash:"same",status:"info",findings:[]});
	for(const name of ["list_edit","section_append","literal_compound_target"]){
		const result=await events.get("tool_result")({toolName:name,isError:false,content:[{type:"text",text:"Applied."}],
			details:{path:"/tmp/a.md",hash:"same",changed:true,route:"literal"}},ctx);
		assert.equal(result.content.some((p:any)=>p.text?.includes(MELLUM_COMPLETION)),name!=="literal_compound_target");
	}
});

test("verified level receipts clarify root numbers without inventing descendant values",async()=>{
	const {events,ctx}=setup({schema_version:1,hash:"same",status:"info",findings:[]});
	for(const [name,route,input] of [["section_set_level",undefined,{}],["section_set_level_target","section-set-level-target",{}],["section_edit",undefined,{action:"set-level"}],["section_append",undefined,{}]] as const){
		const event={toolName:name,input,isError:false,content:[{type:"text",text:"Actual operation."}],details:{path:"/tmp/a.md",hash:"same",changed:true,...(route?{route}:{})}};
		const result=await events.get("tool_result")(event,ctx);
		assert.equal(result.content.some((p:any)=>p.text?.includes(MELLUM_LEVEL_COMPLETION)),name!=="section_append");
		assert.equal(await events.get("tool_result")({...event,isError:true},ctx),undefined);
		assert.equal(await events.get("tool_result")(event,{...ctx,model:{id:"other"}}),undefined);
	}
	const bad=setup({schema_version:1,hash:"wrong",status:"clean",findings:[]});
	const result=await bad.events.get("tool_result")({toolName:"section_set_level",isError:false,content:[],details:{path:"/tmp/a.md",hash:"same",changed:true}},bad.ctx);
	assert.equal(result.content.some((p:any)=>p.text?.includes(MELLUM_LEVEL_COMPLETION)),false);
});

test("Mellum guidance requests one call per reply while unrelated model prompts stay unchanged",()=>{
	const {events,ctx}=setup();
	const event={prompt:"Apply both edits.",systemPrompt:"Original system."};
	const result=events.get("before_agent_start")(event,ctx);
	assert.match(result.systemPrompt,/at most one tool call in each assistant reply/);
	assert.match(result.systemPrompt,/Wait for its result before selecting the next operation/);
	assert.equal(events.get("before_agent_start")(event,{...ctx,model:{id:"other"}}),undefined);
	assert.equal(event.systemPrompt,"Original system.");
});

test("refused checkbox append selects the list family once without constructing arguments", async () => {
	const { events, ctx, calls } = setup();
	events.get("before_agent_start")({ prompt: 'In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.' }, ctx);
	const event={toolName:"section_edit",input:{action:"append",path:"note.md",section:{heading:"Evening routine"},text:"* [x] Switch off lamp"}};
	assert.equal(await events.get("tool_call")(event,{...ctx,model:{id:"other"}}),undefined);
	assert.match((await events.get("tool_call")(event,ctx)).reason,/set-checked/);
	assert.deepEqual(calls,[]);
	const payload={parallel_tool_calls:false,messages:[],tools:[{type:"function",function:{name:"list_edit",parameters:{required:["path"]}}}]};
	const original=structuredClone(payload);
	assert.equal(events.get("before_provider_request")({payload:{...payload,tool_choice:"none"}},ctx),undefined);
	assert.deepEqual(events.get("before_provider_request")({payload},ctx)?.tool_choice,{type:"function",function:{name:"list_edit"}});
	assert.deepEqual(payload,original);
	assert.equal(events.get("before_provider_request")({payload},ctx),undefined);
	assert.equal(await events.get("tool_call")({toolName:"list_edit",input:{path:"note.md",action:"set-checked",list:{heading:"Evening routine"},match:"Switch off lamp",checked:true}},ctx),undefined);
	events.get("before_agent_start")({prompt:"Ask for approval before checking the task."},ctx);
	assert.equal((await events.get("tool_call")(event,ctx)).block,true);
	assert.equal(events.get("before_provider_request")({payload},ctx),undefined);
});

test("complete prepared write selection is Mellum-only and never overrides an active policy", () => {
	const binding = "list_append_target";
	const payload = { parallel_tool_calls:false, messages: [], tools: [{ type: "function", function: { name: binding,
		parameters: { type: "object", properties: {}, additionalProperties: false } } }] };
	const { events, ctx } = setup({}, undefined, undefined, () => binding);
	assert.deepEqual(events.get("before_provider_request")({ payload }, ctx)?.tool_choice,
		{ type: "function", function: { name: binding } });
	assert.equal(events.get("before_provider_request")({ payload }, { ...ctx, model: { id: "other" } }), undefined);
	const gated = setup({}, { policy: { mode: "approval" } }, undefined, () => binding);
	assert.equal(gated.events.get("before_provider_request")({ payload }, gated.ctx), undefined);
});

test("approval veto covers foreign tools, permits inspection and leaves other models untouched", async () => {
	const { events, ctx } = setup();
	events.get("before_agent_start")({ prompt: "Ask me for approval before editing." }, ctx);
	for (const event of [
		{ toolName: "frontmatter_edit", input: { path: "a.md", key: "draft", value: true } },
		{ toolName: "bash", input: { command: "python change_notes.py" } },
		{ toolName: "write", input: { path: "a.md", content: "# New" } },
	]) {
		assert.equal((await events.get("tool_call")(event, ctx)).block, true);
		assert.equal(await events.get("tool_call")(event, { ...ctx, model: { id: "other" } }), undefined);
	}
	assert.equal(await events.get("tool_call")({ toolName: "read", input: { path: "a.md" } }, ctx), undefined);
});

test("resolved prerequisites replace the initial policy rather than blocking an authorized edit", async () => {
	const { events, ctx } = setup({}, { policy: undefined });
	events.get("before_agent_start")({ prompt: 'If the heading "Journal" exists, append a sentence.' }, ctx);
	assert.equal(await events.get("tool_call")({ toolName: "section_append_target", input: {} }, ctx), undefined);
});

test("a prepared request also vetoes unexpected base mutators before I/O", async () => {
	const { events, ctx, calls } = setup({}, undefined, () => "Use the active prepared operation.");
	events.get("before_agent_start")({ prompt: "Apply the requested structured edit." }, ctx);
	for (const toolName of ["table_edit", "list_edit", "section_edit", "frontmatter_edit"]) {
		assert.equal((await events.get("tool_call")({ toolName, input: { path: "/tmp/a.md", action: "delete" } }, ctx)).block, true);
	}
	assert.equal(await events.get("tool_call")({ toolName: "section_append_target", input: {} }, ctx), undefined);
	assert.deepEqual(calls, []);
});

test("actual tool-call hook refuses cross-family rewrites and missing child positions before execution", async () => {
	const { events, ctx, calls } = setup();
	events.get("before_agent_start")({ prompt: 'Under Errands, insert "Collect parcel" after "Buy tea".' }, ctx);
	assert.equal((await events.get("tool_call")({ toolName: "section_edit",
		input: { action: "replace-body", text: "replacement", overwrite: true } }, ctx)).block, true);
	assert.equal(await events.get("tool_call")({ toolName: "list_edit",
		input: { action: "add-item", text: "Collect parcel", after: "Buy tea" } }, ctx), undefined);
	assert.equal((await events.get("tool_call")({ toolName: "section_append",
		input: { section: { heading: "Errands" }, text: "- [ ] Collect parcel" } }, ctx)).block, true);
	assert.equal(await events.get("tool_call")({ toolName: "list_add_item",
		input: { text: "Collect parcel", after: "Buy tea", list: { heading: "Errands" } } }, ctx), undefined);
	events.get("before_agent_start")({ prompt: 'Create a final child section called "Equipment" inside Observatory.' }, ctx);
	assert.equal((await events.get("tool_call")({ toolName: "section_edit",
		input: { action: "insert", new_heading: "Equipment" } }, ctx)).block, true);
	assert.equal(await events.get("tool_call")({ toolName: "section_edit",
		input: { action: "insert", position: "last-child", new_heading: "Equipment" } }, ctx), undefined);
	assert.deepEqual(calls, []);
});

test("structural replacement is blocked while an edit inside an existing paragraph remains usable", async () => {
	const work = await mkdtemp(join(tmpdir(), "incise-mellum-guard-"));
	try {
		const path = join(work, "a.md");
		await writeFile(path, "# Notes\n\nOriginal prose.\n");
		const { events, ctx } = setup();
		events.get("before_agent_start")({ prompt: "Make the requested correction." }, ctx);
		const event = (oldText: string, newText: string) => ({ toolName: "edit", input: { path, edits: [{ oldText, newText }] } });
		assert.equal((await events.get("tool_call")(event("# Notes", "# Archive"), ctx)).block, true);
		assert.equal(await events.get("tool_call")(event("Original", "Revised"), ctx), undefined);
	} finally { await rm(work, { recursive: true, force: true }); }
});

test("a refused generic task edit gets one corrective selection, preserving policy and caller choice", async () => {
	const work = await mkdtemp(join(tmpdir(), "incise-mellum-recovery-"));
	try {
		const path = join(work, "note.md");
		await writeFile(path, "# Errands\n\n- [ ] Buy tea\n");
		const { events, ctx } = setup();
		const start = (prompt: string) => events.get("before_agent_start")({ prompt }, ctx);
		const call = { toolName: "edit", input: { path, edits: [{ oldText: "- [ ] Buy tea", newText: "- [x] Buy tea" }] } };
		const payload = { parallel_tool_calls:false, tools: [{ type: "function", function: { name: "list_edit" } }] };
		start('Mark "Buy tea" done, then update metadata.');
		assert.equal((await events.get("tool_call")(call, ctx)).block, true);
		for (const tool_choice of ["none", "required", { type: "function", function: { name: "read" } }])
			assert.equal(events.get("before_provider_request")({ payload: { ...payload, tool_choice } }, ctx), undefined);
		assert.equal(events.get("before_provider_request")({ payload }, { ...ctx, model: { id: "other" } }), undefined);
		assert.deepEqual(events.get("before_provider_request")({ payload }, ctx), { ...payload,
			tool_choice: { type: "function", function: { name: "list_edit" } } });
		assert.equal(events.get("before_provider_request")({ payload }, ctx), undefined);
		assert.equal((await events.get("tool_call")(call, ctx)).block, true);
		start("Inspect the note without editing.");
		assert.equal(events.get("before_provider_request")({ payload }, ctx), undefined);
		start("Ask me for approval before editing. Do not edit yet.");
		assert.equal((await events.get("tool_call")(call, ctx)).block, true);
		assert.equal(events.get("before_provider_request")({ payload }, ctx), undefined);
	} finally { await rm(work, { recursive: true, force: true }); }
});

test("checker receipts retain findings, refuse stale-hash claims and never repair", async () => {
	for (const hash of ["same", "changed-externally"]) {
		const report = { schema_version: 1, hash, status: "info", findings: [{ code: "table.ragged_alignment", repair_class: "explicit" }] };
		const { events, calls, ctx } = setup(report);
		const result = await events.get("tool_result")({ toolName: "list_edit", isError: false,
			details: { path: "/tmp/a.md", hash: "same", changed: true }, content: [{ type: "text", text: "Applied." }] }, ctx);
		assert.equal(result.details.verification.verified, hash === "same");
		assert.deepEqual(result.details.verification.report, report);
		assert.deepEqual(calls, [{ command: "/test/incise", args: ["check", "/tmp/a.md", "--json"] }]);
		assert.match(result.content.at(-1).text, hash === "same" ? /info; 1 finding/ : /could not be verified/);
	}
});

test("successful builtin prose edits receive a final hash-bound checker receipt", async () => {
	const work = await mkdtemp(join(tmpdir(), "incise-mellum-prose-check-"));
	try {
		const path = join(work, "a.md");
		const before = "# Notes\n\nOriginal prose.\n", after = "# Notes\n\nUpdated! prose.\n";
		await writeFile(path, before);
		const hash = createHash("sha256").update(after).digest("hex");
		const { events, calls, ctx } = setup({ schema_version: 1, hash, status: "clean", findings: [] });
		events.get("before_agent_start")({ prompt: "Correct the wording inside the existing paragraph." }, ctx);
		assert.equal(await events.get("tool_call")({ toolName: "edit", toolCallId: "prose",
			input: { path, edits: [{ oldText: "Original", newText: "Updated!" }] } }, ctx), undefined);
		const file = await open(path, "r+");
		try { await file.write(Buffer.from("Updated!"), 0, 8, before.indexOf("Original")); }
		finally { await file.close(); }
		const result = await events.get("tool_result")({ toolName: "edit", toolCallId: "prose",
			isError: false, content: [{ type: "text", text: "Updated." }] }, ctx);
		assert.equal(result.details.hash, hash);
		assert.equal(result.details.verification.verified, true);
		assert.equal(result.details.mutationSource, "generic-prose-edit");
		assert.deepEqual(calls, [{ command: "/test/incise", args: ["check", path, "--json"] }]);
	} finally { await rm(work, { recursive: true, force: true }); }
});


test("serial default is Mellum-only and preserves explicit caller values",()=>{
 const {events,ctx}=setup();const payload={messages:[],tools:[{type:"function",function:{name:"read"}}]};
 assert.deepEqual(events.get("before_provider_request")({payload},ctx),{...payload,parallel_tool_calls:false});
 assert.equal(events.get("before_provider_request")({payload},{...ctx,model:{id:"other"}}),undefined);
 for(const parallel_tool_calls of [true,false])assert.equal(events.get("before_provider_request")({payload:{...payload,parallel_tool_calls}},ctx),undefined);
});
