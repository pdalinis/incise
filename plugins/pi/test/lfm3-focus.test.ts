import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { copyFile, mkdtemp, readFile, symlink } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { promisify } from "node:util";
import { Lfm3Focus, validateLfm3ListText, type FocusTool } from "../extension/lfm3-focus.ts";
import type { Exec } from "../extension/runner.ts";

const execFileAsync = promisify(execFile);
const root = resolve(process.cwd(), "../..");
const binary = join(root, "target/debug/incise");
const exec: Exec = async (command, args) => {
	try { return { ...await execFileAsync(command, args), code: 0, killed: false }; }
	catch (error: any) { return { stdout: error.stdout ?? "", stderr: error.stderr ?? "", code: error.code ?? 1, killed: false }; }
};
async function host(customExec: Exec = exec) {
	const cwd = await mkdtemp(join(tmpdir(), "incise-lfm3-focus-"));
	for (const [from, to] of [["cedar-operations.md", "handbook.md"], ["atlas-registry.md", "registry.md"], ["fern-releases.md", "releases.md"]]) {
		await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1", from), join(cwd, to));
	}
	const engine = new Lfm3Focus(customExec, binary);
	return { cwd, engine, focus: (path: string, kind: string, heading?: string) => engine.focusTool(cwd).execute({ path, kind, ...(heading === undefined ? {} : { heading }) }),
		tool: (name: string): FocusTool => {
			const tool = engine.tools().find(t => t.name === `focus_${name}`);
			assert(tool, `missing focused tool ${name}`); return tool;
		}, bytes: (path: string) => readFile(join(cwd, path)),
		cli: async (operation: string, path: string, args: unknown) => {
			const r = await exec(binary, [operation, join(cwd, path), "--args", JSON.stringify(args), "--json"]);
			assert.equal(r.code, 0, r.stdout + r.stderr); return JSON.parse(r.stdout);
		},
	};
}

test("ambiguous focus requires one inspected candidate before offering edits", async () => {
	const h = await host(); const before = await h.bytes("handbook.md");
	assert.deepEqual(h.engine.tools(), []);
	const choices = await h.focus("handbook.md", "list");
	assert.match(String(choices.text), /No target selected.*focus_select/);
	assert.match(String(choices.text), /task checkboxes/);
	assert(!h.engine.focused);
	assert.deepEqual(h.engine.tools().map(t => t.name), ["focus_select"]);
	const candidates = choices.candidates as Array<{ id: string; heading: string }>;
	const select = h.tool("select");
	assert.deepEqual(select.parameters.required, ["candidate"]);
	assert.deepEqual(select.parameters.properties.candidate.enum, candidates.map(c => c.id));
	await assert.rejects(() => h.focus("handbook.md", "list"), /choice is pending/);
	await assert.rejects(() => select.execute({}), /Missing/);
	await assert.rejects(() => select.execute({ candidate: "invented" }), /Invalid/);
	assert.deepEqual(await h.bytes("handbook.md"), before);
	const result = await select.execute({ candidate: candidates.find(c => c.heading.endsWith(" > Tasks"))!.id });
	assert.match(String(result.text), /Selected list.*focus_list_check/);
	assert.match(String(result.text), /notify on-call/);
	assert(!h.engine.awaitingSelection);
	assert(h.tool("list_check").parameters.additionalProperties === false);
	assert.equal(h.tool("list_check").parameters.properties.path, undefined);
	assert.equal(h.tool("list_check").parameters.properties.list, undefined);
	assert.deepEqual(await h.bytes("handbook.md"), before);
});

