import assert from "node:assert/strict";
import test from "node:test";
import { approvalRequestPayload, installSenseNovaWorkflow } from "../extension/sensenova-workflow.ts";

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
	assert.equal(original.tools.length, 3);
	assert(approvalRequestPayload('Add "read and explain" to Notes in guide.md. Ask me for approval.', payload()));
});

test("dispatch enforces approval even if the backend ignores tool choice, then restores normal work", async () => {
	type Handler = (event: Record<string, unknown>, context: { model: { id: string } }) => unknown;
	const handlers = new Map<string, Handler>();
	const active = ["read", "bash", "edit", "write", "approval_request_target"];
	const pi = { on(name: string, handler: Handler) { handlers.set(name, handler); }, getActiveTools() { return active; } };
	installSenseNovaWorkflow(pi as never, { path: "/unused/incise" } as never);
	const context = { model: { id: "sensenova-loop-9b-q8" } };
	const emit = (name: string, event: Record<string, unknown>) => handlers.get(name)!(event, context);
	emit("before_agent_start", { prompt: "Ask me for approval before changing guide.md.", systemPrompt: "" });
	const selected = emit("before_provider_request", { payload: payload() }) as { tools: unknown[] };
	assert.equal(selected.tools.length, 3);
	for (const toolName of ["read", "bash", "grep", "write", "section_edit", "made_up_tool"]) {
		const refusal = await emit("tool_call", { toolName, input: {} }) as { block: boolean; reason: string };
		assert.equal(refusal.block, true);
		assert.match(refusal.reason, /not executed/);
	}
	assert.equal(await emit("tool_call", { toolName: "approval_request_target", input: {} }), undefined);
	assert.deepEqual(active, ["read", "bash", "edit", "write", "approval_request_target"]);
	emit("before_agent_start", { prompt: "Read guide.md and ask me for approval before editing.", systemPrompt: "" });
	assert.equal(emit("before_provider_request", { payload: payload() }), undefined);
	assert.equal(await emit("tool_call", { toolName: "read", input: {} }), undefined);
	emit("before_agent_start", { prompt: "Approved. Add that sentence now.", systemPrompt: "" });
	assert.equal(emit("before_provider_request", { payload: payload() }), undefined);
	assert.equal(await emit("tool_call", { toolName: "read", input: {} }), undefined);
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
