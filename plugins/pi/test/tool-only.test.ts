import assert from "node:assert/strict";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import test from "node:test";
import { STRICT_PREPARED_WRITES, ToolOnlyRuntime, toolOnlyPayload, toolOnlyRequested } from "../extension/tool-only.ts";
import { installSenseNovaWorkflow, preparedWritePayload } from "../extension/sensenova-workflow.ts";

function writePayload(name = "table_delete_row_target") {
	const value: any = payload();
	value.tool_choice = "auto";
	value.tools[1].function.name = name;
	value.messages = [{ role: "user", content: "Remove the gadget row from the Components table in guide.md." }];
	return value;
}

function payload() {
	return { model: "sensenova-loop-9b-q8", messages: [{ role: "user", content: "Ask me for approval before changing anything." }],
		tools: ["read", "approval_request_target"].map(name => ({ type: "function", function: { name,
			parameters: { type: "object", properties: {}, additionalProperties: false } } })),
		tool_choice: { type: "function", function: { name: "approval_request_target" } },
		parallel_tool_calls: false, chat_template_kwargs: { enable_thinking: false },
		temperature: 1, max_tokens: 4096, extra: { untouched: true } };
}

test("strict mode is opt-in and changes only its explicit request flag", () => {
	for (const value of ["", "0"]) assert.equal(toolOnlyRequested(value), false);
	assert.equal(toolOnlyRequested("1"), true);
	for (const value of ["true", "yes", "2"]) assert.throws(() => toolOnlyRequested(value));
	const original = payload(), before = structuredClone(original), selected = toolOnlyPayload(original);
	assert.deepEqual(selected, { ...original, chat_template_kwargs: { enable_thinking: false, incise_tool_only: true } });
	assert.equal(selected.messages, original.messages); assert.equal(selected.tools, original.tools);
	assert.deepEqual(original, before);
});

test("ineligible modes, arguments, competing formats and explicit conflicts are refused", () => {
	const values: any[] = [null, [], {}, { ...payload(), tool_choice: "auto" }, { ...payload(), tool_choice: "required" },
		{ ...payload(), tools: [] }, { ...payload(), tools: [...payload().tools, payload().tools[1]] },
		{ ...payload(), parallel_tool_calls: true }, { ...payload(), chat_template_kwargs: {} },
		{ ...payload(), chat_template_kwargs: { enable_thinking: true } },
		{ ...payload(), chat_template_kwargs: { enable_thinking: false, incise_tool_only: false } },
		{ ...payload(), grammar: "other" }, { ...payload(), response_format: { type: "json_object" } }];
	const argument = payload(); (argument.tools[1].function.parameters.properties as any).text = { type: "string" }; values.push(argument);
	const other = payload(); other.tool_choice.function.name = "read"; values.push(other);
	for (const value of values) assert.throws(() => toolOnlyPayload(value));
});

test("prepared writes preserve payloads and never acquire arguments or override caller choices", () => {
	for (const name of STRICT_PREPARED_WRITES) {
		const original = writePayload(name), before = structuredClone(original);
		const selected = preparedWritePayload(name, original);
		assert(selected);
		assert.deepEqual(selected, { ...original, tool_choice: { type: "function", function: { name } } });
		assert.equal(selected.tools, original.tools); assert.equal(selected.messages, original.messages);
		assert.deepEqual(original, before);
		assert.equal((toolOnlyPayload(selected).chat_template_kwargs as any).incise_tool_only, true);
	}
	const original = writePayload();
	for (const choice of ["none", "required", { type: "function", function: { name: "read" } }]) {
		assert.equal(preparedWritePayload("table_delete_row_target", { ...original, tool_choice: choice }), undefined);
	}
	const broken: any[] = [null, [], {}, { ...original, tools: [] }, { ...original, messages: null },
		{ ...original, tools: [...original.tools, original.tools[1]] }];
	for (const schema of [null, { type: "object", properties: {}, additionalProperties: true },
		{ type: "object", properties: { text: { type: "string" } }, additionalProperties: false },
		{ type: "object", properties: [], additionalProperties: false },
		{ type: "object", properties: {}, additionalProperties: false, required: ["text"] }]) {
		const value = writePayload(); value.tools[1].function.parameters = schema; broken.push(value);
	}
	for (const value of broken) assert.equal(preparedWritePayload("table_delete_row_target", value), undefined);
	for (const name of [undefined, "read", "table_edit", "list_readback_target", "table_query"]) {
		assert.equal(preparedWritePayload(name, original), undefined);
	}
});

