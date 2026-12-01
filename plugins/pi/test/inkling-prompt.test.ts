import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import test from "node:test";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

import { installSafeRoutedProfile } from "../extension/safe-routed.ts";

const execute = promisify(execFile);
const repository = process.env.INCISE_TEST_ROOT ?? resolve(process.cwd(), "..", "..");
const standard = ["table_edit", "list_edit", "section_edit", "frontmatter_edit", "table_get", "md_tables", "md_lists", "md_outline"];

async function fixture(blockRoute = false, source = "corpus/tables/aligned.md", completion?: string, deferRead = false, nativeCompletion = false) {
	const directory = await mkdtemp(join(tmpdir(), "incise-inkling-prompt-"));
	const path = join(directory, "tables.md");
	await copyFile(join(repository, source), path);
	const tools = new Map<string, any>();
	const hooks = new Map<string, any>();
	let active = ["foreign", ...(deferRead ? ["read"] : []), ...standard];
	const pi = {
		async exec(command: string, args: string[]) {
			try {
				const result = await execute(command, args, { encoding: "utf8" });
				return { ...result, code: 0, killed: false };
			} catch (error) {
				const failed = error as { code?: number; stdout?: string; stderr?: string; killed?: boolean };
				if (typeof failed.code !== "number") throw error;
				return { stdout: failed.stdout ?? "", stderr: failed.stderr ?? "", code: failed.code, killed: Boolean(failed.killed) };
			}
		},
		registerTool(tool: any) { tools.set(tool.name, tool); },
		on(name: string, handler: any) { hooks.set(name, handler); },
		getActiveTools() { return [...active]; },
		setActiveTools(names: string[]) {
			active = names.filter((name) => !blockRoute || !name.endsWith("_target"));
		},
	} as unknown as ExtensionAPI;
	installSafeRoutedProfile(pi, { path: join(repository, "target/debug/incise"), source: "environment" }, {
		standardTools: standard,
		nativeCompletion: (ctx) => nativeCompletion && ctx.model?.id === "sensenova-loop-9b-q8",
		useOperationDelta: (ctx) => ctx.model?.id === "sensenova-loop-9b-q8",
		isEnabled: () => true,
		useStructuredPrompt: (ctx) => ctx.model?.id === "inkling-2-mini-q3" ||
			(completion !== undefined && ctx.model?.id === "sensenova-loop-9b-q8"),
		completionPrompt: (ctx) => ctx.model?.id === "sensenova-loop-9b-q8" ? completion : undefined,
		boundListReadback: (ctx, kind) => deferRead && ctx.model?.id === "sensenova-loop-9b-q8" && kind === "list-append-target",
	});
	const options = {
		selectedTools: ["foreign", ...standard], hiddenTools: [],
		toolSnippets: { foreign: "Foreign tool", md_tables: "Inspect tables" } as Record<string, string>,
		toolGuidelines: {}, promptGuidelines: [], appendSystemPrompt: "operator appendix",
		sections: { operator: "preserve operator instructions" } as Record<string, string>,
		cwd: directory, contextFiles: [], skills: [],
	};
	const event = { prompt: `Tables in \`${path}\`:\n\nRemove the gadget row from the Components table.`,
		systemPrompt: "original operator prompt", systemPromptOptions: options };
	return { directory, path, tools, hooks, options, event, pi, active: () => active };
}

function completionEvent(section: string) {
	return { type: "context_with_system", messages: [{
		role: "system", content: "operator preamble", timestamp: 0,
		sections: { operator: "operator section", incise_route: `<incise_route>\n${section}\noperator suffix\n</incise_route>` },
		toolsAdded: [{ name: "foreign", description: "Foreign tool", parameters: { type: "object", properties: {} } }],
	}, { role: "user", content: "preserve user message", timestamp: 0 }] };
}

function listPrompt(path: string) {
	return `Lists in \`${path}\`:\n\nAdd an item "loose four" at the end of the list under "Loose vs tight" whose items have blank lines between them.`;
}

async function check(path: string) {
	const result = await execute(join(repository, "target/debug/incise"), ["check", path, "--json"], { encoding: "utf8" });
	assert.equal(JSON.parse(result.stdout).status, "clean");
}

