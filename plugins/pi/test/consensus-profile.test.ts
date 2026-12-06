import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { copyFile, mkdtemp, readdir, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";

import type { ExecOptions, ExecResult, ExtensionAPI } from "@earendil-works/pi-coding-agent";
import inciseExtension from "../extension/index.ts";
import { CONSENSUS_TOOL_NAME, installConsensusProfile, type ChatMessage, type Complete } from "../extension/consensus-profile.ts";
import { loadMeasuredSchemas } from "../extension/schemas.ts";

const repository = resolve(process.cwd(), "..", "..");
const binary = resolve(repository, "target", "debug", "incise");
const LIBRARY = resolve(repository, "bench/synthetic/mellum-kb-independent10-v1-20261204/library.md");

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
	const dir = await mkdtemp(join(tmpdir(), "incise-consensus-"));
	const path = join(dir, "library.md");
	await copyFile(fixture, path);
	return path;
}

const UNCHECK_PLAN = { decision: "edit", message: "Reopen it.", steps: [{ op: "list_uncheck_item", list: "Field library > Loan checklist", item: "Label folder" }] };
const listCall = (match: string): ChatMessage => ({ role: "assistant", content: "", tool_calls: [{ id: "c1", type: "function", function: { name: "list_edit",
	arguments: JSON.stringify({ path: "library.md", action: "set-checked", list: { heading: "Loan checklist" }, match, checked: false }) } }] });

/** Plan calls carry response_format; tool-loop calls carry tools. */
function scripted(plan: unknown, loop: ChatMessage[]) {
	const seen = { plan: 0, loop: 0 };
	const complete: Complete = async (_model, body) => {
		if (body.response_format) { seen.plan++; return { role: "assistant", content: JSON.stringify(plan) }; }
		seen.loop++;
		return loop.shift() ?? { role: "assistant", content: "Done." };
	};
	return { complete, seen };
}

async function setup(complete: Complete, hasUI = false, choice?: string) {
	const path = await copyOf(LIBRARY);
	const tools = new Map<string, any>(), commands = new Map<string, any>(), events = new Map<string, any>();
	const notes: string[] = [];
	const pi = {
		exec,
		registerTool(tool: any) { tools.set(tool.name, tool); },
		registerCommand(name: string, command: any) { commands.set(name, command); },
		on(name: string, handler: any) { events.set(name, handler); },
	} as unknown as ExtensionAPI;
	installConsensusProfile(pi, { path: binary, source: "env" } as any, { complete, schemas: await loadMeasuredSchemas(exec, binary, "measured") });
	const ctx = { cwd: resolve(path, ".."), hasUI, model: { id: "m", baseUrl: "http://127.0.0.1:1/v1", api: "openai-completions" },
		ui: { select: async () => choice, notify: (m: string) => { notes.push(m); } } };
	await events.get("before_agent_start")({ prompt: "In `library.md`: Reopen Label folder in Loan checklist.", systemPrompt: "" }, ctx);
	const run = () => tools.get(CONSENSUS_TOOL_NAME).execute("x", { path: "library.md" }, undefined, undefined, ctx);
	return { path, run, commands, ctx, notes };
}

async function leftovers(path: string) {
	return (await readdir(resolve(path, ".."))).filter(f => f.startsWith("."));
}

test("identical changes from both methods are saved automatically and can be undone", async () => {
	const { complete, seen } = scripted(UNCHECK_PLAN, [listCall("Label folder")]);
	const { path, run, commands, ctx, notes } = await setup(complete);
	const before = await readFile(path);
	const done = await run();
	assert.equal(done.details.route, "agreed");
	assert.match(done.content[0].text, /two independent methods made identical changes/);
	assert.match(await readFile(path, "utf8"), /  \+ \[ \] Label folder/);
	assert.deepEqual(seen, { plan: 1, loop: 2 });
	assert.deepEqual(await leftovers(path), []);
	await commands.get("incise-undo").handler("", ctx);
	assert.ok((await readFile(path)).equals(before));
	assert.match(notes.at(-1)!, /^Restored /);
});

test("without a UI, a disagreement saves nothing and shows both options", async () => {
	const { complete } = scripted(UNCHECK_PLAN, [listCall("Check stamps")]);
	const { path, run } = await setup(complete);
	const before = await readFile(path);
	const out = await run();
	assert.equal(out.details.route, "escalated");
	assert.ok((await readFile(path)).equals(before));
	assert.match(out.content[0].text, /^Nothing was saved\. The two methods prepared different changes/);
	assert.match(out.content[0].text, /Option 1:\n- {3}\+ \[x\] Label folder\n\+ {3}\+ \[ \] Label folder/);
	assert.match(out.content[0].text, /Option 2:\n- \+ \[x\] Check stamps\n\+ \+ \[ \] Check stamps/);
	assert.match(out.content[0].text, /Which option should I apply, if either\?$/);
	assert.deepEqual(await leftovers(path), []);
});