async function fixture(t: any) {
	const state = { mode: "supported", marker: "process-a", paths: [] as string[], bodies: [] as any[] };
	const server = createServer(async (request: IncomingMessage, response: ServerResponse) => {
		state.paths.push(request.url ?? "");
		if (request.url === "/props") {
			if (state.mode === "redirect") { response.writeHead(302, { Location: "http://example.invalid/props" }); response.end(); return; }
			response.end(JSON.stringify({ build_info: "test", media_marker: state.marker })); return;
		}
		let text = "";
		for await (const chunk of request) text += chunk;
		const body = JSON.parse(text); state.bodies.push(body);
		if (body.tool_choice === "auto" && state.mode !== "ignored") {
			response.writeHead(400); response.end(JSON.stringify({ error: "incise_tool_only requires a named action" })); return;
		}
		response.end(JSON.stringify({ prompt: state.mode === "changed-prompt" && body.chat_template_kwargs.incise_tool_only
			? "Changed input" : "Fixed input" }));
	});
	await new Promise<void>(resolve => server.listen(0, "127.0.0.1", resolve));
	t.after(() => new Promise<void>((resolve, reject) => { server.close(error => error ? reject(error) : resolve()); server.closeAllConnections(); }));
	const address = server.address(); assert(address && typeof address === "object");
	return { state, model: { id: "sensenova-loop-9b-q8", baseUrl: `http://127.0.0.1:${address.port}/v1` } };
}

test("capability negotiation never generates and reuses proof only for the same server instance", async t => {
	const { state, model } = await fixture(t), runtime = new ToolOnlyRuntime();
	assert.equal((await runtime.prepare(payload(), model)).chat_template_kwargs && state.bodies.length, 3);
	assert.deepEqual(state.paths, ["/props", "/apply-template", "/apply-template", "/apply-template", "/props"]);
	await runtime.prepare(payload(), model);
	assert.equal(state.bodies.length, 3); assert.equal(state.paths.at(-1), "/props");
	state.marker = "process-b"; state.mode = "ignored";
	await assert.rejects(() => runtime.prepare(payload(), model), /does not enforce/);
	assert.equal(state.bodies.length, 6);
});

test("ignored flags, prompt-changing adapters, redirects and remote endpoints never qualify", async t => {
	const { state, model } = await fixture(t);
	for (const mode of ["ignored", "changed-prompt", "redirect"]) {
		state.mode = mode;
		await assert.rejects(() => new ToolOnlyRuntime().prepare(payload(), model));
	}
	let calls = 0;
	const runtime = new ToolOnlyRuntime((async () => { calls++; throw new Error("Unexpected network"); }) as typeof fetch);
	for (const baseUrl of ["https://example.com/v1", "http://example.com/v1", "http://user:secret@localhost/v1", "http://localhost/v1?key=secret"]) {
		await assert.rejects(() => runtime.prepare(payload(), { ...model, baseUrl }));
	}
	assert.equal(calls, 0);
});

test("unsupported opt-in aborts and blocks dispatch; default mode remains synchronous", async t => {
	const previous = process.env.INCISE_SENSENOVA_TOOL_ONLY;
	t.after(() => { if (previous === undefined) delete process.env.INCISE_SENSENOVA_TOOL_ONLY; else process.env.INCISE_SENSENOVA_TOOL_ONLY = previous; });
	const { state, model } = await fixture(t); state.mode = "ignored";
	const hooks = new Map<string, any>(); let aborted = 0;
	const pi = { on(name: string, callback: any) { hooks.set(name, callback); },
		getActiveTools() { return ["read", "bash", "edit", "write", "approval_request_target"]; } };
	installSenseNovaWorkflow(pi as never, { path: "/unused" } as never);
	const ctx = { model, abort() { aborted++; } };
	const event = { prompt: "Ask me for approval before changing anything.", systemPrompt: "Operator" };
	delete process.env.INCISE_SENSENOVA_TOOL_ONLY;
	hooks.get("before_agent_start")(event, ctx);
	const providerPayload = { ...payload(), tool_choice: "auto" };
	const normal = hooks.get("before_provider_request")({ payload: providerPayload }, ctx);
	assert.equal(typeof normal.then, "undefined"); assert.equal(state.paths.length, 0);
	process.env.INCISE_SENSENOVA_TOOL_ONLY = "1";
	await assert.rejects(() => hooks.get("before_provider_request")({ payload: providerPayload }, ctx), /does not enforce/);
	assert.equal(aborted, 1);
	assert.equal((await hooks.get("tool_call")({ toolName: "approval_request_target", input: {} }, ctx)).block, true);
	process.env.INCISE_SENSENOVA_TOOL_ONLY = "0";
	hooks.get("before_agent_start")(event, ctx);
	assert.equal(await hooks.get("tool_call")({ toolName: "approval_request_target", input: {} }, ctx), undefined);
});