test("Inkling uses the SDK prompt sections and exact active tools without replacing operator context", async (t) => {
	const f = await fixture();
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const result = await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "inkling-2-mini-q3" } });
	assert.equal(result, undefined);
	assert.deepEqual(f.options.selectedTools, ["foreign", "table_delete_row_target"]);
	assert.match(f.options.toolSnippets.table_delete_row_target, /delete|remove/i);
	assert.match(f.options.sections.incise_route, /table_delete_row_target/);
	assert.equal(f.options.sections.operator, "preserve operator instructions");
	assert.equal(f.options.appendSystemPrompt, "operator appendix");
});

test("Inkling receives the existing hash-bound checkbox inspection while other models retain their context", async (t) => {
	const f = await fixture(false, "corpus/lists/tasks.md");
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = `Lists in \`${f.path}\`:\n\nMark the "child pending" task as done, in the list under "Nested".`;
	const command = await execute(join(repository, "target/debug/incise"), ["items", f.path,
		"--list", "Task lists > Nested", "--json"], { encoding: "utf8" });
	const inspection = JSON.parse(command.stdout);
	await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "inkling-2-mini-q3" } });
	assert(f.options.sections.incise_route.includes(inspection.text));
	assert(f.options.sections.incise_route.includes(inspection.hash));
	assert.match(f.options.sections.incise_route, /checked=false/);
	const other = await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "ornith-1.5-9b-q8" } });
	assert(!other.systemPrompt.includes(inspection.text));
	assert(!other.systemPrompt.includes(inspection.hash));
});

test("other models keep the historical complete-prompt framing", async (t) => {
	const f = await fixture();
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const before = JSON.stringify(f.options);
	const result = await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "ornith-1.5-9b-q8" } });
	assert.match(result.systemPrompt, /^original operator prompt\n\n/);
	assert.equal(JSON.stringify(f.options), before);
});

test("an earlier opaque prompt override and older hosts retain their prompt text", async (t) => {
	const f = await fixture();
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	Object.assign(f.options, { forceSystemPrompt: "original operator prompt" });
	const ctx = { cwd: f.directory, model: { id: "inkling-2-mini-q3" } };
	const forced = await f.hooks.get("before_agent_start")(f.event, ctx);
	assert.match(forced.systemPrompt, /^original operator prompt\n\n/);
	const { systemPromptOptions: _options, ...legacy } = f.event;
	const oldHost = await f.hooks.get("before_agent_start")(legacy, ctx);
	assert.match(oldHost.systemPrompt, /^original operator prompt\n\n/);
});

test("Inkling respects an allowlist that excludes a route and leaves no callable binding", async (t) => {
	const f = await fixture(true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const before = await readFile(f.path);
	const result = await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "inkling-2-mini-q3" } });
	assert.equal(result, undefined);
	assert.deepEqual(f.active(), ["foreign", ...standard]);
	assert.equal(f.options.sections.incise_route, undefined);
	await assert.rejects(f.tools.get("table_delete_row_target").execute("excluded", {}, undefined), /No matching routed/);
	assert.deepEqual(await readFile(f.path), before);
});

