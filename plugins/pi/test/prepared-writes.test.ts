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
import { installMellumWorkflow } from "../extension/mellum-workflow.ts";
import { senseNovaRequestPolicy } from "../extension/request-policy.ts";

const before = "---\nbuild:\n  jobs: 4\n---\n\n# Guide\n\n## Notes\n\nKeep.\n\n## Tasks\n\n- first\n- third\n\n## Components\n\n| Component | State   |\n| --------- | ------- |\n| gadget    | retired |\n| widget    | active  |\n";
const standard = ["section_edit", "table_edit", "list_edit", "frontmatter_edit", "md_outline", "md_tables", "md_lists", "table_get"];
const execute = promisify(execFile);

async function harness(t: any, terminal = true, contextual = false, initial = before, filename = "guide.md", model = "sensenova-loop-9b-q8", registryRefresh = false) {
	const directory = await mkdtemp(join(tmpdir(), "incise-prepared-write-"));
	t.after(() => rm(directory, { recursive: true, force: true }));
	const path = join(directory, filename);
	await writeFile(path, initial);
	const tools = new Map<string, any>(), hooks = new Map<string, any[]>();
	let active = ["read", "bash", "edit", "write", ...standard];
	let fault: "none" | "owner" | "concurrent" = "none";
	const binary = { path: resolve(process.cwd(), "../../target/debug/incise"), source: "environment" as const };
	const pi = {
		async exec(command: string, args: string[]) {
			if (fault !== "none" && args[0] === "table-update-cell") {
				const arguments_ = JSON.parse(args[args.indexOf("--args") + 1]);
				if (arguments_.column === "Owner") {
					if (fault === "concurrent") await writeFile(path, (await readFile(path, "utf8")).replace("Keep this prose.", "External edit arrived."));
					return { stdout: JSON.stringify({ ok: false, error: "Injected Owner refusal" }), stderr: "", code: 4, killed: false };
				}
			}
			try { return { ...await execute(command, args, { encoding: "utf8" }), code: 0, killed: false }; }
			catch (error: any) { return { stdout: error.stdout, stderr: error.stderr, code: error.code, killed: false }; }
		},
		on(name: string, handler: any) { hooks.set(name, [...hooks.get(name) ?? [], handler]); },
		registerTool(tool: any) { tools.set(tool.name, tool); if (registryRefresh) active = [...new Set([...active, "bash", "edit", "write"])]; },
		getActiveTools() { return [...active]; }, setActiveTools(names: string[]) { active = [...names]; },
	} as unknown as ExtensionAPI;
	let routing: ReturnType<typeof installSafeRoutedProfile>;
	installSenseNovaWorkflow(pi, binary, name => routing.markdownMutationRemedy(name), () => routing.requestPolicyState(),
		() => routing.preparedReadBinding(), () => routing.approvedFollowupBinding(), () => routing.preparedWriteBinding());
	installMellumWorkflow(pi, binary, ctx => ctx.model?.id === "mellum21-instruct-q8",
		() => routing.requestPolicyState(), name => routing.markdownMutationRemedy(name), () => routing.preparedWriteBinding());
	routing = installSafeRoutedProfile(pi, binary, { standardTools: standard, isEnabled: () => true,
		preserveForeignRead: ctx => ctx.model?.id === "MiniCPM5-15B-A2.5B",
		restrictStructuralWrites: (ctx, prompt) => ctx.model?.id === "MiniCPM5-15B-A2.5B" && /\b(?:section|heading)\b/i.test(prompt),
		requestPolicy: (ctx, prompt) => senseNovaRequestPolicy(prompt, ctx.model?.id === "mellum21-instruct-q8"), nativeCompletion: () => terminal,
		prepareLiteralRequests: ctx => ctx.model?.id === "mellum21-instruct-q8",
		prepareContextualTable: () => contextual, useOperationDelta: () => true });
	const ctx = { cwd: directory, model: { id: model },
		sessionManager: SessionManager.create(directory, join(directory, "sessions")) };
	const emit = async (name: string, event: any) => {
		let result: any;
		for (const hook of hooks.get(name) ?? []) result = await hook(event, ctx) ?? result;
		return result;
	};
	return { routing, tools, path, ctx, emit, active: () => [...active], refuseOwner(concurrent = false) { fault = concurrent ? "concurrent" : "owner"; },
		async checkNative() { return JSON.parse((await execute(binary.path, ["check", path, "--json"], { encoding: "utf8" })).stdout); },
		async start(prompt: string) { await emit("before_agent_start", { prompt, systemPrompt: "Operator" }); } };
}

