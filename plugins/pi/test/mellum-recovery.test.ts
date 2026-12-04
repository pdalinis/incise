import assert from "node:assert/strict";
import test from "node:test";
import { mellumRecoveryRequest } from "../extension/mellum-recovery.ts";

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
