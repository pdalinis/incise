import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { chmod, copyFile, mkdir, mkdtemp, readFile, realpath, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { promisify } from "node:util";
import { fileURLToPath } from "node:url";
import { fileGlob, markWikiCopy, RUNTIME_MARKER, WikiBoundary, wikiDate } from "./wiki_boundary.ts";
import type { Exec } from "../plugins/pi/extension/runner.ts";

const execute = promisify(execFile), root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const binary = join(root, "target/debug/incise");
const exec: Exec = async (command, args) => {
	try { return { ...await execute(command, args), code: 0, killed: false }; }
	catch (e: any) { return { stdout: e.stdout ?? "", stderr: e.stderr ?? "", code: e.code ?? 1, killed: false }; }
};
async function setup(mark = true) {
	const work = await realpath(await mkdtemp(join(tmpdir(), "incise-wiki-boundary-"))), cwd = join(work, "wiki"); await mkdir(cwd, { mode: 0o700 });
	await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/cedar-operations.md"), join(cwd, "note.md"));
	await copyFile(join(root, "AGENTS.md"), join(work, "outside.md"));
	if (mark) await markWikiCopy(cwd);
	return { work, cwd, boundary: mark ? await WikiBoundary.open(cwd, binary) : undefined };
}

test("only an owner-marked temporary copy can open", async () => {
	const h = await setup(false); await assert.rejects(() => WikiBoundary.open(h.cwd, binary));
	await assert.rejects(() => WikiBoundary.open(root, binary), /temporary copied runtime/);
	await markWikiCopy(h.cwd); assert(await WikiBoundary.open(h.cwd, binary));
	await chmod(join(h.work, RUNTIME_MARKER), 0o644);
	await assert.rejects(() => WikiBoundary.open(h.cwd, binary), /owner-only/);
});

test("reads and edits cannot escape, traverse symlinks, access hidden data or use non-Markdown files", async () => {
	const h = await setup(), b = h.boundary!; const outside = await readFile(join(h.work, "outside.md"));
	await symlink(join(h.work, "outside.md"), join(h.cwd, "link.md"));
	await symlink(h.work, join(h.cwd, "alias"));
	for (const name of ["../outside.md", join(h.work, "outside.md"), "link.md", "alias/outside.md", ".private.md", "anything.json", "bad\nname.md"]) {
		await assert.rejects(() => b.read(name)); await assert.rejects(() => b.readForEdit(name)); await assert.rejects(() => b.editWrite(name, "refused"));
	}
	assert.deepEqual(await readFile(join(h.work, "outside.md")), outside);
	assert(b.audit.filter(a => !a.allowed).length >= 21);
});

test("new files stay inside the copy and existing-file rewrites refuse", async () => {
	const h = await setup(), b = h.boundary!, original = await b.read("note.md");
	await b.directory(join(h.cwd, "new")); await b.create("new/draft.md", "# Draft\n");
	assert.equal((await b.read("new/draft.md")).toString(), "# Draft\n");
	await assert.rejects(() => b.create("note.md", "# Wrong\n"), /new wiki files only/);
	await assert.rejects(() => b.directory("../escape")); await assert.rejects(() => b.create("../outside.md", "refused"));
	assert.deepEqual(await b.read("note.md"), original); assert.equal(b.checks.length, 1);
});

test("native prose edits commit atomically and stale buffers cannot overwrite concurrent changes", async () => {
	const h = await setup(), b = h.boundary!, before = await b.readForEdit("note.md");
	const changed = before.toString().replace("queue age", "queue depth"); await b.editWrite("note.md", changed);
	assert.equal((await b.read("note.md")).toString(), changed); assert.equal(b.checks.length, 1);
	await b.readForEdit("note.md");
	const result = await exec(binary, ["section-append", join(h.cwd, "note.md"), "--args", JSON.stringify({ section: "Runbook", text: "Concurrent note." }), "--json"]);
	assert.equal(result.code, 0); await exec(binary, ["check", join(h.cwd, "note.md"), "--json"]);
	const concurrent = await b.read("note.md");
	await assert.rejects(() => b.editWrite("note.md", changed), /changed during native edit/);
	assert.deepEqual(await b.read("note.md"), concurrent);
	assert(!(Object.keys(await b.hashes())).some(n => n.startsWith(".incise-native-")));
});

test("Incise execution confines every file argument and cannot launch a shell or read args files", async () => {
	const h = await setup(), b = h.boundary!; let calls = 0;
	const confined = b.confineExec(async () => { calls++; return { stdout: '{}', stderr: '', code: 0, killed: false }; });
	const bad: Array<[string, string[]]> = [
		[process.execPath, ["-e", "process.exit()"]], [binary, ["rows", join(h.work, "outside.md"), "--json"]],
		[binary, ["rows", "note.md", "--args-file", join(h.work, "outside.md")]],
		[binary, ["rows", "note.md", "--args", JSON.stringify({ path: "../outside.md" })]],
		[binary, ["rows", "note.md", "--args", JSON.stringify({ file: "../outside.md" })]],
		[binary, ["rows", "note.md", "--args", '[]']], [binary, ["schema", "--output", "outside"]],
	];
	for (const [command, args] of bad) await assert.rejects(() => confined(command, args));
	assert.equal(calls, 0); await confined(binary, ["--version"]); assert.equal(calls, 1);
});

test("valid semantic writes pass guarded argv and checker observation never rewrites data", async () => {
	const h = await setup(), b = h.boundary!, confined = b.confineExec(exec);
	const text = 'literal $(touch outside) & `printf danger`';
	const result = await confined(binary, ["list-add-item", join(h.cwd, "note.md"), "--args", JSON.stringify({ list: "Tasks", text }), "--json"]);
	assert.equal(result.code, 0, result.stdout); assert((await b.read("note.md")).toString().includes(text)); assert.equal(b.checks.length, 1);
	const before = await b.read("note.md"); await confined(binary, ["check", join(h.cwd, "note.md"), "--json"]);
	assert.deepEqual(await b.read("note.md"), before);
});

test("file globs and literal content alternatives are distinct and bounded", async () => {
	const h = await setup(), b = h.boundary!;
	assert(fileGlob("**/note?.md").test("note1.md")); assert(fileGlob("**/note?.md").test("sub/note1.md"));
	assert(fileGlob("*[x].md").test("thing[x].md")); assert(!fileGlob("*[x].md").test("thingx.md"));
	assert.deepEqual((await b.search({ target: "files", pattern: "*note*" })).matches, ["note.md"]);
	assert.equal((await b.search({ target: "files", pattern: "note|outside" })).total_matches, 0);
	const result = await b.search({ target: "content", pattern: "notify on-call|validate backup", limit: 1 });
	assert.equal(result.total_matches, 2); assert.equal(result.matches.length, 1); assert(result.truncated);
	assert.equal((await b.search({ target: "content", pattern: "notify.*on" })).total_matches, 0);
	await assert.rejects(() => b.search({ target: "content", pattern: "a||b" }));
});

test("whole-tree checkpoints include unexpected hidden/non-Markdown files and refuse symlinks", async () => {
	const h = await setup(), b = h.boundary!; await writeFile(join(h.cwd, ".unexpected.bin"), Buffer.from([0, 255]));
	assert(Object.hasOwn(await b.hashes(), ".unexpected.bin")); assert.deepEqual(await b.inventory(), ["note.md"]);
	await symlink(join(h.work, "outside.md"), join(h.cwd, "link.md"));
	await assert.rejects(() => b.hashes(), /symlink/); await assert.rejects(() => b.inventory(), /symlink/);
});

test("content search scopes to one safe file and marks shortened matching text", async () => {
	const h = await setup(), b = h.boundary!, before = await b.read("note.md");
	await b.create("other.md", "# Other\n\nnotify on-call " + "x".repeat(450) + "\n");
	const scoped = await b.search({ target: "content", path: "note.md", pattern: "notify on-call" });
	assert.equal(scoped.path, "note.md"); assert.equal(scoped.total_matches, 1);
	assert(scoped.matches.every((match: any) => match.path === "note.md"));
	assert.equal((await b.search({ target: "content", pattern: "notify on-call" })).total_matches, 2);
	const long = await b.search({ target: "content", path: "other.md", pattern: "notify" });
	assert.equal((long.matches[0] as any).text_truncated, true);
	assert.equal((long.matches[0] as any).text.length, 400);
	assert.equal(long.truncated, false); // No omitted matches; the individual line is shortened.
	await symlink(join(h.work, "outside.md"), join(h.cwd, "link.md"));
	for (const path of ["../outside.md", "link.md", "missing.md", ".hidden.md", "no.json"])
		await assert.rejects(() => b.search({ target: "content", path, pattern: "notify" }));
	await assert.rejects(() => b.search({ target: "files", path: "note.md", pattern: "note" }));
	assert.deepEqual(await b.read("note.md"), before);
});

test("date uses a fixed local command and returns a concrete calendar date", async () => {
	assert.match(await wikiDate(), /^\d{4}-\d{2}-\d{2} \S+$/);
});