test("pending choices bind source bytes, project and request rather than ordinal alone", async () => {
	const h = await host();
	const choices = await h.focus("handbook.md", "list");
	const candidate = (choices.candidates as Array<{ id: string }>)[0].id;
	const old = h.tool("select");
	await h.cli("section-append", "handbook.md", { section: "Runbook", text: "External change." });
	const external = await h.bytes("handbook.md");
	await assert.rejects(() => old.execute({ candidate }), /Source changed/);
	assert(!h.engine.focused); assert(!h.engine.awaitingSelection);
	assert.deepEqual(await h.bytes("handbook.md"), external);
	const next = await h.focus("handbook.md", "list");
	await assert.rejects(() => old.execute({ candidate }), /No current target choice/);
	await assert.rejects(() => h.tool("select").execute({ candidate }), /Invalid/);
	const nextCandidate = (next.candidates as Array<{ id: string }>)[0].id;
	await assert.rejects(() => h.engine.selectionTool(root).execute({ candidate: nextCandidate }), /Project changed/);
	assert(!h.engine.awaitingSelection);
	await h.focus("handbook.md", "list");
	const requestTool = h.tool("select"); h.engine.reset();
	await assert.rejects(() => requestTool.execute({ candidate: nextCandidate }), /No current target choice/);
	assert.deepEqual(h.engine.tools(), []);
});

test("candidate selection distinguishes repeated tables and never guesses a missing heading", async () => {
	const h = await host(); const before = await h.bytes("handbook.md");
	await assert.rejects(() => h.focus("handbook.md", "list", "Invented"), /does not identify/);
	assert(!h.engine.awaitingSelection);
	const choices = await h.focus("handbook.md", "table", "Environments");
	const candidates = choices.candidates as Array<{ id: string; heading: string; ordinal: number }>;
	assert.equal(candidates.length, 3);
	assert(candidates.every(c => c.heading.endsWith(" > Environments")));
	await h.tool("select").execute({ candidate: candidates.find(c => c.ordinal === 1)!.id });
	const rows = await h.tool("table_rows").execute({});
	assert.match(JSON.stringify(rows.rows), /cedar-stage/);
	assert(!JSON.stringify(rows.rows).includes("cedar-prod"));
	assert.deepEqual(await h.bytes("handbook.md"), before);
});

test("list payload marker refusals preserve bytes and allow a corrected retry", async () => {
	const h = await host(); await h.focus("handbook.md", "list", "Tasks");
	const before = await h.bytes("handbook.md");
	for (const text of ["- [ ] Bring cable", "* Bring cable", "+ Bring cable", "1. Bring cable", "2) Bring cable", "[ ] Bring cable", "[X] Bring cable", "  - Bring cable", "-", "\n\t[x] Bring cable"]) {
		await assert.rejects(() => h.tool("list_append").execute({ text }), /content only.*No edit/);
		assert.deepEqual(await h.bytes("handbook.md"), before);
		assert(h.engine.focused);
	}
	await h.tool("list_append").execute({ text: "Bring cable", checked: false });
	assert.equal((await h.bytes("handbook.md")).toString(), before.toString().replace("\n## Install", "- [ ] Bring cable\n\n## Install"));
});

test("literal list-like content needs no silent stripping and remains expressible", async () => {
	for (const text of ["\\- literal", "\\[x] literal", "1\\. literal", "*emphasis*", "-5 degrees", "[x](link)", "2026 release", "ordinary text"]) assert.doesNotThrow(() => validateLfm3ListText(text));
	const h = await host(); await h.focus("handbook.md", "list", "Checklist");
	await h.tool("list_append").execute({ text: "\\- literal" });
	assert.match((await h.bytes("handbook.md")).toString(), /- \\- literal/);
});

test("one checkbox edit changes only its marker and consumes the selection", async () => {
	const h = await host(); const before = await h.bytes("handbook.md");
	await h.focus("handbook.md", "list", "Tasks"); const tool = h.tool("list_check");
	const result = await tool.execute({ match: "notify on-call", checked: true });
	assert.equal(result.changed, true); assert.match(String(result.description), /^Applied:/);
	assert.equal((await h.bytes("handbook.md")).toString(), before.toString().replace("- [ ] notify on-call", "- [x] notify on-call"));
	assert(!h.engine.focused);
	const after = await h.bytes("handbook.md");
	await assert.rejects(() => tool.execute({ match: "notify on-call", checked: false }), /no longer focused/);
	assert.deepEqual(await h.bytes("handbook.md"), after);
});

