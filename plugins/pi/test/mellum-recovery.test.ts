import assert from "node:assert/strict";
import test from "node:test";
import { mellumRecoveryRequest, mellumPreparedRequest, mellumFragmentFamily } from "../extension/mellum-recovery.ts";

test("structural fragment recovery does not require an exact in-file locator",()=>{
	const input={path:"note.md",edits:[{oldText:"Unmatched old paragraph.",newText:"Unmatched old paragraph.\n\nNew paragraph."}]};
	assert.equal(mellumFragmentFamily("edit",input),"section");
	assert.equal(mellumFragmentFamily("patch",{file_path:"note.markdown",old_string:"- First",new_string:"- First\n- Second"}),"list");
	assert.equal(mellumFragmentFamily("edit",{...input,path:"code.ts"}),undefined);
	assert.equal(mellumFragmentFamily("edit",{...input,edits:[{oldText:"old word",newText:"new word"}]}),undefined);
	assert.equal(mellumFragmentFamily("edit",{...input,edits:[{oldText:"",newText:"## New heading"}]}),undefined);
	assert.equal(mellumFragmentFamily("read",input),undefined);
});

test("prepared selection requires one declared argument-free binding and preserves explicit choices", () => {
	const binding = "literal_compound_target";
	const tool = { type: "function", function: { name: binding, parameters: {
		type: "object", properties: {}, additionalProperties: false } } };
	const payload = { tools: [tool], messages: [{ role: "user", content: "Original request" }], temperature: 0.6 };
	const original = structuredClone(payload);
	assert.deepEqual(mellumPreparedRequest(binding, payload), { ...payload,
		tool_choice: { type: "function", function: { name: binding } } });
	assert.deepEqual(payload, original);
	for (const tool_choice of ["none", "required", { type: "function", function: { name: "read" } }])
		assert.equal(mellumPreparedRequest(binding, { ...payload, tool_choice }), undefined);
	for (const properties of [{ body: { type: "string" } }, []])
		assert.equal(mellumPreparedRequest(binding, { ...payload, tools: [{ ...tool, function: {
			...tool.function, parameters: { ...tool.function.parameters, properties } } }] }), undefined);
	assert.equal(mellumPreparedRequest(binding, { ...payload, tools: [tool, tool] }), undefined);
	assert.equal(mellumPreparedRequest("undeclared", payload), undefined);
	assert.equal(mellumPreparedRequest(undefined, payload), undefined);
	assert.equal(mellumPreparedRequest(binding, { ...payload, tools: [{ ...tool, function: {
		...tool.function, parameters: { ...tool.function.parameters, required: ["body"] } } }] }), undefined);
});

test("recovery selects only a declared semantic family without constructing arguments", () => {
	for (const family of ["list", "table", "section", "frontmatter"] as const) {
		const request = { messages: [{ role: "user", content: "Original request" }], temperature: 0.6,
			tools: [{ type: "function", function: { name: `${family}_edit`, parameters: { required: ["path"] } } }] };
		const before = structuredClone(request);
		assert.deepEqual(mellumRecoveryRequest(request, family), { ...request,
			tool_choice: { type: "function", function: { name: `${family}_edit` } } });
		assert.deepEqual(request, before);
	}
});

test("recovery preserves caller choices and never invents an undeclared function", () => {
	const tools = [{ type: "function", function: { name: "list_edit" } }];
	for (const tool_choice of ["none", "required", { type: "function", function: { name: "read" } }])
		assert.equal(mellumRecoveryRequest({ tools, tool_choice }, "list"), undefined);
	assert.equal(mellumRecoveryRequest({ tools }, "section"), undefined);
	assert.equal(mellumRecoveryRequest({ tools: [{ type: "other", function: { name: "list_edit" } }] }, "list"), undefined);
	for (const payload of [null, [], "invalid", {}]) assert.equal(mellumRecoveryRequest(payload, "list"), undefined);
});
