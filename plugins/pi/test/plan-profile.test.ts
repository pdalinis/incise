import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { copyFile, mkdtemp, readdir, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";

import type { ExecOptions, ExecResult, ExtensionAPI } from "@earendil-works/pi-coding-agent";
import inciseExtension from "../extension/index.ts";
import {
	applyAtomically, askText, changedRegions, groundDocument, groundedParameters, installPlanProfile, itemWords, PLAN_GUIDE, PLAN_TOOL_NAME,
	plannerMessages, PlanRefusal, requestText, reviewObjection, rowLabels, sha256, translatePlan, type Planner,
} from "../extension/plan-profile.ts";

const repository = resolve(process.cwd(), "..", "..");
const binary = resolve(repository, "target", "debug", "incise");
const LIBRARY = resolve(repository, "bench/synthetic/mellum-kb-independent10-v1-20261204/library.md");
const COMMONS = resolve(repository, "bench/synthetic/mellum-kb-independent2-20261204/commons.md");

function exec(command: string, args: string[], options: ExecOptions = {}): Promise<ExecResult> {
	return new Promise((resolvePromise, reject) => {
		const child = spawn(command, args, { cwd: options.cwd, signal: options.signal, stdio: ["ignore", "pipe", "pipe"] });
		let stdout = "", stderr = "";
		child.stdout.setEncoding("utf8"); child.stderr.setEncoding("utf8");
		child.stdout.on("data", chunk => { stdout += chunk; });
		child.stderr.on("data", chunk => { stderr += chunk; });
		child.on("error", reject);
		child.on("close", code => resolvePromise({ stdout, stderr, code: code ?? 1, killed: false, truncated: false }));
	});
}

async function copyOf(fixture: string): Promise<string> {
	const dir = await mkdtemp(join(tmpdir(), "incise-plan-"));
	const path = join(dir, fixture.split("/").pop()!);
	await copyFile(fixture, path);
	return path;
}

async function expectedSha(caseId: string, source: string): Promise<string> {
	const cases = JSON.parse(await readFile(resolve(repository, "bench/synthetic", source, "cases.json"), "utf8")).cases;
	return cases.find((c: { id: string }) => c.id === caseId).expected_sha256;
}

test("grounds a document through the Incise readers", async () => {
	const path = await copyOf(LIBRARY);
	const g = await groundDocument(exec, binary, path, "library.md");
	assert.equal(g.hash, sha256(await readFile(path)));
	assert.ok(g.sections.includes("Field library > Collections > Coastal maps > Attributions > Review"));
	assert.deepEqual(Object.keys(g.lists).sort(), ["Field library > Loan checklist", "Field library > Return checklist"]);
	assert.ok(g.items.includes("Label folder"));
	assert.deepEqual(g.rows["Source = Tidal chart"], { Source: "Tidal chart" });
	assert.ok(g.keys.includes("edition"));
	assert.ok(g.outline.some(e => e.path === "Field library > Pickup" && e.level === 2));
});

test("grounded parameters enumerate only this document's addresses", async () => {
	const g = await groundDocument(exec, binary, await copyOf(LIBRARY), "library.md");
	const schema = groundedParameters(g) as any;
	const text = JSON.stringify(schema);
	assert.deepEqual(Object.keys(schema.properties), ["decision", "message", "steps"]);
	assert.ok(text.includes("Field library > Loan checklist"));
	assert.ok(!text.includes("Commons Notebook"));
	const variants = schema.properties.steps.items.anyOf as any[];
	const integer = variants.find(v => v.properties.op.const === "field_set" && v.properties.type.const === "integer");
	assert.deepEqual(integer.properties.value, { type: "integer" });
	const sub = variants.find(v => v.properties.op.const === "section_add_subsection");
	assert.ok(sub.required.includes("body"));
});

test("row labels use the first unique column and fall back to every cell", () => {
	assert.deepEqual(rowLabels(["A", "B"], [["x", "1"], ["y", "1"]]), { "A = x": { A: "x" }, "A = y": { A: "y" } });
	assert.deepEqual(Object.keys(rowLabels(["A"], [["x"], ["x"]])), ["A = x"]);
});

test("item text loses a copied marker or checkbox, never words", () => {
	assert.equal(itemWords("- [ ] Pack charts"), "Pack charts");
	assert.equal(itemWords("4) Safety briefing"), "Safety briefing");
	assert.equal(itemWords("[x] Done"), "Done");
	assert.equal(itemWords("Plain words"), "Plain words");
});

test("plans refuse invented targets and mismatched types before touching the file", async () => {
	const g = await groundDocument(exec, binary, await copyOf(LIBRARY), "library.md");
	assert.throws(() => translatePlan([{ op: "section_append_text", section: "Field library > Travel", text: "x" }], g), PlanRefusal);
	assert.throws(() => translatePlan([{ op: "list_check_item", list: "Field library > Loan checklist", item: "- [ ] Scan cover" }], g), PlanRefusal);
	assert.throws(() => translatePlan([{ op: "field_set", key: "edition", type: "integer", value: true }], g), PlanRefusal);
	assert.throws(() => translatePlan([], g), PlanRefusal);
});

test("verbs translate to Incise operations, carrying earlier renames", async () => {
	const g = await groundDocument(exec, binary, await copyOf(COMMONS), "commons.md");
	const ops = translatePlan([
		{ op: "section_rename", section: "Commons Notebook > Work > Kestrel", new_heading: "Osprey" },
		{ op: "section_add_subsection", parent: "Commons Notebook > Work > Kestrel", at: "last", heading: "### Access", body: "Use the west entrance." },
	], g);
	assert.deepEqual(ops.map(o => o.operation), ["section-rename", "section-insert"]);
	assert.equal(ops[1].args.section, "Commons Notebook > Work > Osprey");
	assert.equal(ops[1].args.position, "last-child");
	assert.equal(ops[1].args.heading, "Access");
});

for (const [caseId, source, fixture, steps] of [
	["rename-and-child", "mellum-kb-independent2-20261204", COMMONS, [
		{ op: "section_rename", section: "Commons Notebook > Work > Kestrel", new_heading: "Osprey" },
		{ op: "section_add_subsection", parent: "Commons Notebook > Work > Kestrel", at: "last", heading: "Access", body: "Use the west entrance." }]],
	["errand-uncheck", "mellum-kb-independent2-20261204", COMMONS, [
		{ op: "list_uncheck_item", list: "Commons Notebook > Errands", item: "Calibrate scale" }]],
	["review-level", "mellum-kb-independent10-v1-20261204", LIBRARY, [
		{ op: "section_set_level", section: "Field library > Collections > Coastal maps > Attributions > Review", level: 4 }]],
	["inventory-add", "mellum-kb-independent10-v1-20261204", LIBRARY, [
		{ op: "table_add_row", table: "Field library > Inventory", values: ["Index cards", "Mara", "6", "box-D"] }]],
] as const) {
	test(`applies ${caseId} to the case's expected document bytes`, async () => {
		const path = await copyOf(fixture);
		const g = await groundDocument(exec, binary, path, "doc.md");
		const result = await applyAtomically(exec, binary, path, g.hash, translatePlan(structuredClone(steps), g));
		assert.equal(result.changed, true);
		assert.equal(sha256(await readFile(path)), await expectedSha(caseId, source));
	});
}

test("a refused step leaves the original byte-identical and no temporary file", async () => {
	const path = await copyOf(LIBRARY);
	const before = await readFile(path);
	const g = await groundDocument(exec, binary, path, "library.md");
	const ops = translatePlan([
		{ op: "section_append_text", section: "Field library > Pickup", text: "Bundle packed." },
		{ op: "section_set_level", section: "Field library > Pickup", level: 2 },
	], g);
	await assert.rejects(applyAtomically(exec, binary, path, g.hash, ops), (e: Error) => /Nothing was applied\. Step 2/.test(e.message));
	assert.ok((await readFile(path)).equals(before));
	assert.deepEqual((await readdir(resolve(path, ".."))).filter(f => f.includes("incise-plan")), []);
});

test("a stale offered hash applies nothing", async () => {
	const path = await copyOf(LIBRARY);
	const g = await groundDocument(exec, binary, path, "library.md");
	await writeFile(path, (await readFile(path, "utf8")) + "\nEdited elsewhere.\n");
	const before = await readFile(path);
	await assert.rejects(applyAtomically(exec, binary, path, g.hash,
		translatePlan([{ op: "section_append_text", section: "Field library > Pickup", text: "x" }], g)), PlanRefusal);
	assert.ok((await readFile(path)).equals(before));
});

test("planner messages carry the document, levelled heading paths and the user's exact request", async () => {
	const g = await groundDocument(exec, binary, await copyOf(LIBRARY), "bench/x/library.md");
	const [system, user] = plannerMessages(g, requestText("In `bench/x/library.md`: Reopen Label folder in Loan checklist."));
	assert.equal(system.content, PLAN_GUIDE);
	assert.match(user.content, /^Document `library\.md`:\n```markdown\n---\ntitle: Field library/);
	assert.match(user.content, /\nlevel 2: Field library > Pickup\n/);
	assert.match(user.content, /\n\nRequest: Reopen Label folder in Loan checklist\.$/);
});

function fakePi() {
	const tools = new Map<string, any>(), commands = new Map<string, any>(), events = new Map<string, any>();
	const pi = {
		exec,
		registerTool(tool: any) { tools.set(tool.name, tool); },
		registerCommand(name: string, command: any) { commands.set(name, command); },
		on(name: string, handler: any) { events.set(name, handler); },
		getActiveTools() { return [...tools.keys()]; },
		setActiveTools() {},
	} as unknown as ExtensionAPI;
	return { pi, tools, commands, events };
}

test("INCISE_PROFILE=plan registers only the plan tool", async () => {
	const { pi, tools, commands } = fakePi();
	const saved = { bin: process.env.INCISE_BIN, profile: process.env.INCISE_PROFILE };
	process.env.INCISE_BIN = binary;
	process.env.INCISE_PROFILE = "plan";
	try {
		await inciseExtension(pi);
	} finally {
		for (const [key, value] of [["INCISE_BIN", saved.bin], ["INCISE_PROFILE", saved.profile]] as const) {
			if (value === undefined) delete process.env[key]; else process.env[key] = value;
		}
	}
	assert.deepEqual([...tools.keys()], [PLAN_TOOL_NAME]);
	assert.ok(commands.has("incise-doctor"));
});

test("the plan tool plans with the user's words and applies the whole plan or nothing", async () => {
	const path = await copyOf(LIBRARY);
	const cwd = resolve(path, "..");
	const seen: Array<{ messages: any[]; schema: any }> = [];
	let next: unknown;
	const planner: Planner = async (_model, messages, schema) => { seen.push({ messages, schema }); return next; };
	const { pi, tools, events } = fakePi();
	installPlanProfile(pi, { path: binary, source: "env" } as any, { planner });
	const tool = tools.get(PLAN_TOOL_NAME);
	const ctx = { cwd, model: { id: "m", baseUrl: "http://127.0.0.1:1/v1", api: "openai-completions" } };
	const start = await events.get("before_agent_start")({ prompt: "In `library.md`: Reopen Label folder in Loan checklist.", systemPrompt: "base" }, ctx);
	assert.match(start.systemPrompt, /markdown_plan/);

	next = { decision: "edit", message: "Reopen it.", steps: [{ op: "list_uncheck_item", list: "Field library > Loan checklist", item: "Label folder" }] };
	const done = await tool.execute("a", { path: "library.md" }, undefined, undefined, ctx);
	assert.match(seen[0].messages[1].content, /Request: Reopen Label folder in Loan checklist\.$/);
	assert.ok(JSON.stringify(seen[0].schema).includes("Label folder"));
	assert.equal(done.terminate, true);
	assert.equal(done.details.changed, true);
	assert.match(done.content[0].text, /^Applied all 1 step to `library\.md`:\n1\. /);
	assert.match(await readFile(path, "utf8"), /  \+ \[ \] Label folder/);

	next = { decision: "ask", message: "Which Notes section?", steps: [] };
	const asked = await tool.execute("b", { path: "library.md" }, undefined, undefined, ctx);
	assert.equal(asked.content[0].text, "Which Notes section?");
	assert.equal(asked.details.changed, false);

	const before = await readFile(path);
	next = { decision: "edit", message: "x", steps: [
		{ op: "section_append_text", section: "Field library > Pickup", text: "Bundle packed." },
		{ op: "section_append_text", section: "Field library > Travel", text: "x" }] };
	await assert.rejects(tool.execute("c", { path: "library.md" }, undefined, undefined, ctx), (e: Error) => /^Nothing was applied\./.test(e.message));
	assert.ok((await readFile(path)).equals(before));
});

test("rows, columns and items are tied to their own table or list", async () => {
	const g = await groundDocument(exec, binary, await copyOf(LIBRARY), "library.md");
	assert.throws(() => translatePlan([{ op: "table_update_cell", table: "Field library > Credits", row: "Source = Tidal chart", column: "Owner", value: "x" }], g), PlanRefusal);
	assert.throws(() => translatePlan([{ op: "table_update_cell", table: "Field library > Inventory", row: "Source = Tidal chart", column: "Hours", value: "x" }], g), PlanRefusal);
	assert.throws(() => translatePlan([{ op: "list_check_item", list: "Field library > Return checklist", item: "Scan cover" }], g), PlanRefusal);
	const schema = JSON.stringify(groundedParameters(g));
	assert.ok(schema.includes('"table":{"const":"Field library > Inventory"}'));
	assert.ok(schema.includes('"minItems":4,"maxItems":4'));
});

test("new headings are one heading, section text has no headings, quoted strings lose one layer", async () => {
	const g = await groundDocument(exec, binary, await copyOf(LIBRARY), "library.md");
	assert.throws(() => translatePlan([{ op: "section_add_sibling", next_to: "Field library > Pickup", side: "after", heading: "Field library > Access", body: "x" }], g), PlanRefusal);
	assert.throws(() => translatePlan([{ op: "section_replace_text", section: "Field library > Pickup", text: "# Pickup\n\nNew." }], g), PlanRefusal);
	assert.equal(translatePlan([{ op: "section_add_sibling", next_to: "Field library > Pickup", side: "after", heading: "### Access", body: "x" }], g)[0].args.heading, "Access");
	assert.equal(translatePlan([{ op: "field_set", key: "summary", type: "string", value: "\"true\"" }], g)[0].args.value, "true");
	assert.equal(translatePlan([{ op: "field_set", key: "summary", type: "string", value: "plain" }], g)[0].args.value, "plain");
});

test("changed regions number each contiguous change", () => {
	assert.deepEqual(changedRegions("a\nb\nc\nd", "a\nB\nc\nd\ne"), ["- b\n+ B", "+ e"]);
	assert.deepEqual(changedRegions("same", "same"), []);
});

test("a review objects to unrequested or missing changes, and only then", () => {
	const regions = ["+ one", "- two"];
	assert.equal(reviewObjection({ unrequested_changes: [], everything_requested_done: true, problem: "" }, regions), undefined);
	assert.match(reviewObjection({ unrequested_changes: [2], everything_requested_done: true, problem: "extra removal" }, regions)!, /did not ask for:\n- two \(extra removal\)\.$/);
	assert.match(reviewObjection({ unrequested_changes: [], everything_requested_done: false, problem: "" }, regions)!, /did not do everything/);
	assert.equal(reviewObjection({ unrequested_changes: [9], everything_requested_done: true, problem: "" }, regions), undefined);
});

test("an ask always ends with a question", () => {
	assert.equal(askText("Which Notes section?"), "Which Notes section?");
	assert.equal(askText("Deleting Archive removes its text."), "Deleting Archive removes its text.\n\nShould I go ahead?");
});

test("the review catches an unrequested step and only the corrected plan is saved", async () => {
	const path = await copyOf(LIBRARY);
	const cwd = resolve(path, "..");
	const replies: unknown[] = [
		{ decision: "edit", message: "x", steps: [
			{ op: "list_remove_item", list: "Field library > Loan checklist", item: "Scan cover" },
			{ op: "section_append_text", section: "Field library > Pickup", text: "Bundle packed." }] },
		{ unrequested_changes: [1], everything_requested_done: true, problem: "Scan cover was removed." },
		{ decision: "edit", message: "x", steps: [{ op: "section_append_text", section: "Field library > Pickup", text: "Bundle packed." }] },
		{ unrequested_changes: [], everything_requested_done: true, problem: "" },
	];
	const calls: any[][] = [];
	const planner: Planner = async (_m, messages) => { calls.push(messages); return replies.shift(); };
	const { pi, tools, events } = fakePi();
	installPlanProfile(pi, { path: binary, source: "env" } as any, { planner, review: true });
	const ctx = { cwd, model: { id: "m", baseUrl: "http://127.0.0.1:1/v1", api: "openai-completions" } };
	await events.get("before_agent_start")({ prompt: "In `library.md`: Add a paragraph \"Bundle packed.\" to Pickup.", systemPrompt: "" }, ctx);
	const done = await tools.get(PLAN_TOOL_NAME).execute("a", { path: "library.md" }, undefined, undefined, ctx);
	const text = await readFile(path, "utf8");
	assert.match(text, /Scan cover/);
	assert.match(text, /Bundle packed\./);
	assert.equal(done.details.attempts.length, 1);
	assert.match(calls[1][1].content, /^Request: Add a paragraph/);
	assert.match(calls[2].at(-1).content, /^That plan was not saved\. A check of the resulting changes found that it made changes the request did not ask for/);
});

test("when both attempts fail nothing is saved", async () => {
	const path = await copyOf(LIBRARY);
	const before = await readFile(path);
	const bad = { decision: "edit", message: "x", steps: [{ op: "list_remove_item", list: "Field library > Loan checklist", item: "Scan cover" }] };
	const objection = { unrequested_changes: [1], everything_requested_done: false, problem: "wrong item" };
	const replies: unknown[] = [bad, objection, bad, objection];
	const { pi, tools, events } = fakePi();
	installPlanProfile(pi, { path: binary, source: "env" } as any, { planner: async () => replies.shift(), review: true });
	const ctx = { cwd: resolve(path, ".."), model: { id: "m", baseUrl: "http://127.0.0.1:1/v1", api: "openai-completions" } };
	await events.get("before_agent_start")({ prompt: "In `library.md`: Tick Scan cover.", systemPrompt: "" }, ctx);
	await assert.rejects(tools.get(PLAN_TOOL_NAME).execute("a", { path: "library.md" }, undefined, undefined, ctx), (e: Error) => /^Nothing was applied\. A check/.test(e.message));
	assert.ok((await readFile(path)).equals(before));
	assert.deepEqual((await readdir(resolve(path, ".."))).filter(f => f.includes("incise-plan")), []);
});