test("custom SDK events cannot reuse a previous Markdown mutation binding", async (t) => {
	const f = await fixture();
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const ctx = { cwd: f.directory, model: { id: "inkling-2-mini-q3" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	assert(f.active().includes("table_delete_row_target"));
	const before = await readFile(f.path);
	const options = { ...f.options, sections: { operator: "preserve operator instructions" } };
	const originalOptions = JSON.stringify(options);
	const result = await f.hooks.get("before_agent_start")({
		type: "before_agent_start", messageType: "custom",
		message: { customType: "background", content: f.event.prompt, display: false, timestamp: 0 },
		systemPrompt: "operator custom prompt", systemPromptOptions: options,
	}, ctx);
	assert.equal(result, undefined);
	assert.deepEqual(f.active(), ["foreign", ...standard]);
	assert.equal(JSON.stringify(options), originalOptions);
	await assert.rejects(f.tools.get("table_delete_row_target").execute("stale-custom", {}, undefined), /No matching routed/);
	assert.deepEqual(await readFile(f.path), before);
});

test("completion context replaces only the finished route and never mutates the transcript", async (t) => {
	const f = await fixture(false, "corpus/tables/aligned.md", "The bound operation completed successfully.");
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.options.sections.incise_route = "operator route prefix";
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	const event = completionEvent(f.options.sections.incise_route);
	const original = JSON.stringify(event);
	const handler = f.hooks.get("context_with_system");
	assert.equal(await handler(event, ctx), undefined);
	await f.tools.get("table_delete_row_target").execute("delete", {}, undefined);
	await check(f.path);
	const result = await handler(event, ctx);
	assert.equal(JSON.stringify(event), original);
	assert.equal(result.messages.length, event.messages.length);
	assert.equal(result.messages[0].content, "operator preamble");
	assert.equal(result.messages[0].sections.operator, "operator section");
	assert.deepEqual(result.messages[0].toolsAdded, event.messages[0].toolsAdded);
	assert.equal(result.messages[1], event.messages[1]);
	assert.match(result.messages[0].sections.incise_route, /operator route prefix/);
	assert.match(result.messages[0].sections.incise_route, /completed successfully/);
	assert.match(result.messages[0].sections.incise_route, /operator suffix/);
	assert(!result.messages[0].sections.incise_route.includes("Use table_delete_row_target once"));
	assert.equal(await handler({ ...event, messages: result.messages }, ctx), undefined);
	assert.match((await handler(JSON.parse(original), ctx)).messages[0].sections.incise_route, /completed successfully/);
	await f.hooks.get("before_agent_start")({ type: "before_agent_start", messageType: "custom",
		message: { customType: "background", content: "status", display: false, timestamp: 0 },
		systemPrompt: "operator prompt", systemPromptOptions: f.options }, ctx);
	assert.equal(await handler(event, ctx), undefined);
});

test("a refused mutation never announces completion", async (t) => {
	const f = await fixture(false, "corpus/tables/aligned.md", "The bound operation completed successfully.");
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	await execute(join(repository, "target/debug/incise"), ["table-update-cell", f.path, "--args", JSON.stringify({
		table: { heading: "Components" }, where: { Component: "gadget" }, column: "Owner", value: "concurrent",
	}), "--json"], { encoding: "utf8" });
	await check(f.path);
	const before = await readFile(f.path);
	await assert.rejects(f.tools.get("table_delete_row_target").execute("stale", {}, undefined), /changed|hash/i);
	assert.deepEqual(await readFile(f.path), before);
	assert.equal(await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx), undefined);
});

test("an older in-flight mutation cannot finish or deactivate a newer binding", async (t) => {
	const f = await fixture(false, "corpus/tables/aligned.md", "The bound operation completed successfully.");
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const baseOptions = structuredClone(f.options);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	const originalExec = f.pi.exec.bind(f.pi);
	let release!: () => void;
	let entered!: () => void;
	const waiting = new Promise<void>((resolve) => { entered = resolve; });
	const gate = new Promise<void>((resolve) => { release = resolve; });
	let blocked = false;
	f.pi.exec = async (command, args, options) => {
		if (!blocked && args[0] === "table-delete-row") {
			blocked = true;
			entered();
			await gate;
		}
		return originalExec(command, args, options);
	};
	const pending = f.tools.get("table_delete_row_target").execute("older", {}, undefined);
	try {
		await Promise.race([waiting, pending.then(() => { throw new Error("mutation bypassed gate"); })]);
		const second = join(f.directory, "second.md");
		await copyFile(join(repository, "corpus/tables/aligned.md"), second);
		await f.hooks.get("before_agent_start")({ ...f.event, systemPromptOptions: baseOptions,
			prompt: `Tables in \`${second}\`:\n\nRemove the gadget row from the Components table.` }, ctx);
		release();
		await pending;
		await check(f.path);
		assert.deepEqual(f.active(), ["foreign", "table_delete_row_target"]);
		assert.equal(await f.hooks.get("context_with_system")(completionEvent(baseOptions.sections.incise_route), ctx), undefined);
		await f.tools.get("table_delete_row_target").execute("newer", {}, undefined);
		await check(second);
		assert.deepEqual(f.active(), ["foreign"]);
		assert.match((await f.hooks.get("context_with_system")(completionEvent(baseOptions.sections.incise_route), ctx))
			.messages[0].sections.incise_route, /completed successfully/);
	} finally {
		release();
		await pending.catch(() => {});
	}
});

test("prepared list insertion offers one complete read-back and restores the reader on a new request", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	const original = await readFile(f.path);
	await f.hooks.get("before_agent_start")(f.event, ctx);
	assert.deepEqual(f.active(), ["foreign", "list_append_target"]);
	assert.deepEqual(f.options.selectedTools, f.active());
	assert.match(f.options.toolSnippets.list_readback_target, /complete edited list/);
	assert.deepEqual(await readFile(f.path), original);
	const insertion = await f.tools.get("list_append_target").execute("insert", {}, undefined);
	assert.equal(insertion.content[0].text,
		'Applied: inserted "loose four" at the end of list "Nested and mixed lists > Loose vs tight" (ordinal 1).');
	assert.equal(insertion.details.resolvedArguments.text, "loose four");
	await check(f.path);
	assert.deepEqual(f.active(), ["foreign", "list_readback_target"]);
	assert.match(await readFile(f.path, "utf8"), /- loose three\n\n- loose four/);
	const inserted = await readFile(f.path);
	const result = await f.tools.get("list_readback_target").execute("readback", {}, undefined);
	assert.match(result.content[0].text, /loose four/);
	assert.deepEqual(await readFile(f.path), inserted);
	assert.deepEqual(f.active(), ["foreign"]);
	assert.match((await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx))
		.messages[0].sections.incise_route, /complete edited list has also been read back/);
	await assert.rejects(f.tools.get("list_readback_target").execute("again", {}, undefined), /already/);

	await copyFile(join(repository, "corpus/lists/nested-mixed.md"), f.path);
	await f.hooks.get("before_agent_start")(f.event, ctx);
	assert(!f.active().includes("read"));
	await f.hooks.get("before_agent_start")({ ...f.event, prompt: "Explain Markdown." }, ctx);
	assert(f.active().includes("read"));
	f.pi.setActiveTools(["foreign", ...standard]);
	await f.hooks.get("before_agent_start")(f.event, ctx);
	await f.tools.get("list_append_target").execute("without-reader", {}, undefined);
	await check(f.path);
	assert.deepEqual(f.active(), ["foreign"]);
});