test("complete write selection is opt-in, current, model-scoped and releases after one attempt", async t => {
	const previous = process.env.INCISE_SENSENOVA_TOOL_ONLY;
	t.after(() => { if (previous === undefined) delete process.env.INCISE_SENSENOVA_TOOL_ONLY; else process.env.INCISE_SENSENOVA_TOOL_ONLY = previous; });
	const { state, model } = await fixture(t), hooks = new Map<string, any>();
	let binding: string | undefined = "table_delete_row_target", aborted = 0;
	let active = ["read", "bash", "edit", "write", "table_delete_row_target"];
	const pi = { on(name: string, callback: any) { hooks.set(name, callback); }, getActiveTools() { return active; } };
	installSenseNovaWorkflow(pi as never, { path: "/unused" } as never, undefined, undefined, undefined, undefined, () => binding);
	const ctx = { model, abort() { aborted++; } }, original = writePayload(), before = structuredClone(original);
	hooks.get("before_agent_start")({ prompt: original.messages[0].content, systemPrompt: "Operator" }, ctx);
	for (const value of [undefined, "", "0"]) {
		if (value === undefined) delete process.env.INCISE_SENSENOVA_TOOL_ONLY; else process.env.INCISE_SENSENOVA_TOOL_ONLY = value;
		assert.equal(hooks.get("before_provider_request")({ payload: original }, ctx), undefined);
	}
	assert.equal(state.paths.length, 0);
	process.env.INCISE_SENSENOVA_TOOL_ONLY = "1";
	for (const choice of ["none", "required", { type: "function", function: { name: "read" } }]) {
		assert.equal(hooks.get("before_provider_request")({ payload: { ...original, tool_choice: choice } }, ctx), undefined);
	}
	assert.equal(hooks.get("before_provider_request")({ payload: original }, { ...ctx, model: { ...model, id: "gemma-4" } }), undefined);
	active = active.filter(name => name !== binding);
	assert.equal(hooks.get("before_provider_request")({ payload: original }, ctx), undefined);
	active.push("table_delete_row_target");
	assert.equal(state.paths.length, 0);
	for (const extra of ["Show the diff afterwards.", "Also explain the result.", "Read the file first.", "Return the entire updated table."]) {
		hooks.get("before_agent_start")({ prompt: original.messages[0].content + " " + extra, systemPrompt: "Operator" }, ctx);
		assert.equal(hooks.get("before_provider_request")({ payload: original }, ctx), undefined);
	}
	assert.equal(state.paths.length, 0);
	hooks.get("before_agent_start")({ prompt: 'Remove the gadget row from the "show the diff" table in guide.md.', systemPrompt: "Operator" }, ctx);
	const selected = await hooks.get("before_provider_request")({ payload: original }, ctx);
	assert.equal(selected.tool_choice.function.name, binding);
	assert.equal(selected.chat_template_kwargs.incise_tool_only, true);
	assert.equal(selected.tools, original.tools); assert.equal(selected.messages, original.messages);
	assert.deepEqual(original, before);
	assert.equal((await hooks.get("tool_call")({ toolName: "read", input: {} }, ctx)).block, true);
	assert.equal(await hooks.get("tool_call")({ toolName: binding, input: {} }, ctx), undefined);
	binding = undefined;
	assert.equal(hooks.get("before_provider_request")({ payload: original }, ctx), undefined);
	assert.equal(await hooks.get("tool_call")({ toolName: "read", input: {} }, ctx), undefined);
	assert.equal(aborted, 0);
	binding = "table_delete_row_target"; process.env.INCISE_SENSENOVA_TOOL_ONLY = "true";
	assert.throws(() => hooks.get("before_provider_request")({ payload: original }, ctx), /must be 0 or 1/);
	assert.equal(aborted, 1);
	assert.equal((await hooks.get("tool_call")({ toolName: binding, input: {} }, ctx)).block, true);
});

test("a complete MiniCPM5 compound can select only its closed advertised binding", () => {
	const original = writePayload("literal_compound_target");
	assert.equal(preparedWritePayload("literal_compound_target", original), undefined);
	assert.deepEqual(preparedWritePayload("literal_compound_target", original, true)?.tool_choice, { type: "function", function: { name: "literal_compound_target" } });
	const open = structuredClone(original); (open.tools[1].function.parameters.properties as any).body = {type: "string"};
	assert.equal(preparedWritePayload("literal_compound_target", open, true), undefined);
	assert.equal(preparedWritePayload("literal_compound_target", {...original, tool_choice:"none"}, true), undefined);
	assert.equal(preparedWritePayload("other_compound", original, true), undefined);
});
