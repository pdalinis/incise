import assert from "node:assert/strict";
import test from "node:test";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { changedFamily, genericChange } from "../extension/markdown-guard.ts";
import { familyTools, installSenseNovaWorkflow, requestFamily } from "../extension/sensenova-workflow.ts";
import { senseNovaRequestPolicy } from "../extension/request-policy.ts";

test("generic structural writes are classified while paragraph prose and code stay usable", () => {
	for (const [before, oldText, newText, expected] of [
		["---\nv: 1\n---\n", "v: 1", "v: 2", "frontmatter"],
		["| Name | State |\n| --- | --- |\n| a\\|b | pending |\n", "pending", "done", "table"],
		["# A\n\n- [ ] task\n", "[ ] task", "[x] task", "list"],
		["# A\n\nText.\n", "# A", "# B", "section"],
		["# A\n\nOld prose.\n", "Old", "New", undefined],
		["# A\n\nText.\n", "Text.", "Text.\n\nAdded.", "section"],
		["```md\n# A\n```\n", "# A", "# B", "section"],
		["---\r\nv: 1\r\n---\r\n", "v: 1", "v: 2", "frontmatter"],
	] as const) {
		assert.equal(genericChange("edit", { path: "a.md", edits: [{ oldText, newText }] }, before), expected);
		assert.equal(genericChange("edit", { path: "a.py", edits: [{ oldText, newText }] }, before), undefined);
	}
	assert.equal(genericChange("write", { path: "a.md", content: "# New\n" }, "", false), undefined);
	assert.equal(genericChange("write", { path: "a.md", content: "# A\n\nNew.\n" }, "# A\n\nOld.\n"), "section");
	assert.equal(genericChange("edit", { path: "a.md", edits: [{ oldText: "word", newText: "new" }] }, "word word"), undefined);
	assert.equal(changedFamily("# A\n```py\nx=1\n```\n# B\n", "# A\n# B\n```py\nx=1\n```\n"), "section");
});

test("family hints ignore quoted payload and decline ambiguous compound requests", () => {
	assert.equal(requestFamily('In that table, mark gamma done and change its owner to Rowan.'), "table");
	assert.equal(requestFamily('Append "a table" to the section.'), "section");
	assert.equal(requestFamily("Update the table and task list."), undefined);
	assert.equal(requestFamily('Add an unchecked task "verify local snapshot" at the end of Everyday maintenance > Tasks in README.md. Preserve the existing tasks and other sections.'), "list");
	const names = ["table_edit", "section_edit", "frontmatter_edit", "list_edit", "md_outline", "table_get", "bash"];
	assert.deepEqual(familyTools(names, "table"), ["table_edit", "md_outline", "table_get", "bash"]);
	assert.deepEqual(familyTools(names), names);
	assert.equal(senseNovaRequestPolicy("Inspect the table. Do not edit any files.")?.mode, "read-only");
	assert.equal(senseNovaRequestPolicy("Do not modify files.")?.mode, "read-only");
});

function setup(report: Record<string, unknown>) {
	const events = new Map<string, any>(), calls: unknown[] = [];
	const pi = { on(name: string, handler: any) { events.set(name, handler); }, getActiveTools() { return ["read", "bash", "edit", "write"]; },
		async exec(command: string, args: string[]) { calls.push({ command, args }); return { code: 0, stdout: JSON.stringify(report), stderr: "", killed: false }; },
	} as unknown as ExtensionAPI;
	installSenseNovaWorkflow(pi, { path: "/test/incise", source: "environment" });
	return { events, calls, ctx: { cwd: "/tmp", model: { id: "sensenova-loop-9b-q8" } } };
}

