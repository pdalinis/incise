import assert from "node:assert/strict";
import test from "node:test";
import { approvalRequestPayload } from "../extension/sensenova-workflow.ts";

const payload = () => ({
	model: "local", messages: [{ role: "user", content: "original request" }],
	tools: ["read", "bash", "approval_request_target"].map(name => ({ type: "function", function: { name } })),
	temperature: 1, max_tokens: 4096, parallel_tool_calls: false,
});

test("simple approval selects the advertised read-only action and preserves the request", () => {
	const original = payload();
	const selected = approvalRequestPayload('Append "Keep: literal **content**." to Notes in guide.md. Ask me for approval before changing anything.', original);
	assert.deepEqual(selected, { ...original, tool_choice: { type: "function", function: { name: "approval_request_target" } } });
	assert.equal(Object.hasOwn(original, "tool_choice"), false);
	assert.equal(selected?.messages, original.messages);
	assert.equal(selected?.tools, original.tools);
	assert(approvalRequestPayload('Add "read and explain" to Notes in guide.md. Ask me for approval.', payload()));
});

test("compound approval requests keep their other work and explicit provider choices", () => {
	for (const action of ["read guide.md", "inspect the section", "preview the diff", "explain the change", "tell me the version", "compare both files", "show the current text"]) {
		assert.equal(approvalRequestPayload(`Please ${action} and ask me for approval before editing.`, payload()), undefined);
	}
	for (const prompt of ['Append "ask me for approval" to guide.md.', "Edit guide.md without asking me for approval.", "Approved. Add that sentence now."]) {
		assert.equal(approvalRequestPayload(prompt, payload()), undefined);
	}
	for (const tool_choice of ["none", "required", { type: "function", function: { name: "read" } }]) {
		assert.equal(approvalRequestPayload("Ask me for approval before editing.", { ...payload(), tool_choice }), undefined);
	}
});

test("unsupported payloads and absent approval tools are left untouched", () => {
	for (const input of [null, [], "payload", {}, { ...payload(), tools: [] }, { ...payload(), messages: undefined }]) {
		assert.equal(approvalRequestPayload("Ask me for approval before editing.", input), undefined);
	}
});
