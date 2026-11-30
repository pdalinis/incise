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

async function fixture(blockRoute = false, source = "corpus/tables/aligned.md") {
	const directory = await mkdtemp(join(tmpdir(), "incise-inkling-prompt-"));
	const path = join(directory, "tables.md");
	await copyFile(join(repository, source), path);
	const tools = new Map<string, any>();
	const hooks = new Map<string, any>();
	let active = ["foreign", ...standard];
	const pi = {
		async exec(command: string, args: string[]) {
			const result = await execute(command, args, { encoding: "utf8" });
			return { ...result, code: 0, killed: false };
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
		isEnabled: () => true,
		useStructuredPrompt: (ctx) => ctx.model?.id === "inkling-2-mini-q3",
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
	return { directory, path, tools, hooks, options, event, active: () => active };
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