test("refocusing permits additional edits across files without reusing an old tool binding", async () => {
	const h = await host(); await h.focus("handbook.md", "list", "Tasks"); const old = h.tool("list_append");
	await old.execute({ text: "Bring a spare cable.", checked: false });
	const handbook = await h.bytes("handbook.md");
	await h.focus("registry.md", "frontmatter");
	await assert.rejects(() => old.execute({ text: "Wrong file" }), /no longer focused/);
	await h.tool("frontmatter_string").execute({ key: "maintainer", value: "Rowan" });
	assert.match((await h.bytes("registry.md")).toString(), /maintainer: Rowan/);
	assert.deepEqual(await h.bytes("handbook.md"), handbook);
	await h.focus("handbook.md", "list", "Tasks");
	await h.tool("list_check").execute({ match: "Bring a spare cable.", checked: true });
	assert.match((await h.bytes("handbook.md")).toString(), /\[x\] Bring a spare cable\./);
});

test("ambiguous item matches retain the exact core refusal and change no bytes", async () => {
	const h = await host();
	for (let i = 0; i < 2; i++) {
		await h.focus("handbook.md", "list", "Tasks"); await h.tool("list_append").execute({ text: "same item" });
	}
	await h.focus("handbook.md", "list", "Tasks"); const before = await h.bytes("handbook.md");
	const expected = await exec(binary, ["list-remove-item", join(h.cwd, "handbook.md"), "--args", JSON.stringify({ list: "Tasks", match: "same item" }), "--json"]);
	await assert.rejects(() => h.tool("list_remove").execute({ match: "same item" }), e => e instanceof Error && e.message === JSON.parse(expected.stdout).error);
	assert.deepEqual(await h.bytes("handbook.md"), before); assert(h.engine.focused);
});

test("path, hash and nested argument injection are refused independently of SDK validation", async () => {
	const h = await host(); await h.focus("handbook.md", "list", "Tasks"); const before = await h.bytes("handbook.md");
	for (const input of [{ text: "x", path: "registry.md" }, { text: "x", hash: "wrong" }, { text: { nested: "x" } }, { checked: true }, { text: "x", checked: "false" }]) {
		await assert.rejects(() => h.tool("list_append").execute(input), /argument|required|Invalid|Missing/);
	}
	assert.deepEqual(await h.bytes("handbook.md"), before);
});

test("project scope rejects traversal, hidden paths, non-Markdown and symlinks before CLI inspection", async () => {
	let calls = 0; const h = await host(async (...args) => { calls++; return exec(...args); });
	await symlink(join(h.cwd, "registry.md"), join(h.cwd, "link.md"));
	await symlink(h.cwd, join(h.cwd, "alias"));
	for (const path of ["../outside.md", "/tmp/outside.md", ".private.md", "registry.txt", "link.md", "alias/registry.md"]) {
		await assert.rejects(() => h.focus(path, "frontmatter"), /Focus|symlink/);
		assert(!h.engine.focused);
	}
	assert.equal(calls, 0);
});

test("external changes invalidate a selected write and are never overwritten", async () => {
	const h = await host(); await h.focus("handbook.md", "list", "Tasks"); const old = h.tool("list_append");
	await h.cli("section-append", "handbook.md", { section: "Runbook", text: "External concurrent note." });
	const changed = await h.bytes("handbook.md");
	await assert.rejects(() => old.execute({ text: "Must not land" }), /Source changed/);
	assert(!h.engine.focused); assert.deepEqual(await h.bytes("handbook.md"), changed);
	await h.focus("handbook.md", "list", "Tasks"); await h.tool("list_append").execute({ text: "After fresh inspection" });
});