test("MiniCPM5 MoE retains native prose, blocks structural bypass, and selects only resolved writes", async () => {
	const work = await mkdtemp(join(tmpdir(), "incise-minicpm5-guard-"));
	try {
		const path = join(work, "a.md"); await writeFile(path, "# A\n\nOld prose.\n");
		const { events, ctx } = setup({});
		const modelCtx = { ...ctx, model: { id: "MiniCPM5-15B-A2.5B" } };
		events.get("before_agent_start")({ prompt: "Change the table owner." }, modelCtx);
		const mutation = { toolName: "edit", input: { path, edits: [{ oldText: "Old", newText: "New" }] } };
		assert.equal((await events.get("tool_call")(mutation, modelCtx)).block, true);
		assert.equal(await events.get("tool_call")(mutation, { ...ctx, model: { id: "MiniCPM5-2B" } }), undefined);
		events.get("before_agent_start")({ prompt: "Correct this paragraph." }, modelCtx);
		assert.equal(await events.get("tool_call")(mutation, modelCtx), undefined);
		events.get("before_agent_start")({ prompt: "Update Dana in the authors list." }, modelCtx);
		assert.equal(await events.get("tool_call")({ toolName: "frontmatter_edit", input: { path, action: "set", key: "authors[1].role", value: "maintainer" } }, modelCtx), undefined);

		const hooks = new Map<string, any>();
		const pi = { on(name: string, hook: any) { hooks.set(name, hook); }, getActiveTools() { return ["list_append_target"]; } } as unknown as ExtensionAPI;
		installSenseNovaWorkflow(pi, { path: "/test/incise", source: "environment" }, undefined, undefined, undefined, undefined, () => "list_append_target");
		hooks.get("before_agent_start")({ prompt: 'Append "fourth" to the list.' }, modelCtx);
		const payload = { messages: [], tools: [{ type: "function", function: { name: "list_append_target", parameters: { type: "object", properties: {}, additionalProperties: false } } }] };
		const selected = hooks.get("before_provider_request")({ payload }, modelCtx);
		assert.deepEqual(selected, { ...payload, tool_choice: { type: "function", function: { name: "list_append_target" } } });
		assert.equal(hooks.get("before_provider_request")({ payload }, { ...ctx, model: { id: "MiniCPM5-2B" } }), undefined);
	} finally { await rm(work, { recursive: true, force: true }); }
});

test("actual hook vetoes table reconstruction and approval writes without blocking prose or other models", async () => {
	const work = await mkdtemp(join(tmpdir(), "incise-guard-test-"));
	try {
		const path = join(work, "a.md"); await writeFile(path, "# A\n\nOld prose.\n");
		const { events, ctx } = setup({});
		events.get("before_agent_start")({ prompt: "In that table, change one cell." });
		assert.equal((await events.get("tool_call")({ toolName: "section_edit", input: { path, action: "replace-body" } }, ctx)).block, true);
		assert.equal((await events.get("tool_call")({ toolName: "edit", input: { path: join(work, "invented.md"), edits: [{ oldText: "missing", newText: "new" }] } }, ctx)).block, true);
		events.get("before_agent_start")({ prompt: "Correct the wording." });
		assert.equal(await events.get("tool_call")({ toolName: "edit", input: { path, edits: [{ oldText: "Old", newText: "New" }] } }, ctx), undefined);
		events.get("before_agent_start")({ prompt: 'Ask me for approval before changing anything.' });
		const event = { toolName: "write", input: { path, content: "# Changed\n" } };
		assert.equal((await events.get("tool_call")(event, ctx)).block, true);
		assert.equal(await events.get("tool_call")(event, { ...ctx, model: { id: "other" } }), undefined);
	} finally { await rm(work, { recursive: true, force: true }); }
});

test("successful edit validation retains findings and refuses stale-hash validation claims", async () => {
	for (const hash of ["same", "changed-externally"]) {
		const report = { schema_version: 1, hash, status: "warning", findings: [{ code: "manual", repair: { class: "manual" } }] };
		const { events, calls, ctx } = setup(report);
		const result = await events.get("tool_result")({ toolName: "frontmatter_edit", isError: false, details: { path: "/tmp/a.md", hash: "same", changed: true }, content: [{ type: "text", text: "Applied." }] }, ctx);
		assert.equal(result.details.verification.verified, hash === "same");
		assert.deepEqual(result.details.verification.report, report);
		assert.deepEqual(calls, [{ command: "/test/incise", args: ["check", "/tmp/a.md", "--json"] }]);
		assert.match(result.content.at(-1).text, hash === "same" ? /No repairs applied/ : /could not be verified/);
	}
});

test("hash-matched findings retain their literal status and are never labelled clean", async () => {
	for (const status of ["clean", "info", "warning", "error"]) {
		const findings = status === "clean" ? [] : [
			{ code: "automatic", repair_class: "automatic" },
			{ code: "explicit", repair_class: "explicit" },
			{ code: "manual", repair_class: "manual" },
		];
		const report = { schema_version: 1, hash: "same", status, findings };
		const { events, calls, ctx } = setup(report);
		const result = await events.get("tool_result")({ toolName: "list_edit", isError: false,
			details: { path: "/tmp/a.md", hash: "same", changed: true }, content: [{ type: "text", text: "Applied." }] }, ctx);
		assert.equal(result.details.verification.verified, true);
		assert.deepEqual(result.details.verification.report, report);
		assert.equal(calls.length, 1);
		assert.match(result.content.at(-1).text, new RegExp(`${status}; ${findings.length} finding`));
		assert.equal(result.content.at(-1).text.includes("not clean"), status !== "clean");
	}
});
