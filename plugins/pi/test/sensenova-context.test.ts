import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import test from "node:test";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { installSafeRoutedProfile } from "../extension/safe-routed.ts";
import { senseNovaRoutingPrompt } from "../extension/sensenova-workflow.ts";

const execute = promisify(execFile);

test("standalone file context preserves the entire request and never drops constraints", () => {
	const body = 'Add a sentence saying "first\n\nsecond".\nKeep other bytes.  ';
	assert.equal(senseNovaRoutingPrompt(`In docs/notes.md.\n\n${body}`), `In docs/notes.md, ${body}`);
	assert.equal(senseNovaRoutingPrompt(`In @\`docs/My Notes.md\`.\r\n\r\n${body}`), `In @\`docs/My Notes.md\`, ${body}`);
	for (const prompt of [
		`In notes.md. Do not edit.\n\n${body}`, `In one.md and two.md.\n\n${body}`,
		`In source.rs.\n\n${body}`, `Preview only:\nIn notes.md.\n\n${body}`,
	]) assert.equal(senseNovaRoutingPrompt(prompt), prompt);
});

test("SenseNova alone binds standalone context to the existing guarded append action", async (t) => {
	const root = process.env.INCISE_TEST_ROOT ?? resolve(process.cwd(), "..", "..");
	const directory = await mkdtemp(join(tmpdir(), "incise-sensenova-context-"));
	t.after(() => rm(directory, { recursive: true, force: true }));
	const path = join(directory, "changes.md");
	await copyFile(join(root, "corpus/documents/changelog.md"), path);
	const before = await readFile(path, "utf8");
	const tools = new Map<string, any>(), hooks = new Map<string, any>();
	const standard = ["section_edit", "table_edit", "list_edit", "frontmatter_edit", "md_outline", "md_tables", "md_lists", "table_get"];
	let active = ["read", "bash", ...standard];
	const pi = {
		async exec(command: string, args: string[]) {
			const result = await execute(command, args, { encoding: "utf8" });
			return { ...result, code: 0, killed: false };
		},
		registerTool(tool: any) { tools.set(tool.name, tool); },
		on(name: string, handler: any) { hooks.set(name, handler); },
		getActiveTools() { return [...active]; }, setActiveTools(names: string[]) { active = [...names]; },
	} as unknown as ExtensionAPI;
	const binary = join(root, "target/debug/incise");
	installSafeRoutedProfile(pi, { path: binary, source: "environment" }, { standardTools: standard, isEnabled: () => true });
	const prompt = `In ${path}.\n\nAdd a sentence to the [1.4.2] release itself -- not to any of its subsections -- saying "This release is a hotfix."`;
	const event = { prompt, systemPrompt: "Operator" };
	await hooks.get("before_agent_start")(event, { cwd: directory, model: { id: "gemma-4" } });
	assert.ok(!active.includes("section_append_target"));
	const ctx = { cwd: directory, model: { id: "sensenova-loop-9b-q8" } };
	await hooks.get("before_agent_start")(event, ctx);
	assert.equal(event.prompt, prompt);
	assert.ok(active.includes("section_append_target"));
	assert.ok(!active.includes("section_edit"));
	assert.ok(active.includes("read") && active.includes("bash"));
	await tools.get("section_append_target").execute("append", {}, undefined, undefined, ctx);
	const heading = "## [1.4.2] - 2026-08-14\n\n";
	assert.equal(await readFile(path, "utf8"), before.replace(heading, heading + "This release is a hotfix.\n\n"));
	assert.equal(JSON.parse((await execute(binary, ["check", path, "--json"])).stdout).status, "clean");
});