test("dynamic registry refresh cannot restore MiniCPM coding writes during a structural request", async t => {
	const h = await harness(t, true, false, before, "guide.md", "MiniCPM5-15B-A2.5B", true);
	await h.start('In guide.md: Rename the "Notes" heading to "Decisions".');
	assert(h.active().includes("section_rename_target"));
	for (const name of ["bash", "edit", "write"]) assert(!h.active().includes(name));
	await h.start('In guide.md: Correct the wording inside the existing paragraph.');
	for (const name of ["read", "bash", "edit", "write"]) assert(h.active().includes(name));
});

test("Mellum typed assignment preserves a separately resolved nested key and guards stale writes", async t => {
	const initial = '---\nkiln:\n  ready: true\n  count: 6\n---\n\n# Firing record\n\nKeep.\n';
	const prompt = 'In note.md: Change frontmatter kiln.ready to boolean false without changing kiln.count.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "frontmatter_set_boolean");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("frontmatter_set_boolean").execute("set", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace('ready: true', 'ready: false'));
	const checked = await h.emit("tool_result", { toolName: "frontmatter_set_boolean", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt], [initial, "mellum21-instruct-q8", prompt + ' Ask for approval first.'],
		[initial.replace('  count: 6\n', ''), "mellum21-instruct-q8", prompt],
		[initial.replace('  count: 6', '  count: 6\n  count: 7'), "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	const external = initial.replace('count: 6', 'count: 7');
	await writeFile(stale.path, external);
	await assert.rejects(stale.tools.get("frontmatter_set_boolean").execute("stale", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), external);
});

test("Mellum subtree promotion performs one guarded level change with named descendants", async t => {
	const prompt = 'In note.md: Move Validation up to heading level 4, moving its Witness subsection together with it.';
	const initial = '# Notebook\n\n## Research\n\n### Project\n\n#### Checks\n\n##### Validation\n\nKeep body.\n\n###### Witness\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n';
	for (const document of [initial, '# Notebook\n\n##### Validation\n\nKeep body.\n\n###### Witness\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n']) {
		const h = await harness(t, true, false, document, "note.md", "mellum21-instruct-q8");
		await h.start(prompt);
		assert.equal(h.routing.preparedWriteBinding(), "section_set_level_target");
		assert.equal(await readFile(h.path, "utf8"), document);
		const result = await h.tools.get("section_set_level_target").execute("promote", {}, undefined, undefined, h.ctx);
		assert.equal(await readFile(h.path, "utf8"), document.replace('##### Validation', '#### Validation').replace('###### Witness', '##### Witness'));
		const checked = await h.emit("tool_result", { toolName: "section_set_level_target", ...result, isError: false });
		assert.equal(checked.details.verification.verified, true);
		assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	}
	for (const [document, model, request] of [
		[initial, "other", prompt], [initial, "mellum21-instruct-q8", prompt + ' Ask for approval first.'],
		[initial, "mellum21-instruct-q8", prompt.replace('level 4', 'level 5')],
		[initial, "mellum21-instruct-q8", prompt.replace('its Witness', 'its Missing')],
		[initial.replace('Keep child.', 'Keep child.\n\n###### Witness\n\nDuplicate.'), "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + '\nExternal change.\n');
	await assert.rejects(stale.tools.get("section_set_level_target").execute("stale", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + '\nExternal change.\n');
});

test("Mellum ordinary list removal keeps source numbering and guards the complete request", async t => {
	const initial = '# Notebook\n\n## Agenda\n\n4) Welcome\n5) Demo\n6) Cleanup\n';
	const prompt = 'In note.md: Delete Demo from Agenda while keeping the other ordered items in order.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "list_remove_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("list_remove_target").execute("remove", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace('5) Demo\n6) Cleanup', '5) Cleanup'));
	const checked = await h.emit("tool_result", { toolName: "list_remove_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt], [initial, "mellum21-instruct-q8", prompt + ' Ask for approval first.'],
		[initial.replace('5) Demo', '5) Demo\n   - Keep child'), "mellum21-instruct-q8", prompt],
		[initial.replace('6) Cleanup', '6) Demo'), "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + '\nExternal change.\n');
	await assert.rejects(stale.tools.get("list_remove_target").execute("stale", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + '\nExternal change.\n');
});

test("Mellum repeated-target clarification reports only actual paths and refuses stale observations", async t => {
	const initial = '# Notebook\n\n## Research\n\n### Project\n\n#### Checks\n\n##### Witness\n\nKeep.\n\n#### Log\n\nFirst.\n\n## Archive\n\n### Log\n\nSecond.\n';
	const prompt = 'In note.md: Rename Log to "Updates". If multiple sections match Log, ask which full heading path I mean and wait without editing.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	assert.equal(h.routing.requestPolicyState()?.policy?.mode, "read-only");
	const tool = h.tools.get("section_clarification_target");
	assert.ok(tool);
	await assert.rejects(tool.execute("args", { heading: "Invented" }, undefined, undefined, h.ctx), /takes no arguments/);
	const result = await tool.execute("clarify", {}, undefined, undefined, h.ctx);
	assert.equal(result.terminate, true);
	assert.deepEqual(result.details.candidates, ["Notebook > Research > Project > Log", "Notebook > Archive > Log"]);
	assert.equal(result.details.hash, (await h.checkNative()).hash);
	assert.equal(result.content[0].text, 'Unchanged: more than one section matches "Log":\n- Notebook > Research > Project > Log\n- Notebook > Archive > Log\nWhich section should I rename?');
	assert.equal(await readFile(h.path, "utf8"), initial);
	for (const [document, model, request] of [
		[initial, "other", prompt], [initial, "sensenova-loop-9b-q8", prompt],
		[initial, "mellum21-instruct-q8", prompt + ' Ask for approval first.'],
		[initial, "mellum21-instruct-q8", prompt.replace('match Log,', 'match Journal,')],
		['# Notebook\n\n## Log\n\nUnique.\n', "mellum21-instruct-q8", prompt],
		['# Notebook\n\n## Other\n\nMissing.\n', "mellum21-instruct-q8", prompt],
		['# Notebook\n\n## Log\n\nFirst.\n\n## Log\n\nSecond.\n', "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.tools.has("section_clarification_target"), false, request);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + '\nExternal change.\n');
	await assert.rejects(stale.tools.get("section_clarification_target").execute("stale", {}, undefined, undefined, stale.ctx), /changed after ambiguity inspection/);
	assert.equal(await readFile(stale.path, "utf8"), initial + '\nExternal change.\n');
});

test("Mellum parent-first child insertion keeps existing subtrees and adjacent sections", async t => {
	const initial = '# Notebook\n\n## Research\n\nKeep own body.\n\n### Existing\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n';
	const prompt = 'In note.md: Under Research, add a last child heading called "Cooling" containing "Wait until Monday.".';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "section_insert_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("section_insert_target").execute("child", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace('## Archive', '### Cooling\n\nWait until Monday.\n\n## Archive'));
	const checked = await h.emit("tool_result", { toolName: "section_insert_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt], [initial, "mellum21-instruct-q8", prompt + ' Ask for approval first.'],
		[initial + '\n## Research\n\nDuplicate.\n', "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + '\nExternal change.\n');
	await assert.rejects(stale.tools.get("section_insert_target").execute("stale-child", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + '\nExternal change.\n');
});

test("Mellum two-anchor preparation performs guarded ordered insertion", async t => {
	const initial = "# Notebook\n\n## Agenda\n\n4) Welcome\n5) Demo\n6) Cleanup\n";
	const prompt = 'In note.md: In Agenda, place "Questions" after Demo and before Cleanup.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "list_append_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("list_append_target").execute("between", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace("6) Cleanup", "6) Questions\n7) Cleanup"));
	const checked = await h.emit("tool_result", { toolName: "list_append_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt],
		[initial.replace("6) Cleanup", "6) Other\n7) Cleanup"), "mellum21-instruct-q8", prompt],
		[initial, "mellum21-instruct-q8", prompt.replace('after Demo and before Cleanup', 'after Cleanup and before Demo')],
		[initial, "mellum21-instruct-q8", prompt + " Ask for approval first."],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + "\nExternal edit.\n");
	await assert.rejects(stale.tools.get("list_append_target").execute("stale-between", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + "\nExternal edit.\n");
});

test("Mellum scoped checkbox state preserves duplicate tasks in a separate list", async t => {
	const initial = "# Notebook\n\n## Errands\n\n- [ ] Collect samples\n  - [x] Label jars\n  - [x] Calibrate scale\n\n## Archive tasks\n\n- [x] Label jars\n";
	const prompt = 'In note.md: Make "Label jars" unchecked under Errands; leave the archive list alone.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "list_set_checked_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("list_set_checked_target").execute("scoped-state", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace("  - [x] Label jars", "  - [ ] Label jars"));
	const checked = await h.emit("tool_result", { toolName: "list_set_checked_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt],
		[initial, "mellum21-instruct-q8", prompt.replace('archive list', 'Errands list')],
		[initial, "mellum21-instruct-q8", prompt.replace('archive list', 'missing list')],
		[initial, "mellum21-instruct-q8", prompt + " Ask for approval first."],
		[initial + "\n## Archive\n\n- [ ] Keep.\n", "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + "\nExternal edit.\n");
	await assert.rejects(stale.tools.get("list_set_checked_target").execute("stale-scoped-state", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + "\nExternal edit.\n");
});

test("Mellum checkbox hierarchy requests bind exact nested items and retain stale guards", async t => {
	const initial = "# Notebook\n\n## Errands\n\n- [ ] Collect samples\n  - [ ] Label jars\n  - [x] Calibrate scale\n- [ ] Mail permits\n";
	const prompt = 'In note.md: Mark "Label jars" as complete in Errands. Keep the hierarchy.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "list_set_checked_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("list_set_checked_target").execute("hierarchy", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace("[ ] Label jars", "[x] Label jars"));
	const checked = await h.emit("tool_result", { toolName: "list_set_checked_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt],
		[initial, "mellum21-instruct-q8", prompt + " Ask for approval first."],
		[initial.replace("- [ ] Mail permits", "- [ ] Label jars"), "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + "\nExternal edit.\n");
	await assert.rejects(stale.tools.get("list_set_checked_target").execute("stale-hierarchy", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + "\nExternal edit.\n");
});

test("Mellum identity-first row updates copy inspected selectors and preserve naming constraints", async t => {
	const initial = "# Notebook\n\n## Supplies\n\n| Material | Quantity | Owner |\n| --- | --- | --- |\n| Blue \\| Gold | 2 rolls | Dev |\n| Linen | 3 rolls | Rae |\n";
	const prompt = 'In note.md: For the material named "Blue | Gold", set Owner to Ari. Preserve the material name and the rest of the row.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "table_update_cell_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("table_update_cell_target").execute("named", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial.replace("2 rolls | Dev", "2 rolls | Ari"));
	assert.equal(result.terminate, true);
	const checked = await h.emit("tool_result", { toolName: "table_update_cell_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, request] of [
		[initial, "other", prompt],
		[initial, "mellum21-instruct-q8", prompt.replace("set Owner", "set Material")],
		[initial, "mellum21-instruct-q8", prompt + " Ask for approval first."],
		[initial + "\n## Other\n\n" + initial.slice(initial.indexOf("| Material")), "mellum21-instruct-q8", prompt],
		[initial.replace("| Linen | 3 rolls | Rae |", "| Blue \\| Gold | 3 rolls | Rae |"), "mellum21-instruct-q8", prompt],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(request);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(prompt);
	await writeFile(stale.path, initial + "\nExternal edit.\n");
	await assert.rejects(stale.tools.get("table_update_cell_target").execute("stale-named", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + "\nExternal edit.\n");
});

test("Mellum ordered row preparation preserves column boundaries, scope and stale guards", async t => {
	const initial = "# Notes\n\n## Roster\n\n| Label | Slot | Owner |\n| --- | --- | --- |\n| Existing | noon | Ari |\n";
	const request = "In note.md: Add this equipment entry at the end of Roster: New dinghy, evening, Jules.";
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(request);
	assert.equal(h.routing.preparedWriteBinding(), "table_add_row_target");
	assert.equal(await readFile(h.path, "utf8"), initial);
	const result = await h.tools.get("table_add_row_target").execute("row", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), initial + "| New dinghy | evening | Jules |\n");
	assert.equal(result.terminate, true);
	const checked = await h.emit("tool_result", { toolName: "table_add_row_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	for (const [document, model, prompt] of [
		[initial, "other", request],
		[initial, "mellum21-instruct-q8", request.replace(", evening, Jules", ", Jules")],
		[initial + "\n## Other\n\n" + initial.slice(initial.indexOf("## Roster")), "mellum21-instruct-q8", request],
		[initial, "mellum21-instruct-q8", request + " Ask me before editing."],
	]) {
		const declined = await harness(t, true, false, document, "note.md", model);
		await declined.start(prompt);
		assert.equal(declined.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(declined.path, "utf8"), document);
	}
	const stale = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await stale.start(request);
	await writeFile(stale.path, initial + "\nExternal edit.\n");
	await assert.rejects(stale.tools.get("table_add_row_target").execute("stale-row", {}, undefined, undefined, stale.ctx),
		(error: any) => error.kind === "stale" && error.exitCode === 3);
	assert.equal(await readFile(stale.path, "utf8"), initial + "\nExternal edit.\n");
});

test("Mellum captured task requests become complete guarded operations before model argument selection", async t => {
	const initial = "# Notebook\n\n## Errands\n\n- [ ] Collect samples\n  - [ ] Label jars\n  - [x] Calibrate scale\n- [ ] Mail permits\n";
	for (const sample of [
		{ prompt: "Change Calibrate scale back to unchecked in Errands, keeping every task in its current position.",
			name: "list_set_checked_target", after: initial.replace("[x] Calibrate scale", "[ ] Calibrate scale") },
		{ prompt: "Drop the Label jars task only. Preserve the rest of Errands.",
			name: "list_remove_target", after: initial.replace("  - [ ] Label jars\n", "") },
	]) {
		const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
		await h.start(`In note.md: ${sample.prompt}`);
		assert.equal(h.routing.preparedWriteBinding(), sample.name);
		assert.equal(await readFile(h.path, "utf8"), initial);
		assert.match(h.routing.markdownMutationRemedy("list_edit") ?? "", new RegExp(sample.name));
		const result = await h.tools.get(sample.name).execute("prepared-task", {}, undefined, undefined, h.ctx);
		assert.equal(await readFile(h.path, "utf8"), sample.after);
		assert.equal(result.terminate, true);
		const checked = await h.emit("tool_result", { toolName: sample.name, ...result, isError: false });
		assert.equal(checked.details.verification.verified, true);
		assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
		assert.equal(h.routing.preparedWriteBinding(), undefined);
	}
});

test("Mellum task preparation preserves approvals, model scope and intervening external edits", async t => {
	const initial = "# Notebook\n\n## Errands\n\n- [ ] Collect samples\n  - [ ] Label jars\n  - [x] Calibrate scale\n";
	const prompt = "In note.md: Drop the Label jars task only. Preserve the rest of Errands.";
	const foreign = await harness(t, true, false, initial, "note.md", "other");
	await foreign.start(prompt);
	assert.equal(foreign.routing.preparedWriteBinding(), undefined);
	assert.equal(await readFile(foreign.path, "utf8"), initial);
	const approval = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await approval.start(prompt + " Ask me before making any change.");
	assert.equal(approval.routing.preparedWriteBinding(), undefined);
	assert.equal(await readFile(approval.path, "utf8"), initial);
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "list_remove_target");
	await execute(resolve(process.cwd(), "../../target/debug/incise"), ["frontmatter-set", h.path,
		"--args", JSON.stringify({ key: "external", value: true }), "--json"]);
	const changed = await readFile(h.path, "utf8");
	await assert.rejects(() => h.tools.get("list_remove_target").execute("stale-task", {}, undefined, undefined, h.ctx), /changed|hash|stale|match/i);
	assert.equal(await readFile(h.path, "utf8"), changed);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
});

test("Mellum named-row assignment bypasses malformed model selectors and retains actual checks", async t => {
	const initial = "# Notebook\n\n## Sites\n\n| Site | Window | Lead |\n| --- | --- | --- |\n| Blue \\| Green | noon | Eli |\n| South pier | dawn | Noor |\n";
	const prompt = 'In note.md: Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.';
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.preparedWriteBinding(), "table_update_cell_target");
	assert.deepEqual(h.tools.get("table_update_cell_target").parameters.properties, {});
	assert.match(h.routing.markdownMutationRemedy("table_edit") ?? "", /table_update_cell_target/);
	const result = await h.tools.get("table_update_cell_target").execute("named-row", {}, undefined, undefined, h.ctx);
	assert.equal(result.terminate, true);
	assert.equal(await readFile(h.path, "utf8"), initial.replace("Green | noon | Eli", "Green | noon | Ada"));
	const checked = await h.emit("tool_result", { toolName: "table_update_cell_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
	const other = await harness(t, true, false, initial, "note.md", "other");
	await other.start(prompt);
	assert.equal(other.routing.preparedWriteBinding(), undefined);
	assert.equal(await readFile(other.path, "utf8"), initial);
});

test("Mellum scoped cell replacement resolves the operation before action-enum selection", async t => {
	const initial = "# Notebook\n\n## Sites\n\n| Site | Window | Lead |\n| --- | --- | --- |\n| South pier | dawn | Noor |\n";
	const h = await harness(t, true, false, initial, "note.md", "mellum21-instruct-q8");
	await h.start('In note.md: For the South pier row in Sites, replace its Window cell with "sunrise" and retain the rest.');
	assert.equal(h.routing.preparedWriteBinding(), "table_update_cell_target");
	const result = await h.tools.get("table_update_cell_target").execute("replace-cell", {}, undefined, undefined, h.ctx);
	assert.equal(result.terminate, true);
	assert.equal(await readFile(h.path, "utf8"), initial.replace("South pier | dawn", "South pier | sunrise"));
	const checked = await h.emit("tool_result", { toolName: "table_update_cell_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, (await h.checkNative()).hash);
});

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

const tableBefore = "# Project\n\n## Everyday maintenance\n\n### Services\n\n| Service | Owner  | State   |\n| ------- | ------ | ------- |\n| gamma   | Devon  | pending |\n| delta   | Sloane | ready   |\n| epsilon | Morgan | pending |\n\n## Other\n\nKeep this prose.\n";
const contextualPrompt = "In that table, mark gamma done and change its owner to Rowan. Preserve every other cell and document.";

async function contextualHarness(t: any, initial = tableBefore, enabled = true) {
	const h = await harness(t, true, enabled, initial, "README.md");
	const root = resolve(process.cwd(), "../..");
	const rows = (await readFile(join(root, "bench/results/sensenova_pi_candidate010_tool_only_broader_v51_v1_20261203_live/raw.jsonl"), "utf8")).trim().split("\n").map(line => JSON.parse(line));
	// Recorded native messages are replayed as test history; no generation or
	// recorded file is modified. Routing must inspect this fresh file's bytes.
	for (const message of rows[2].native_pi.messages) {
		if (message.role !== "system") h.ctx.sessionManager.appendMessage(message);
	}
	h.ctx.sessionManager = SessionManager.open(h.ctx.sessionManager.getSessionFile()!);
	return h;
}

test("a resumed contextual table request becomes one fresh hash-guarded compound write", async t => {
	const h = await contextualHarness(t), history = JSON.stringify(h.ctx.sessionManager.getBranch());
	await h.start(contextualPrompt);
	assert.equal(h.routing.preparedWriteBinding(), "table_update_cell_target");
	assert.equal(JSON.stringify(h.ctx.sessionManager.getBranch()), history);
	const result = await h.tools.get("table_update_cell_target").execute("compound", {}, undefined, undefined, h.ctx);
	assert.equal(result.terminate, true);
	assert.equal(result.details.route, "table-update-values-target");
	assert.deepEqual(result.details.resolvedArguments.updates.map((update: any) => [update.column, update.value]), [["State", "done"], ["Owner", "Rowan"]]);
	assert.equal(await readFile(h.path, "utf8"), tableBefore.replace("| gamma   | Devon  | pending |", "| gamma   | Rowan  | done    |"));
	const checked = await h.emit("tool_result", { toolName: "table_update_cell_target", ...result, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, createHash("sha256").update(await readFile(h.path)).digest("hex"));
	assert.equal(h.routing.preparedWriteBinding(), undefined);
});

test("contextual routing declines wrong parents, duplicate identities, multiple eligible tables and default mode", async t => {
	for (const initial of [tableBefore.replace("Everyday maintenance", "Different parent"),
		tableBefore.replace("| delta   | Sloane | ready   |", "| gamma   | Sloane | ready   |"),
		tableBefore + "\n## Another\n\n| Service | Owner | State |\n| --- | --- | --- |\n| other | Pat | done |\n"]) {
		const h = await contextualHarness(t, initial);
		await h.start(contextualPrompt);
		assert.equal(h.routing.preparedWriteBinding(), undefined);
		assert.equal(await readFile(h.path, "utf8"), initial);
	}
	const disabled = await contextualHarness(t, tableBefore, false);
	await disabled.start(contextualPrompt);
	assert.equal(disabled.routing.preparedWriteBinding(), undefined);
	const foreign = await contextualHarness(t); foreign.ctx.model.id = "gemma-4";
	await foreign.start(contextualPrompt);
	assert.equal(foreign.routing.preparedWriteBinding(), undefined);
});

test("contextual writes refuse stale bytes and a mismatched session cwd", async t => {
	const h = await contextualHarness(t);
	await h.start(contextualPrompt);
	assert.equal(h.routing.preparedWriteBinding(), "table_update_cell_target");
	const changed = tableBefore.replace("Keep this prose.", "New external prose.");
	await writeFile(h.path, changed);
	await assert.rejects(() => h.tools.get("table_update_cell_target").execute("stale", {}, undefined, undefined, h.ctx), /changed|hash|stale|match/i);
	assert.equal(await readFile(h.path, "utf8"), changed);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	const mismatched = await contextualHarness(t);
	mismatched.ctx.cwd = join(mismatched.ctx.cwd, "another-project");
	await mismatched.start(contextualPrompt);
	assert.equal(mismatched.routing.preparedWriteBinding(), undefined);
});

test("compound refusal restores the exact preimage and preserves concurrent external edits", async t => {
	const h = await contextualHarness(t);
	await h.start(contextualPrompt);
	h.refuseOwner();
	await assert.rejects(() => h.tools.get("table_update_cell_target").execute("rollback", {}, undefined, undefined, h.ctx), /Injected Owner refusal/);
	assert.equal(await readFile(h.path, "utf8"), tableBefore);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	const restored = await h.checkNative();
	assert.equal(restored.hash, createHash("sha256").update(tableBefore).digest("hex"));
	assert.equal(restored.status, "clean");
	const concurrent = await contextualHarness(t);
	await concurrent.start(contextualPrompt);
	concurrent.refuseOwner(true);
	await assert.rejects(() => concurrent.tools.get("table_update_cell_target").execute("partial", {}, undefined, undefined, concurrent.ctx), /Earlier successful steps may remain/);
	assert.equal(await readFile(concurrent.path, "utf8"), tableBefore
		.replace("| gamma   | Devon  | pending |", "| gamma   | Devon  | done    |")
		.replace("Keep this prose.", "External edit arrived."));
	assert.equal(concurrent.routing.preparedWriteBinding(), undefined);
	assert.equal((await concurrent.checkNative()).hash, createHash("sha256").update(await readFile(concurrent.path)).digest("hex"));
});

test("Mellum direct-child condition prepares a complete hash-guarded own-body append", async t => {
	const prompt = `In guide.md: Only if Guide still contains a Notes child, append "Inspection booked." to Guide's own body. Otherwise leave everything alone.`;
	const h = await harness(t, true, false, before, "guide.md", "mellum21-instruct-q8");
	await h.start(prompt);
	assert.equal(h.routing.requestPolicyState()?.policy, undefined);
	assert.equal(h.routing.preparedWriteBinding(), "section_append_target");
	assert.equal(await readFile(h.path, "utf8"), before);
	const result = await h.tools.get("section_append_target").execute("test", {}, undefined, undefined, h.ctx);
	assert.equal(await readFile(h.path, "utf8"), before.replace("# Guide\n\n", "# Guide\n\nInspection booked.\n\n"));
	const check = await h.checkNative();
	assert.equal(check.hash, result.details.hash);
	assert.equal(check.hash, createHash("sha256").update(await readFile(h.path)).digest("hex"));
});

test("Mellum absent direct child reports its full scoped path without editing", async t => {
	const h = await harness(t, true, false, before, "guide.md", "mellum21-instruct-q8");
	await h.start(`In guide.md: Only if Notes contains a Tasks child, append "Inspection booked." to Notes's own body. Otherwise leave everything alone.`);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	const tool = h.tools.get("condition_result_target");
	assert.ok(tool);
	const result = await tool.execute("test", {}, undefined, undefined, h.ctx);
	assert.equal(result.details.changed, false);
	assert.match(result.content[0].text, /Guide > Notes > Tasks/);
	assert.equal(await readFile(h.path, "utf8"), before);
});

test("Mellum child condition keeps approval, extra-intent and missing-file guards", async t => {
	const base = `Only if Guide contains a Notes child, append "Inspection booked." to Guide's own body. Otherwise leave everything alone.`;
	for (const prompt of [base + " Ask for approval before editing.", base + " Also read Notes.", base.replace("Guide's", "Other's")]) {
		const h = await harness(t, true, false, before, "guide.md", "mellum21-instruct-q8");
		await h.start("In guide.md: " + prompt);
		assert.equal(h.routing.preparedWriteBinding(), undefined);
		assert.ok(h.routing.requestPolicyState()?.policy);
		assert.equal(await readFile(h.path, "utf8"), before);
	}
	const h = await harness(t, true, false, before, "guide.md", "mellum21-instruct-q8");
	await h.start("In missing.md: " + base);
	assert.equal(h.routing.preparedWriteBinding(), undefined);
	assert.ok(h.routing.requestPolicyState()?.policy);
});

test("direct-child preparation remains Mellum-scoped and stale observations refuse edits", async t => {
	const prompt = `In guide.md: Only if Guide contains a Notes child, append "Inspection booked." to Guide's own body. Otherwise leave everything alone.`;
	const other = await harness(t, true, false, before, "guide.md", "sensenova-loop-9b-q8");
	await other.start(prompt);
	assert.equal(other.routing.preparedWriteBinding(), undefined);
	const h = await harness(t, true, false, before, "guide.md", "mellum21-instruct-q8");
	await h.start(prompt);
	const binary = resolve(process.cwd(), "../../target/debug/incise");
	const snapshot = JSON.parse((await execute(binary, ["outline", h.path, "--json"], { encoding: "utf8" })).stdout);
	await execute(binary, ["section-append", h.path, "--args", JSON.stringify({ section: { heading: "Guide > Notes" }, text: "External edit." }), "--if-match", snapshot.hash, "--json"], { encoding: "utf8" });
	const check = await h.checkNative();
	assert.equal(check.hash, createHash("sha256").update(await readFile(h.path)).digest("hex"));
	const external = await readFile(h.path, "utf8");
	await assert.rejects(() => h.tools.get("section_append_target").execute("test", {}, undefined, undefined, h.ctx));
	assert.equal(await readFile(h.path, "utf8"), external);
});