test("a stale list binding restores its reader without claiming completion or changing the file", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	await execute(join(repository, "target/debug/incise"), ["section-append", f.path, "--args", JSON.stringify({
		section: "Nested and mixed lists", text: "Concurrent note.",
	}), "--json"], { encoding: "utf8" });
	await check(f.path);
	const before = await readFile(f.path);
	await assert.rejects(f.tools.get("list_append_target").execute("stale", {}, undefined), /changed|hash/i);
	assert.deepEqual(await readFile(f.path), before);
	assert(f.active().includes("read"));
	assert.equal(await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx), undefined);
});

test("an older insertion result cannot restore the reader deferred by a newer binding", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	const baseOptions = structuredClone(f.options);
	await f.hooks.get("before_agent_start")(f.event, ctx);
	const originalExec = f.pi.exec.bind(f.pi);
	let release!: () => void;
	let entered!: () => void;
	const waiting = new Promise<void>((resolve) => { entered = resolve; });
	const gate = new Promise<void>((resolve) => { release = resolve; });
	let blocked = false;
	f.pi.exec = async (command, args, options) => {
		if (!blocked && args[0] === "list-add-item") { blocked = true; entered(); await gate; }
		return originalExec(command, args, options);
	};
	const pending = f.tools.get("list_append_target").execute("older", {}, undefined);
	try {
		await Promise.race([waiting, pending.then(() => { throw new Error("mutation bypassed gate"); })]);
		const second = join(f.directory, "second.md");
		await copyFile(join(repository, "corpus/lists/nested-mixed.md"), second);
		await f.hooks.get("before_agent_start")({ ...f.event, prompt: listPrompt(second), systemPromptOptions: baseOptions }, ctx);
		release();
		await pending;
		await check(f.path);
		assert.deepEqual(f.active(), ["foreign", "list_append_target"]);
		await f.tools.get("list_append_target").execute("newer", {}, undefined);
		await check(second);
		assert.deepEqual(f.active(), ["foreign", "list_readback_target"]);
		await f.tools.get("list_readback_target").execute("newer-readback", {}, undefined);
		assert.deepEqual(f.active(), ["foreign"]);
	} finally { release(); await pending.catch(() => {}); }
});

