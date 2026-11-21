import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFile, mkdir, mkdtemp, readFile, rm, symlink, unlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { promisify } from "node:util";
import { Lfm3Focus } from "../extension/lfm3-focus.ts";
import type { Exec } from "../extension/runner.ts";

const execute = promisify(execFile);
const root = resolve(process.cwd(), "../..");
const binary = join(root, "target/debug/incise");
const exec: Exec = async (command, args) => {
	try { return { ...await execute(command, args), code: 0, killed: false }; }
	catch (error: any) { return { stdout: error.stdout ?? "", stderr: error.stderr ?? "", code: error.code ?? 1, killed: false }; }
};
type Instruction = { path: string; hash: string; text: string };

async function fixture(t: { after(fn: () => Promise<void>): void }, customExec: Exec = exec) {
	const temp = await mkdtemp(join(tmpdir(), "incise-focus-context-"));
	t.after(() => rm(temp, { recursive: true, force: true }));
	const cwd = join(temp, "wiki");
	await mkdir(join(cwd, "docs/deep"), { recursive: true });
	await mkdir(join(cwd, "sibling"));
	const file = join(cwd, "docs/deep/handbook.md");
	await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/cedar-operations.md"), file);
	const engine = new Lfm3Focus(customExec, binary);
	return { cwd, file, temp, engine,
		focus: (kind = "list", heading?: string) => engine.focusTool(cwd).execute({ path: "docs/deep/handbook.md", kind, ...(heading === undefined ? {} : { heading }) }),
		tool: (name: string) => { const tool = engine.tools().find(t => t.name === name); assert(tool); return tool; },
		rules: (path: string, text: string) => writeFile(join(cwd, path), `# Rules\n\n${text}`, { flag: "wx" }),
		changeRules: async (path: string) => {
			const result = await exec(binary, ["section-append", join(cwd, path), "--section", "Rules", "--text", "New applicable requirement.", "--json"]);
			assert.equal(result.code, 0, result.stdout + result.stderr);
		},
	};
}

test("focus returns exact root-to-leaf instruction bytes, excludes siblings and never walks above cwd", async t => {
	const h = await fixture(t);
	await h.rules("AGENTS.md", "Preserve unrelated bytes.\r\n");
	await h.rules("docs/AGENTS.md", "Read the domain checklist.\n");
	await h.rules("docs/deep/AGENTS.md", "\uFEFFKeep the literal café spelling.\n");
	await h.rules("sibling/AGENTS.md", "Unrelated sibling instructions.\n");
	await writeFile(join(h.temp, "AGENTS.md"), "Instructions above cwd remain host-owned.\n", { flag: "wx" });
	const before = await readFile(h.file);
	const result = await h.focus("list", "Tasks");
	const instructions = result.instructions as Instruction[];
	assert.deepEqual(instructions.map(i => i.path), ["AGENTS.md", "docs/AGENTS.md", "docs/deep/AGENTS.md"]);
	for (const entry of instructions) {
		const bytes = await readFile(join(h.cwd, entry.path));
		assert.equal(entry.text, bytes.toString("utf8"));
		assert.equal(entry.hash, createHash("sha256").update(bytes).digest("hex"));
	}
	assert.deepEqual(await readFile(h.file), before);
	const write = await h.tool("focus_list_check").execute({ match: "notify on-call", checked: true });
	assert.match(String(write.description), /Applied:.*required project follow-ups/);
	assert(!String(write.description).includes("Preserve unrelated bytes"));
	assert.equal((await readFile(h.file)).toString(), before.toString().replace("- [ ] notify on-call", "- [x] notify on-call"));
});

test("pending selection carries the instruction scope and refuses changed instructions", async t => {
	const h = await fixture(t); await h.rules("docs/AGENTS.md", "Load before editing.\n");
	const before = await readFile(h.file);
	const choices = await h.focus();
	assert.equal((choices.instructions as Instruction[])[0].path, "docs/AGENTS.md");
	const candidate = (choices.candidates as Array<{ id: string }>)[0].id;
	await h.changeRules("docs/AGENTS.md");
	await assert.rejects(() => h.tool("focus_select").execute({ candidate }), /instructions changed.*md_focus/);
	assert(!h.engine.focused); assert(!h.engine.awaitingSelection);
	assert.deepEqual(await readFile(h.file), before);
});