test("simultaneous writes permit one mutation and reject the competing call", async () => {
	const h = await host(); await h.focus("handbook.md", "list", "Tasks"); const tool = h.tool("list_append");
	const results = await Promise.allSettled([tool.execute({ text: "Only once" }), tool.execute({ text: "Only once" })]);
	assert.equal(results.filter(r => r.status === "fulfilled").length, 1);
	assert.equal((await h.bytes("handbook.md")).toString().match(/Only once/g)?.length, 1);
});

test("table reads retain all exact cells, counts and multiple matches", async () => {
	const h = await host(); const before = await h.bytes("registry.md");
	const inspection = await h.focus("registry.md", "table", "Packages");
	assert.equal(inspection.rows, undefined); assert(!String(inspection.text).includes("7.2.0"));
	for (const [value, count] of [["low", 2], ["missing", 0]] as const) {
		const result = await h.tool("table_rows").execute({ column: "Priority", value });
		assert.equal((result.rows as any).matched, count); assert.equal((result.rows as any).total, 5);
	}
	await assert.rejects(() => h.tool("table_rows").execute({ column: "Priority" }), /both fields/);
	await assert.rejects(() => h.tool("table_rows").execute({ column: "Priority", value: "low", column2: "Priority", value2: "high" }), /Repeated filter/);
	assert.deepEqual(await h.bytes("registry.md"), before);
	await h.focus("registry.md", "table", "Hazardous cells");
	const result = await h.tool("table_rows").execute({ column: "Case", value: "escaped channel" });
	assert.equal((result.rows as any).rows[0][1], "east \\| west");
});

test("cell updates preserve the rest of the table and source, refusing nonunique selectors", async () => {
	const h = await host(); await h.focus("registry.md", "table", "Packages");
	const schema = h.tool("table_update").parameters;
	assert.deepEqual(Object.keys(schema.properties).slice(0, schema.required.length), schema.required);
	const before = await h.bytes("registry.md");
	await assert.rejects(() => h.tool("table_update").execute({ match_column: "Priority", match_value: "low", column: "Owner", value: "Rowan" }), /2|multiple|ambiguous/i);
	assert.deepEqual(await h.bytes("registry.md"), before);
	await h.focus("registry.md", "table", "Components");
	await h.tool("table_update").execute({ match_column: "Component", match_value: "spruce-cache", column: "Owner", value: "Rowan" });
	const after = (await h.bytes("registry.md")).toString();
	assert.match(after, /spruce-cache\s*\| paused\s*\| Rowan/);
	assert.equal(after.slice(after.indexOf("## Packages")), before.toString().slice(before.toString().indexOf("## Packages")));
});

test("row addition requires every cell and row deletion consumes focus", async () => {
	const h = await host(); await h.focus("registry.md", "table", "Components");
	const before = await h.bytes("registry.md");
	await assert.rejects(() => h.tool("table_add").execute({ cell1: "willow" }), /Missing/);
	assert.deepEqual(await h.bytes("registry.md"), before);
	await h.tool("table_add").execute({ cell1: "willow", cell2: "active", cell3: "Rowan" });
	await h.focus("registry.md", "table", "Components");
	await h.tool("table_delete").execute({ match_column: "Component", match_value: "willow" });
	assert(!h.engine.focused); assert.deepEqual(await h.bytes("registry.md"), before);
});

test("typed frontmatter writes preserve booleans and refuse a forged type", async () => {
	const h = await host(); const before = await h.bytes("registry.md"); await h.focus("registry.md", "frontmatter");
	await assert.rejects(() => h.tool("frontmatter_boolean").execute({ key: "draft", value: "true" }), /Invalid/);
	assert.deepEqual(await h.bytes("registry.md"), before);
	await h.tool("frontmatter_boolean").execute({ key: "draft", value: true });
	assert.equal((await h.bytes("registry.md")).toString(), before.toString().replace("draft: false", "draft: true"));
});

