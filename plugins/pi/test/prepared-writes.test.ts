import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import test from "node:test";
import { SessionManager, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { installSafeRoutedProfile } from "../extension/safe-routed.ts";
import { installSenseNovaWorkflow } from "../extension/sensenova-workflow.ts";
import { senseNovaRequestPolicy } from "../extension/request-policy.ts";

const before = "---\nbuild:\n  jobs: 4\n---\n\n# Guide\n\n## Notes\n\nKeep.\n\n## Tasks\n\n- first\n- third\n\n## Components\n\n| Component | State   |\n| --------- | ------- |\n| gadget    | retired |\n| widget    | active  |\n";
const standard = ["section_edit", "table_edit", "list_edit", "frontmatter_edit", "md_outline", "md_tables", "md_lists", "table_get"];
const execute = promisify(execFile);

async function harness(t: any, terminal = true) {
	const directory = await mkdtemp(join(tmpdir(), "incise-prepared-write-"));
	t.after(() => rm(directory, { recursive: true, force: true }));
	const path = join(directory, "guide.md");
	await writeFile(path, before);
	const tools = new Map<string, any>(), hooks = new Map<string, any[]>();
	let active = ["read", "bash", "edit", "write", ...standard];
	const binary = { path: resolve(process.cwd(), "../../target/debug/incise"), source: "environment" as const };
	const pi = {
		async exec(command: string, args: string[]) {
			try { return { ...await execute(command, args, { encoding: "utf8" }), code: 0, killed: false }; }
			catch (error: any) { return { stdout: error.stdout, stderr: error.stderr, code: error.code, killed: false }; }
		},
		on(name: string, handler: any) { hooks.set(name, [...hooks.get(name) ?? [], handler]); },
		registerTool(tool: any) { tools.set(tool.name, tool); },
		getActiveTools() { return [...active]; }, setActiveTools(names: string[]) { active = [...names]; },
	} as unknown as ExtensionAPI;
	let routing: ReturnType<typeof installSafeRoutedProfile>;
	installSenseNovaWorkflow(pi, binary, name => routing.markdownMutationRemedy(name), () => routing.requestPolicyState(),
		() => routing.preparedReadBinding(), () => routing.approvedFollowupBinding(), () => routing.preparedWriteBinding());
	routing = installSafeRoutedProfile(pi, binary, { standardTools: standard, isEnabled: () => true,
		requestPolicy: (_ctx, prompt) => senseNovaRequestPolicy(prompt), nativeCompletion: () => terminal });
	const ctx = { cwd: directory, model: { id: "sensenova-loop-9b-q8" },
		sessionManager: SessionManager.create(directory, join(directory, "sessions")) };
	const emit = async (name: string, event: any) => {
		let result: any;
		for (const hook of hooks.get(name) ?? []) result = await hook(event, ctx) ?? result;
		return result;
	};
	return { routing, tools, path, ctx, emit,
		async start(prompt: string) { await emit("before_agent_start", { prompt, systemPrompt: "Operator" }); } };
}

test("complete prepared writes across all four families resolve only user values and retain final-hash checks", async t => {
	const cases = [
		{ name: "frontmatter_set_integer", prompt: "In guide.md.\n\nThe build should run with 8 parallel jobs instead of 4.",
			after: before.replace("jobs: 4", "jobs: 8") },
		{ name: "table_delete_row_target", prompt: "In guide.md.\n\nRemove the gadget row from the Components table.",
			after: before.replace("| gadget    | retired |\n", "") },
		{ name: "list_remove_target", prompt: 'In guide.md, remove the "third" item from the list under "Tasks".',
			after: before.replace("- third\n", "") },
		{ name: "section_append_target", prompt: 'In guide.md, add the sentence "Keep: literal **content**." to the "Notes" section.',
			after: before.replace("Keep.\n", "Keep.\n\nKeep: literal **content**.\n") },
	];
	for (const sample of cases) {
		const h = await harness(t);
		await h.start(sample.prompt);
		assert.equal(h.routing.preparedWriteBinding(), sample.name);
		assert.equal(await readFile(h.path, "utf8"), before);
		const result = await h.tools.get(sample.name).execute("bound-write", {}, undefined, undefined, h.ctx);
		assert.equal(result.terminate, true);
		assert.equal(h.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(h.path, "utf8"), sample.after);
		const checked = await h.emit("tool_result", { toolName: sample.name, ...result, isError: false });
		assert.equal(checked.details.verification.verified, true);
		assert.equal(checked.details.verification.report.hash, createHash("sha256").update(await readFile(h.path)).digest("hex"));
		await assert.rejects(() => h.tools.get(sample.name).execute("repeat", {}, undefined, undefined, h.ctx), /already succeeded/);
		assert.equal(await readFile(h.path, "utf8"), sample.after);
	}
});

test("failed current-hash attempts release selection; a new turn must resolve current bytes again", async t => {
	const h = await harness(t), prompt = "In guide.md.\n\nThe build should run with 8 parallel jobs instead of 4.";
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "frontmatter_set_integer");
	const changed = before.replace("Keep.", "Changed elsewhere.");
	await writeFile(h.path, changed);
	await assert.rejects(() => h.tools.get("frontmatter_set_integer").execute("stale", {}, undefined, undefined, h.ctx), /changed|hash|stale|match/i);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	assert.equal(await readFile(h.path, "utf8"), changed);
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "frontmatter_set_integer");
	await h.tools.get("frontmatter_set_integer").execute("fresh", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), changed.replace("jobs: 4", "jobs: 8"));
	await h.start("Tell me which file is active.");
	assert.equal(h.routing.preparedWriteBinding(), undefined);
});

test("nonterminal requests and argument-bearing or altered schemas never become complete bindings", async t => {
	const prompt = "In guide.md.\n\nThe build should run with 8 parallel jobs instead of 4.";
	const continuing = await harness(t, false);
	await continuing.start(prompt);
	assert(continuing.tools.has("frontmatter_set_integer"));
	assert.equal(continuing.routing.preparedWriteBinding(), undefined);
	const h = await harness(t);
	await h.start(prompt);
	const schema = h.tools.get("frontmatter_set_integer").parameters;
	schema.properties.value = { type: "integer" };
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	delete schema.properties.value; schema.required = ["value"];
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	schema.required = []; schema.additionalProperties = true;
	assert.equal(h.routing.preparedWriteBinding(), undefined);
});