test("with a UI, the user's chosen option is saved", async () => {
	const { complete } = scripted(UNCHECK_PLAN, [listCall("Check stamps")]);
	const { path, run } = await setup(complete, true, "Apply option 2");
	const out = await run();
	assert.equal(out.details.route, "user-choice");
	assert.match(await readFile(path, "utf8"), /^\+ \[ \] Check stamps$/m);
	assert.match(await readFile(path, "utf8"), /  \+ \[x\] Label folder/);
});

test("with a UI, choosing neither saves nothing", async () => {
	const { complete } = scripted(UNCHECK_PLAN, [listCall("Check stamps")]);
	const { path, run } = await setup(complete, true, "Apply neither");
	const before = await readFile(path);
	assert.equal((await run()).details.route, "user-declined");
	assert.ok((await readFile(path)).equals(before));
});

test("when neither method changes the file nothing is saved", async () => {
	const invented = { decision: "edit", message: "x", steps: [{ op: "section_append_text", section: "Field library > Travel", text: "x" }] };
	const { complete, seen } = scripted(invented, [{ role: "assistant", content: "I could not find that." }]);
	const { path, run } = await setup(complete);
	const before = await readFile(path);
	const out = await run();
	assert.equal(out.details.route, "no-change");
	assert.equal(seen.plan, 2, "one corrected plan is requested after a refusal");
	assert.ok((await readFile(path)).equals(before));
	assert.deepEqual(await leftovers(path), []);
});

test("an ask from the plan is returned without running the second method", async () => {
	const { complete, seen } = scripted({ decision: "ask", message: "Which Notes section", steps: [] }, []);
	const { path, run } = await setup(complete);
	const out = await run();
	assert.equal(out.details.route, "ask");
	assert.equal(out.content[0].text, "Which Notes section\n\nShould I go ahead?");
	assert.equal(seen.loop, 0);
	assert.deepEqual(await leftovers(path), []);
});

test("INCISE_PROFILE=consensus registers only the consensus tool and undo", async () => {
	const tools = new Map<string, any>(), commands = new Map<string, any>();
	const pi = { exec, registerTool(t: any) { tools.set(t.name, t); }, registerCommand(n: string, c: any) { commands.set(n, c); }, on() {} } as unknown as ExtensionAPI;
	const saved = { bin: process.env.INCISE_BIN, profile: process.env.INCISE_PROFILE };
	process.env.INCISE_BIN = binary;
	process.env.INCISE_PROFILE = "consensus";
	try { await inciseExtension(pi); } finally {
		for (const [key, value] of [["INCISE_BIN", saved.bin], ["INCISE_PROFILE", saved.profile]] as const) {
			if (value === undefined) delete process.env[key]; else process.env[key] = value;
		}
	}
	assert.deepEqual([...tools.keys()], [CONSENSUS_TOOL_NAME]);
	assert.ok(commands.has("incise-undo") && commands.has("incise-doctor"));
});

test("a failing tool method gives no second opinion: the plan's change is offered, not saved", async () => {
	let planCalls = 0;
	const complete: Complete = async (_model, body) => {
		if (body.response_format) { planCalls++; return { role: "assistant", content: JSON.stringify(UNCHECK_PLAN) }; }
		throw new Error("The model request failed with HTTP 500. Nothing was saved.");
	};
	const { path, run } = await setup(complete);
	const before = await readFile(path);
	const out = await run();
	assert.equal(out.details.route, "escalated");
	assert.equal(planCalls, 1);
	assert.ok((await readFile(path)).equals(before));
	assert.match(out.content[0].text, /^Nothing was saved\. Only one method prepared a change .*The tool method failed: The model request failed with HTTP 500/);
	assert.match(out.content[0].text, /Option 1:\n- {3}\+ \[x\] Label folder/);
	assert.deepEqual(await leftovers(path), []);
});

test("when both methods fail, nothing is saved and the reasons are reported", async () => {
	const complete: Complete = async () => { throw new Error("connection refused"); };
	const { path, run } = await setup(complete);
	const before = await readFile(path);
	const out = await run();
	assert.equal(out.details.route, "no-change");
	assert.deepEqual(out.details.failures, ["The plan method failed: connection refused", "The tool method failed: connection refused"]);
	assert.ok((await readFile(path)).equals(before));
	assert.deepEqual(await leftovers(path), []);
});
