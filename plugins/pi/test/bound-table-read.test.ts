import assert from "node:assert/strict";
import test from "node:test";
import { boundTableReadPayload, installSenseNovaWorkflow } from "../extension/sensenova-workflow.ts";

const payload = () => ({
	model: "local", messages: [{ role: "user", content: "List the requested rows." }],
	tools: ["read", "bash", "table_query"].map(name => ({ type: "function", function: { name } })),
	temperature: 1, max_tokens: 4096, parallel_tool_calls: false, extra: { untouched: true },
});

test("bound table choice preserves foreign declarations, messages and every other field", () => {
	const original = payload(), selected = boundTableReadPayload("table_query", original);
	assert.deepEqual(selected, { ...original, tool_choice: { type: "function", function: { name: "table_query" } } });
	assert.equal(selected?.messages, original.messages);
	assert.equal(selected?.tools, original.tools);
	assert.equal(Object.hasOwn(original, "tool_choice"), false);
});

test("explicit caller choices, unresolved reads and unavailable bindings remain untouched", () => {
	for (const choice of ["none", "required", { type: "function", function: { name: "read" } }]) {
		assert.equal(boundTableReadPayload("table_query", { ...payload(), tool_choice: choice }), undefined);
	}
	for (const input of [null, [], {}, { ...payload(), messages: undefined }, { ...payload(), tools: [] }]) {
		assert.equal(boundTableReadPayload("table_query", input), undefined);
	}
	assert.equal(boundTableReadPayload(undefined, payload()), undefined);
	assert.equal(boundTableReadPayload("table_edit", payload()), undefined);
});

test("real dispatch hook requires the binding if the backend ignores choice, then releases recovery", async () => {
	const handlers = new Map<string, (...args: any[]) => any>();
	const active = ["read", "bash", "edit", "write", "table_query"];
	const pi = { on(name: string, handler: (...args: any[]) => any) { handlers.set(name, handler); }, getActiveTools() { return active; } };
	let pending: string | undefined = "table_query";
	installSenseNovaWorkflow(pi as never, { path: "/unused/incise" } as never, undefined, undefined, () => pending);
	const ctx = { model: { id: "sensenova-loop-9b-q8" } };
	await handlers.get("before_agent_start")!({ prompt: "List the table rows.", systemPrompt: "Original" }, ctx);
	assert.ok(handlers.get("before_provider_request")!({ payload: payload() }, ctx));
	for (const name of ["read", "bash", "table_edit"]) {
		const refusal = await handlers.get("tool_call")!({ toolName: name, input: {} }, ctx);
		assert.equal(refusal.block, true); assert.match(refusal.reason, /table_query.*not executed/);
	}
	assert.equal(await handlers.get("tool_call")!({ toolName: "table_query", input: {} }, ctx), undefined);
	pending = undefined; // A genuine attempted binding failure releases the original recovery tools.
	assert.equal(handlers.get("before_provider_request")!({ payload: payload() }, ctx), undefined);
	assert.equal(await handlers.get("tool_call")!({ toolName: "read", input: {} }, ctx), undefined);
	pending = "table_query";
	assert.equal(handlers.get("before_provider_request")!({ payload: payload() }, { model: { id: "other" } }), undefined);
	assert.equal(await handlers.get("tool_call")!({ toolName: "read", input: {} }, { model: { id: "other" } }), undefined);
	assert.deepEqual(active, ["read", "bash", "edit", "write", "table_query"]);
});