test("section replacement/deletion require explicit confirmation and preserve descendants", async () => {
	const h = await host(); const before = await h.bytes("handbook.md");
	await h.focus("handbook.md", "section", "Runbook");
	await assert.rejects(() => h.tool("section_replace").execute({ text: "New runbook", confirm: false }), /Invalid/);
	await assert.rejects(() => h.tool("section_delete").execute({}), /Missing/);
	assert.deepEqual(await h.bytes("handbook.md"), before);
	await h.tool("section_insert").execute({ heading: "Child", position: "last-child", text: "Keep this child." });
	await h.focus("handbook.md", "section", "Runbook");
	await h.tool("section_replace").execute({ text: "New runbook", confirm: true });
	const after = (await h.bytes("handbook.md")).toString();
	assert.match(after, /New runbook/); assert.match(after, /### Child\n\nKeep this child\./);
	await h.focus("handbook.md", "section", "Runbook"); await h.tool("section_delete").execute({ confirm: true });
	const removed = (await h.bytes("handbook.md")).toString();
	assert(!removed.includes("Keep this child.")); assert(removed.includes("## Environments"));
});

test("reset invalidates a queued target from an earlier request", async () => {
	const h = await host(); await h.focus("registry.md", "frontmatter"); const tool = h.tool("frontmatter_string");
	h.engine.reset(); const before = await h.bytes("registry.md");
	await assert.rejects(() => tool.execute({ key: "maintainer", value: "Must not land" }), /no longer focused/);
	assert.deepEqual(await h.bytes("registry.md"), before);
});

test("invalid refocus input discards the previous file binding", async () => {
	const h = await host(); const before = await h.bytes("handbook.md");
	for (const input of [{ path: "registry.md", kind: "unknown" }, { path: "../outside.md", kind: "frontmatter" }]) {
		await h.focus("handbook.md", "list", "Tasks"); const old = h.tool("list_check");
		await assert.rejects(h.engine.focusTool(h.cwd).execute(input));
		assert(!h.engine.focused);
		await assert.rejects(old.execute({ match: "notify on-call", checked: true }), /no longer focused/);
	}
	assert.deepEqual(await h.bytes("handbook.md"), before);
});

test("focused descriptions identify the exact file and structure across file changes", async () => {
	const h = await host(); await h.focus("handbook.md", "list", "Tasks");
	assert.match(h.tool("list_check").description, /Bound file: "handbook.md"/);
	assert.match(h.tool("list_check").description, /Cedar operations handbook > Tasks/);
	await h.focus("registry.md", "frontmatter");
	assert.match(h.tool("frontmatter_string").description, /Bound file: "registry.md"; YAML frontmatter/);
	assert(!h.tool("frontmatter_string").description.includes("handbook.md"));
});

test("a rejected concurrent refocus does not reset an in-flight write", async () => {
	let release!: () => void; let reached!: () => void;
	const waiting = new Promise<void>(resolve => { release = resolve; });
	const entered = new Promise<void>(resolve => { reached = resolve; });
	const h = await host(async (command, args, options) => {
		if (args[0] === "list-add-item") { reached(); await waiting; }
		return exec(command, args, options);
	});
	await h.focus("handbook.md", "list", "Tasks");
	const writing = h.tool("list_append").execute({ text: "Finish in-flight write" });
	await entered;
	assert.equal(h.engine.resetIfIdle(), false);
	await assert.rejects(h.focus("registry.md", "frontmatter"), /already running/);
	release(); await writing;
	assert.match((await h.bytes("handbook.md")).toString(), /Finish in-flight write/);
	assert(!h.engine.focused);
});

test("CRLF checkbox bytes and loose-list spacing survive focused edits", async () => {
	const h = await host();
	await copyFile(join(root, "bench/synthetic/list-crlf.md"), join(h.cwd, "crlf.md"));
	await copyFile(join(root, "bench/synthetic/list-loose.md"), join(h.cwd, "loose.md"));
	const before = await h.bytes("crlf.md");
	await h.focus("crlf.md", "list", "Tasks"); await h.tool("list_check").execute({ match: "open", checked: true });
	assert.deepEqual(await h.bytes("crlf.md"), Buffer.from(before.toString().replace("- [ ] open", "- [x] open")));
	await h.focus("loose.md", "list", "Bullet loose"); await h.tool("list_append").execute({ text: "fourth" });
	const loose = (await h.bytes("loose.md")).toString();
	assert.match(loose, /- third\n\n- fourth/); assert(loose.includes("1. alpha\n\n   - alpha child\n\n2. beta"));
});

test("exact full headings outrank suffix matches, while duplicate columns refuse", async () => {
	const h = await host();
	await copyFile(join(root, "bench/synthetic/section-repeats.md"), join(h.cwd, "sections.md"));
	await copyFile(join(root, "bench/synthetic/duplicate-columns.md"), join(h.cwd, "duplicate.md"));
	await h.focus("sections.md", "section", "Notes"); await h.tool("section_rename").execute({ heading: "Root notes" });
	const text = (await h.bytes("sections.md")).toString();
	assert(text.startsWith("# Root notes\n")); assert(text.includes("## Notes\n")); assert(text.includes("### Notes\n"));
	const before = await h.bytes("duplicate.md");
	await assert.rejects(() => h.focus("duplicate.md", "table", "Repeated header"), /uniquely addressable/);
	assert(!h.engine.focused); assert.deepEqual(await h.bytes("duplicate.md"), before);
});

test("frontmatter containers retain the core repair refusal instead of becoming strings", async () => {
	const h = await host(); await copyFile(join(root, "bench/synthetic/front-flow.md"), join(h.cwd, "flow.md"));
	const before = await h.bytes("flow.md"); await h.focus("flow.md", "frontmatter");
	await assert.rejects(() => h.tool("frontmatter_string").execute({ key: "ingredient_tags", value: "wrong replacement" }),
		(error: any) => error.repair?.code === "would_replace_container");
	assert.deepEqual(await h.bytes("flow.md"), before);
});

test("the CLI hash guard catches changes after the host's pre-write check", async () => {
	let change = false; let target = "";
	const h = await host(async (command, args, options) => {
		if (change && args[0] === "list-add-item") {
			change = false; assert(args.includes("--if-match"));
			const result = await exec(binary, ["section-append", target, "--section", "Runbook", "--text", "External update at dispatch.", "--json"]);
			assert.equal(result.code, 0);
		}
		return exec(command, args, options);
	});
	target = join(h.cwd, "handbook.md"); await h.focus("handbook.md", "list", "Tasks"); change = true;
	await assert.rejects(() => h.tool("list_append").execute({ text: "Must not land" }), (error: any) => error.kind === "stale");
	const after = (await h.bytes("handbook.md")).toString();
	assert(after.includes("External update at dispatch.")); assert(!after.includes("Must not land")); assert(!h.engine.focused);
});

test("source changes during table inspection or reads discard the returned snapshot", async () => {
	let change = false; let target = "";
	const h = await host(async (command, args, options) => {
		const result = await exec(command, args, options);
		if (change && args[0] === "rows") {
			change = false;
			const mutation = await exec(binary, ["section-append", target, "--section", "Archive", "--text", "External change during read.", "--json"]);
			assert.equal(mutation.code, 0);
		}
		return result;
	});
	target = join(h.cwd, "registry.md"); change = true;
	await assert.rejects(() => h.focus("registry.md", "table", "Packages"), /Source changed/); assert(!h.engine.focused);
	await h.focus("registry.md", "table", "Packages"); change = true;
	await assert.rejects(() => h.tool("table_rows").execute({}), /Source changed/); assert(!h.engine.focused);
});