test("changed, added and removed instruction files invalidate writes even when target bytes match", async t => {
	for (const change of ["changed", "added", "removed"] as const) {
		const h = await fixture(t);
		await h.rules("AGENTS.md", "Preserve unrelated bytes.\n");
		if (change === "removed") await h.rules("docs/AGENTS.md", "Domain requirement.\n");
		const before = await readFile(h.file);
		await h.focus("list", "Tasks");
		if (change === "changed") await h.changeRules("AGENTS.md");
		else if (change === "added") await h.rules("docs/deep/AGENTS.md", "New nearest requirement.\n");
		else await unlink(join(h.cwd, "docs/AGENTS.md"));
		await assert.rejects(() => h.tool("focus_list_check").execute({ match: "notify on-call", checked: true }), /instructions changed.*no edit/);
		assert(!h.engine.focused);
		assert.deepEqual(await readFile(h.file), before);
		const refreshed = await h.focus("list", "Tasks");
		assert(Array.isArray(refreshed.instructions));
		await h.tool("focus_list_check").execute({ match: "notify on-call", checked: true });
		assert.equal((await readFile(h.file)).toString(), before.toString().replace("- [ ] notify on-call", "- [x] notify on-call"));
	}
});

test("a newly introduced first instruction file invalidates a focus that originally had none", async t => {
	const h = await fixture(t); const before = await readFile(h.file);
	const focused = await h.focus("list", "Tasks"); assert.deepEqual(focused.instructions, []);
	assert.deepEqual(focused.instruction_scope, [{ path: "AGENTS.md", hash: null }, { path: "docs/AGENTS.md", hash: null }, { path: "docs/deep/AGENTS.md", hash: null }]);
	await h.rules("docs/AGENTS.md", "New domain rule.\n");
	await assert.rejects(() => h.tool("focus_list_append").execute({ text: "Must not land" }), /instructions changed/);
	assert(!h.engine.focused); assert.deepEqual(await readFile(h.file), before);
});

test("instruction changes during inspection and focused reads are discarded", async t => {
	let change = false;
	let mutate!: () => Promise<void>;
	const h = await fixture(t, async (command, args, options) => {
		const result = await exec(command, args, options);
		if (change && ["lists", "rows"].includes(args[0])) { change = false; await mutate(); }
		return result;
	});
	await h.rules("docs/AGENTS.md", "Read before editing.\n");
	mutate = () => h.changeRules("docs/AGENTS.md");
	const before = await readFile(h.file); change = true;
	await assert.rejects(() => h.focus(), /instructions changed/); assert(!h.engine.awaitingSelection);
	await h.focus("table", "Hosts"); change = true;
	await assert.rejects(() => h.tool("focus_table_rows").execute({}), /instructions changed/); assert(!h.engine.focused);
	assert.deepEqual(await readFile(h.file), before);
});

test("unsafe or incomplete instruction sources refuse before the first Incise call", async t => {
	for (const invalid of ["symlink", "directory", "oversize", "combined-size", "utf8"] as const) {
		let calls = 0;
		const h = await fixture(t, async (...args) => { calls++; return exec(...args); });
		if (invalid === "symlink") await symlink(h.file, join(h.cwd, "docs/AGENTS.md"));
		else if (invalid === "directory") await mkdir(join(h.cwd, "docs/AGENTS.md"));
		else if (invalid === "oversize") await h.rules("docs/AGENTS.md", "x".repeat(32_769));
		else if (invalid === "combined-size") { await h.rules("AGENTS.md", "x".repeat(20_000)); await h.rules("docs/AGENTS.md", "y".repeat(20_000)); }
		else await writeFile(join(h.cwd, "docs/AGENTS.md"), Buffer.from([0xc3, 0x28]), { flag: "wx" });
		const before = await readFile(h.file);
		await assert.rejects(() => h.focus("list", "Tasks"), /regular file|exceed|UTF-8/);
		assert.equal(calls, 0); assert(!h.engine.focused);
		assert.deepEqual(await readFile(h.file), before);
	}
});

test("changing instruction readability to a symlink invalidates an existing binding", async t => {
	const h = await fixture(t); await h.rules("docs/AGENTS.md", "Load before editing.\n");
	const before = await readFile(h.file); await h.focus("list", "Tasks");
	await unlink(join(h.cwd, "docs/AGENTS.md")); await symlink(h.file, join(h.cwd, "docs/AGENTS.md"));
	await assert.rejects(() => h.tool("focus_list_check").execute({ match: "notify on-call", checked: true }), /instructions changed/);
	assert(!h.engine.focused); assert.deepEqual(await readFile(h.file), before);
});

test("all focused families load instructions while authorized edits to AGENTS itself remain possible", async t => {
	const h = await fixture(t); await h.rules("docs/AGENTS.md", "Project rules apply.\n");
	for (const [kind, heading] of [["list", "Tasks"], ["table", "Hosts"], ["section", "Runbook"], ["frontmatter", undefined]] as const) {
		const result = await h.focus(kind, heading);
		assert.equal((result.instructions as Instruction[])[0].text, "# Rules\n\nProject rules apply.\n");
	}
	await h.engine.focusTool(h.cwd).execute({ path: "docs/AGENTS.md", kind: "section", heading: "Rules" });
	const result = await h.tool("focus_section_append").execute({ text: "An authorized new convention." });
	assert.equal(result.changed, true); assert(!h.engine.focused);
	assert.match(await readFile(join(h.cwd, "docs/AGENTS.md"), "utf8"), /An authorized new convention\./);
});
