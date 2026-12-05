import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import test from "node:test";
import { validateToolArguments, type Tool } from "@earendil-works/pi-ai";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { mellumActionTools, mellumBaseCall } from "../extension/mellum-tools.ts";
import { prepareInvocation } from "../extension/normalize.ts";
import type { ToolSchema } from "../extension/schemas.ts";
import { installSafeRoutedProfile } from "../extension/safe-routed.ts";
import { mellumCoreOperation } from "../extension/mellum-typed.ts";

const root = resolve(import.meta.dirname, "../../..");
const binary = resolve(root, "target/debug/incise");
const measured: ToolSchema[] = JSON.parse(execFileSync(binary, ["schema"], { encoding: "utf8" }));
const source = JSON.stringify(measured);
const tools = mellumActionTools(measured);

test("Mellum metadata opts into typed core without changing other model operations", () => {
	const typed = tools.find(tool => tool.schema.name === "frontmatter_set")!;
	assert.equal(mellumCoreOperation("frontmatter-set", true), "frontmatter-set-typed");
	assert.equal(mellumCoreOperation("frontmatter-set", false), "frontmatter-set");
	assert.equal(mellumCoreOperation("table-update-cell", true), "table-update-cell");
	assert.deepEqual(mellumBaseCall(typed.schema.name, { key: "kind", value: "true" }),
		{ name: "frontmatter_edit", args: { key: "kind", value: "true", action: "set" } });
	assert.equal(JSON.stringify(measured), source);
});

test("switching models restores standard tools without leaking Mellum action tools", async () => {
	const hooks = new Map<string, any>();
	let active = ["read", "edit", "section_edit", "md_outline", "section_insert"];
	const pi = { on(name: string, handler: any) { hooks.set(name, handler); },
		getActiveTools() { return active; }, setActiveTools(names: string[]) { active = names; },
	} as unknown as ExtensionAPI;
	installSafeRoutedProfile(pi, { path: binary, source: "environment" }, {
		standardTools: ["section_edit", "md_outline"], additionalOwnedTools: ["section_insert"],
		isEnabled: () => true,
		fallbackTools(ctx) { return ctx.model?.id === "mellum21-instruct-q8" ? ["md_outline", "section_insert"] : undefined; },
	});
	await hooks.get("before_agent_start")({ prompt: "Explain available tools." }, { cwd: root, model: { id: "mellum21-instruct-q8" } });
	assert.deepEqual(active, ["read", "edit", "md_outline", "section_insert"]);
	await hooks.get("before_agent_start")({ prompt: "Explain available tools." }, { cwd: root, model: { id: "other" } });
	assert.deepEqual(active, ["read", "edit", "section_edit", "md_outline"]);
});

test("actual SDK validation rejects missing child position or body before execution", () => {
	const schema = tools.find(tool => tool.schema.name === "section_insert")!.schema as Tool;
	const args = { path: "note.md", section: { heading: "Work" }, new_heading: "Access" };
	assert.throws(() => validateToolArguments(schema, { type: "toolCall", id: "missing", name: schema.name, arguments: args }));
	assert.throws(() => validateToolArguments(schema, { type: "toolCall", id: "missing-body", name: schema.name,
		arguments: { ...args, position: "last-child" } }));
	assert.equal(JSON.stringify(measured), source, "the measured CLI schemas stay unchanged");
});

test("action-specific insertion reaches the native CLI with parent, position and body intact", () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-mellum-action-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "corpus/sections/deep-nesting.md"), path);
		const before = readFileSync(path, "utf8");
		const outline = JSON.parse(execFileSync(binary, ["outline", path, "--json"], { encoding: "utf8" }));
		const schema = tools.find(tool => tool.schema.name === "section_insert")!.schema as Tool;
		const params = validateToolArguments(schema, { type: "toolCall", id: "child", name: schema.name,
			arguments: { path, section: { heading: "Deep heading nesting > Install" }, position: "last-child",
				new_heading: "Haiku", body: "Use pkgman." } });
		const bound = mellumBaseCall(schema.name, params)!;
		const invocation = prepareInvocation(bound.name, bound.args, work);
		const result = JSON.parse(execFileSync(binary, [invocation.operation, path, "--args", JSON.stringify(invocation.args),
			"--if-match", outline.hash, "--json"], { encoding: "utf8" }));
		const checked = JSON.parse(execFileSync(binary, ["check", path, "--json"], { encoding: "utf8" }));
		const after = readFileSync(path, "utf8");
		assert.equal(result.ok, true);
		assert.equal(checked.hash, result.hash);
		assert.equal(checked.status, "clean");
		assert.equal(after.replace("### Haiku\n\nUse pkgman.\n\n", ""), before);
	} finally { rmSync(work, { recursive: true, force: true }); }
});
