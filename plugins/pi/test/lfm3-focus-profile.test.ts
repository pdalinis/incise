import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { promisify } from "node:util";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import inciseExtension from "../extension/index.ts";
import { LFM3_NAVIGATION_GUIDANCE } from "../extension/lfm3-focus-profile.ts";

const execFileAsync = promisify(execFile);
const root = resolve(process.cwd(), "../..");
const binary = process.env.INCISE_FOCUS_TEST_BIN ?? join(root, "target/debug/incise");

function api() {
	const tools = new Map<string, any>();
	const commands = new Map<string, any>();
	const events = new Map<string, Array<(event: any, ctx: any) => any>>();
	let active = ["read", "edit", "write", "foreign_tool"];
	const pi = {
		exec: async (command: string, args: string[]) => {
			try { return { ...await execFileAsync(command, args), code: 0, killed: false }; }
			catch (error: any) { return { stdout: error.stdout ?? "", stderr: error.stderr ?? "", code: error.code ?? 1, killed: false }; }
		},
		registerTool(tool: any) { tools.set(tool.name, tool); active = [...new Set([...active, tool.name])]; },
		registerCommand(name: string, command: any) { commands.set(name, command); },
		on(name: string, handler: (event: any, ctx: any) => any) { events.set(name, [...events.get(name) ?? [], handler]); },
		getActiveTools: () => active,
		setActiveTools: (names: string[]) => { active = [...names]; },
	} as unknown as ExtensionAPI;
	return { pi, tools, commands, active: () => active,
		emit: async (name: string, event: any, ctx: any) => {
			for (const handler of events.get(name) ?? []) {
				const result = await handler(event, ctx);
				if (result?.systemPrompt !== undefined) event = { ...event, systemPrompt: result.systemPrompt };
			}
			return event;
		} };
}

async function configured(profile: string, preview: string | undefined, run: (host: ReturnType<typeof api>) => Promise<void>, navigation = "default") {
	const saved = { INCISE_BIN: process.env.INCISE_BIN, INCISE_PROFILE: process.env.INCISE_PROFILE, INCISE_LFM3_FOCUS: process.env.INCISE_LFM3_FOCUS, INCISE_LFM3_NAVIGATION: process.env.INCISE_LFM3_NAVIGATION };
	process.env.INCISE_BIN = binary; process.env.INCISE_PROFILE = profile;
	process.env.INCISE_LFM3_NAVIGATION = navigation;
	if (preview === undefined) delete process.env.INCISE_LFM3_FOCUS; else process.env.INCISE_LFM3_FOCUS = preview;
	try { const host = api(); await inciseExtension(host.pi); await run(host); }
	finally { for (const [key, value] of Object.entries(saved)) { if (value === undefined) delete process.env[key]; else process.env[key] = value; } }
}

test("focus preview requires both explicit LFM3 profile and explicit opt-in", async () => {
	for (const [profile, preview, expected] of [["standard", "1", false], ["auto", "1", false], ["lfm3-routed", undefined, false], ["lfm3-routed", "1", true]] as const) {
		await configured(profile, preview, async host => {
			assert.equal(host.tools.has("md_focus"), expected);
			assert.equal(host.tools.has("focus_select"), expected);
			assert.equal(host.tools.has("incise_standard"), expected);
			let diagnostic = "";
			await host.commands.get("incise-doctor").handler("", { ui: { notify: (text: string) => { diagnostic = text; } } });
			assert.equal(diagnostic.includes("focus layer: experimental preview enabled"), expected);
		});
	}
});

test("packaged pending focus exposes a required choice and delivers the selection receipt", async () => {
	const cwd = await mkdtemp(join(tmpdir(), "incise-package-choice-"));
	try {
		await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/cedar-operations.md"), join(cwd, "handbook.md"));
		const before = await readFile(join(cwd, "handbook.md"), "utf8");
		await configured("lfm3-routed", "1", async host => {
			const ctx = { cwd };
			await host.emit("before_agent_start", { prompt: "Check off the on-call notification in the handbook.", systemPrompt: "Base instructions." }, ctx);
			assert(!host.active().includes("focus_select"));
			const choices = await host.tools.get("md_focus").execute("focus", { path: "handbook.md", kind: "list" }, undefined, undefined, ctx);
			assert(host.active().includes("focus_select")); assert(!host.active().includes("md_focus"));
			assert(!host.active().includes("focus_list_check"));
			// The SDK emits these before validation; a redundant focus must not
			// erase the safe pending choice and recreate the original retry loop.
			await host.emit("tool_execution_start", { toolName: "md_focus" }, ctx);
			await host.emit("tool_call", { toolName: "md_focus" }, ctx);
			await assert.rejects(() => host.tools.get("md_focus").execute("retry", { path: "handbook.md", kind: "list" }, undefined, undefined, ctx), /choice is pending/);
			assert(host.active().includes("focus_select"));
			const candidate = choices.details.candidates.find((c: any) => c.heading.endsWith(" > Tasks")).id;
			const selected = await host.tools.get("focus_select").execute("select", { candidate }, undefined, undefined, ctx);
			assert.match(selected.content[0].text, /Selected list.*focus_list_check/);
			assert.match(selected.content[0].text, /notify on-call/);
			assert(!host.active().includes("focus_select")); assert(host.active().includes("focus_list_check"));
			await host.tools.get("focus_list_check").execute("check", { match: "notify on-call", checked: true });
			assert.equal(await readFile(join(cwd, "handbook.md"), "utf8"), before.replace("- [ ] notify on-call", "- [x] notify on-call"));
			await host.emit("before_agent_start", { prompt: "Find the release instructions.", systemPrompt: "Base instructions." }, ctx);
			await assert.rejects(() => host.tools.get("focus_select").execute("stale", { candidate }, undefined, undefined, ctx), /No current target choice/);
		});
	} finally { await rm(cwd, { recursive: true, force: true }); }
});