test("read-back detects an intervening document change and restores inspection without certifying it", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	await f.tools.get("list_append_target").execute("insert", {}, undefined);
	await execute(join(repository, "target/debug/incise"), ["section-append", f.path, "--args", JSON.stringify({
		section: "Nested and mixed lists", text: "Concurrent note.",
	}), "--json"], { encoding: "utf8" });
	await check(f.path);
	const before = await readFile(f.path);
	await assert.rejects(f.tools.get("list_readback_target").execute("stale-readback", {}, undefined), /changed after/);
	assert.deepEqual(await readFile(f.path), before);
	assert(f.active().includes("read"));
	const result = await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx);
	assert(!result.messages[0].sections.incise_route.includes("has also been read back"));
});

test("duplicate or older read-back results cannot retire a newer insertion", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	const baseOptions = structuredClone(f.options);
	await f.hooks.get("before_agent_start")(f.event, ctx);
	await f.tools.get("list_append_target").execute("insert", {}, undefined);
	const readback = f.tools.get("list_readback_target");
	const originalExec = f.pi.exec.bind(f.pi);
	let release!: () => void;
	let entered!: () => void;
	const waiting = new Promise<void>((resolve) => { entered = resolve; });
	const gate = new Promise<void>((resolve) => { release = resolve; });
	let blocked = false;
	f.pi.exec = async (command, args, options) => {
		if (!blocked && args[0] === "items") { blocked = true; entered(); await gate; }
		return originalExec(command, args, options);
	};
	const pending = readback.execute("older-readback", {}, undefined);
	try {
		await waiting;
		await assert.rejects(readback.execute("duplicate", {}, undefined), /already/);
		const second = join(f.directory, "second.md");
		await copyFile(join(repository, "corpus/lists/nested-mixed.md"), second);
		await f.hooks.get("before_agent_start")({ ...f.event, prompt: listPrompt(second), systemPromptOptions: baseOptions }, ctx);
		release();
		await pending;
		assert.deepEqual(f.active(), ["foreign", "list_append_target"]);
		await f.tools.get("list_append_target").execute("newer", {}, undefined);
		await check(second);
		assert.deepEqual(f.active(), ["foreign", "list_readback_target"]);
		await f.tools.get("list_readback_target").execute("newer-readback", {}, undefined);
		assert.deepEqual(f.active(), ["foreign"]);
	} finally { release(); await pending.catch(() => {}); }
});

test("an insertion process failure restores the reader without claiming completion", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	const original = await readFile(f.path);
	await f.hooks.get("before_agent_start")(f.event, ctx);
	f.pi.exec = async () => { throw new Error("process offline"); };
	await assert.rejects(f.tools.get("list_append_target").execute("failed", {}, undefined), /process offline/);
	assert.deepEqual(await readFile(f.path), original);
	assert(f.active().includes("read"));
	assert.equal(await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx), undefined);
});

test("a read-back process failure permits recovery without a false verification claim", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = listPrompt(f.path);
	const ctx = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	await f.hooks.get("before_agent_start")(f.event, ctx);
	await f.tools.get("list_append_target").execute("insert", {}, undefined);
	await check(f.path);
	const inserted = await readFile(f.path);
	const originalExec = f.pi.exec.bind(f.pi);
	f.pi.exec = async () => { throw new Error("process offline"); };
	const readback = f.tools.get("list_readback_target");
	await assert.rejects(readback.execute("failed-readback", {}, undefined), /process offline/);
	assert.deepEqual(await readFile(f.path), inserted);
	assert(f.active().includes("read"));
	const pending = await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx);
	assert(!pending.messages[0].sections.incise_route.includes("has also been read back"));
	f.pi.exec = originalExec;
	const result = await readback.execute("recovered-readback", {}, undefined);
	assert.match(result.content[0].text, /loose four/);
	assert.equal(result.details.changed, false);
	assert.deepEqual(await readFile(f.path), inserted);
	const finished = await f.hooks.get("context_with_system")(completionEvent(f.options.sections.incise_route), ctx);
	assert.match(finished.messages[0].sections.incise_route, /has also been read back/);
	await assert.rejects(readback.execute("repeat-readback", {}, undefined), /already/);
});