test("standard escape cannot bypass the preview list payload guard", async () => {
	const cwd = await mkdtemp(join(tmpdir(), "incise-package-marker-"));
	try {
		await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/cedar-operations.md"), join(cwd, "handbook.md"));
		const before = await readFile(join(cwd, "handbook.md"), "utf8");
		await configured("lfm3-routed", "1", async host => {
			const ctx = { cwd };
			await host.emit("before_agent_start", { prompt: "Add the requested handbook checklist item.", systemPrompt: "Base instructions." }, ctx);
			await host.tools.get("incise_standard").execute("standard", { reason: "Requested prose correction alongside a checklist edit." });
			assert(host.active().includes("list_edit"));
			await assert.rejects(() => host.tools.get("list_edit").execute("bad", { path: "handbook.md", action: "add-item", list: { heading: "Tasks" }, text: "- [ ] Bring cable" }, undefined, undefined, ctx), /content only/);
			assert.equal(await readFile(join(cwd, "handbook.md"), "utf8"), before);
			await host.tools.get("list_edit").execute("good", { path: "handbook.md", action: "add-item", list: { heading: "Tasks" }, text: "Bring cable", checked: false }, undefined, undefined, ctx);
			assert.match(await readFile(join(cwd, "handbook.md"), "utf8"), /\[ \] Bring cable/);
		});
		// Standard users retain the original content contract, including literal
		// marker-like text. The candidate is not a core or published-schema change.
		await configured("standard", undefined, async host => {
			await host.emit("before_agent_start", { prompt: "Add the requested literal text.", systemPrompt: "Base instructions." }, { cwd });
			await host.tools.get("list_edit").execute("literal", { path: "handbook.md", action: "add-item", list: { heading: "Tasks" }, text: "- literal" }, undefined, undefined, { cwd });
			assert.match(await readFile(join(cwd, "handbook.md"), "utf8"), /- \[ \] - literal/);
		});
	} finally { await rm(cwd, { recursive: true, force: true }); }
});

test("bounded navigation changes only the unresolved focus guidance", async () => {
	const states: any[] = [];
	for (const navigation of ["default", "bounded"]) {
		await configured("lfm3-routed", "1", async host => {
			const event = await host.emit("before_agent_start", { prompt: "Find the requested handbook checklist.", systemPrompt: "Base instructions." }, { cwd: root });
			states.push({ prompt: event.systemPrompt, tools: host.active() });
		}, navigation);
	}
	assert.equal(states[1].prompt, `${states[0].prompt}\n\n${LFM3_NAVIGATION_GUIDANCE}`);
	assert.deepEqual(states[0].tools, states[1].tools);
});

test("unknown navigation selection refuses instead of silently choosing a treatment", async () => {
	await assert.rejects(() => configured("lfm3-routed", "1", async () => {}, "unknown"), /default or bounded/);
});

test("packaged preview completes a file-free checkbox edit and consumes its binding", async () => {
	const cwd = await mkdtemp(join(tmpdir(), "incise-package-focus-"));
	try {
		await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/cedar-operations.md"), join(cwd, "handbook.md"));
		const before = await readFile(join(cwd, "handbook.md"), "utf8");
		await configured("lfm3-routed", "1", async host => {
			const ctx = { cwd };
			await host.emit("before_agent_start", { prompt: "Check off the on-call notification in the handbook.", systemPrompt: "Base instructions." }, ctx);
			assert(host.active().includes("md_focus")); assert(host.active().includes("foreign_tool"));
			assert(!host.active().includes("edit")); assert(!host.active().includes("write"));
			await host.tools.get("md_focus").execute("focus", { path: "handbook.md", kind: "list", heading: "Tasks" }, undefined, undefined, ctx);
			assert(host.active().includes("focus_list_check"));
			await host.tools.get("focus_list_check").execute("check", { match: "notify on-call", checked: true });
			assert(!host.active().includes("focus_list_check"));
			assert.equal(await readFile(join(cwd, "handbook.md"), "utf8"), before.replace("- [ ] notify on-call", "- [x] notify on-call"));
		});
	} finally { await rm(cwd, { recursive: true, force: true }); }
});

test("packaged preview leaves a recognized old fast path exclusive", async () => {
	const cwd = await mkdtemp(join(tmpdir(), "incise-package-focus-fast-"));
	try {
		await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/atlas-registry.md"), join(cwd, "registry.md"));
		await configured("lfm3-routed", "1", async host => {
			await host.emit("before_agent_start", { prompt: 'In `registry.md`, Which packages in the Packages table are priority high?', systemPrompt: "Base instructions." }, { cwd });
			assert(host.active().includes("table_query"));
			assert(!host.active().includes("md_focus"));
			assert(!host.active().includes("read"));
			assert(host.active().includes("foreign_tool"));
		});
	} finally { await rm(cwd, { recursive: true, force: true }); }
});