test("positioned insertion reports the actual bound item and anchor after a genuine edit", async (t) => {
	for (const entry of [
		{ source: "corpus/lists/nested-mixed.md", instruction: 'Under "Asterisk markers, four-space indent", add "beta-three" immediately after "beta-two".',
			text: "beta-three", after: "beta-two", line: "    * beta-three" },
		{ source: "corpus/lists/ordered-numbering.md", instruction: 'In the list under "Sequential", insert an item "two and a half" between "second" and "third".',
			text: "two and a half", after: "second", line: "3. two and a half" },
	]) {
		await t.test(entry.text, async (t) => {
			const f = await fixture(false, entry.source, "Completed.", true);
			t.after(() => rm(f.directory, { recursive: true, force: true }));
			f.event.prompt = `Lists in \`${f.path}\`:\n\n${entry.instruction}`;
			await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } });
			const result = await f.tools.get("list_append_target").execute("insert", {}, undefined);
			await check(f.path);
			assert.equal(result.details.changed, true);
			assert.equal(result.details.resolvedArguments.text, entry.text);
			assert.equal(result.details.resolvedArguments.after, entry.after);
			assert(result.content[0].text.includes(`inserted ${JSON.stringify(entry.text)} after ${JSON.stringify(entry.after)} in list`));
			assert((await readFile(f.path, "utf8")).split("\n").includes(entry.line));
		});
	}
});

 test("SenseNova native completion ends only after the real insertion and preserves the factual result", async (t) => {
	const f = await fixture(false, "corpus/lists/nested-mixed.md", "Completed.", true, true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	const context = { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } };
	f.event.prompt = listPrompt(f.path);
	await f.hooks.get("before_agent_start")(f.event, context);
	assert.deepEqual(f.active(), ["foreign", "list_append_target"]);
	const result = await f.tools.get("list_append_target").execute("insert", {});
	assert.equal(result.terminate, true);
	assert.equal(result.details.changed, true);
	assert.match(result.content[0].text, /Applied: inserted "loose four"/);
	assert.match(await readFile(f.path, "utf8"), /- loose three\n\n- loose four/);
	assert(!f.active().includes("list_readback_target"));
	await assert.rejects(() => f.tools.get("list_append_target").execute("again", {}), /already succeeded/);
	await check(f.path);
 });

 test("a compound release reports both actual operations through native completion", async (t) => {
	const f = await fixture(false, "corpus/frontmatter/rich.md", "Completed.", true, true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = `In @${f.path}, update the version to 0.5.0, and set \`released\` to 2026-09-12.`;
	await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } });
	const result = await f.tools.get("frontmatter_release_target").execute("release", {});
	assert.equal(result.terminate, true);
	assert.match(result.content[0].text, /version/);
	assert.match(result.content[0].text, /released/);
	assert.match(await readFile(f.path, "utf8"), /version: 0\.5\.0/);
	assert.match(await readFile(f.path, "utf8"), /released: 2026-09-12/);
	await check(f.path);
 });

 test("compound failure preserves an external semantic edit instead of rolling it back", async (t) => {
	const f = await fixture(false, "corpus/frontmatter/rich.md", "Completed.", true, true);
	t.after(() => rm(f.directory, { recursive: true, force: true }));
	f.event.prompt = `In @${f.path}, update the version to 0.5.0, and set \`released\` to 2026-09-12.`;
	await f.hooks.get("before_agent_start")(f.event, { cwd: f.directory, model: { id: "sensenova-loop-9b-q8" } });
	const originalExec = f.pi.exec.bind(f.pi);
	let mutations = 0;
	f.pi.exec = async (command, args, options) => {
		if (args[0] === "frontmatter-set" && ++mutations === 2) {
			const binary = join(repository, "target/debug/incise");
			const current = JSON.parse((await execute(binary, ["keys", f.path, "--json"])).stdout);
			await execute(binary, ["frontmatter-set", f.path, "--args", JSON.stringify({ key: "external_note", value: "preserve me", must_absent: true }), "--if-match", current.hash, "--json"]);
			await check(f.path);
		}
		return originalExec(command, args, options);
	};
	await assert.rejects(() => f.tools.get("frontmatter_release_target").execute("release", {}), /current contents were preserved.*Earlier successful steps may remain/);
	const text = await readFile(f.path, "utf8");
	assert.match(text, /external_note: preserve me/);
	assert.match(text, /version: 0\.5\.0/);
	assert.doesNotMatch(text, /released: 2026-09-12/);
	await check(f.path);
 });
