import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import test from "node:test";
import { bindLiteralRequest, parseLevelOutline, type LiteralReaders, type LiteralBinding } from "../extension/literal-binding.ts";
import { literalRequest } from "../extension/literal-requests.ts";
import { parseListSummary, listItems } from "../extension/minicpm-list.ts";

const root = resolve(import.meta.dirname, "../../..");
const binary = resolve(root, "target/debug/incise");
function read(command: string, path: string, args?: unknown) {
	return JSON.parse(execFileSync(binary, [command, path, ...(args ? ["--args", JSON.stringify(args)] : []), "--json"], { encoding: "utf8" }));
}
function readers(path: string): LiteralReaders {
	return {
		async outline() { const result = read("outline", path); const value = parseLevelOutline(result.text); return value ? { hash: result.hash, value } : undefined; },
		async lists() { const result = read("lists", path); return { hash: result.hash, value: parseListSummary(result.text) }; },
		async items(list) { const result = read("items", path, { list }); return { hash: result.hash, value: listItems(result, list) }; },
	};
}
function apply(path: string, binding: LiteralBinding, requireClean = true) {
	const result = JSON.parse(execFileSync(binary, [binding.operation, path, "--args", JSON.stringify(binding.arguments),
		"--if-match", binding.hash, "--json"], { encoding: "utf8" }));
	const checked = read("check", path);
	assert.equal(checked.hash, result.hash);
	if (requireClean) assert.equal(checked.status, "clean");
}

test("subtree promotion uses actual levels across skipped headings and requires a unique named descendant", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-subtree-level-"));
	try {
		const path = resolve(work, "note.md");
		const request = literalRequest('Move Validation up to heading level 4, moving its Witness subsection together with it.')!;
		for (const before of [
			'# Notebook\n\n## Research\n\n### Project\n\n#### Checks\n\n##### Validation\n\nKeep body.\n\n###### Witness\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n',
			'# Notebook\n\n##### Validation\n\nKeep body.\n\n###### Witness\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n',
		]) {
			writeFileSync(path, before);
			const binding = (await bindLiteralRequest(request, readers(path)))!;
			assert.equal(binding.operation, "section-set-level");
			assert.equal(binding.arguments.level, 4);
			assert.equal(binding.arguments.subtree, true);
			apply(path, binding, false);
			assert.equal(readFileSync(path, "utf8"), before.replace('##### Validation', '#### Validation').replace('###### Witness', '##### Witness'));
		}
		for (const document of [
			'# Notebook\n\n##### Validation\n\nMissing child.\n',
			'# Notebook\n\n##### Validation\n\n###### Witness\n\nFirst.\n\n###### Witness\n\nSecond.\n',
			'# Notebook\n\n### Validation\n\n#### Witness\n\nWould move down.\n',
			'# Notebook\n\n#### Validation\n\n##### Witness\n\nAlready level4.\n',
		]) {
			writeFileSync(path, document);
			assert.equal(await bindLiteralRequest(request, readers(path)), undefined, document);
		}
		assert.equal(parseLevelOutline('   Validation   (body)'), undefined);
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("leaf removal preserves core numbering, delimiters and surviving subtrees", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-literal-removal-"));
	try {
		const path = resolve(work, "note.md");
		const request = literalRequest('Delete Demo from Agenda while keeping the other ordered items in order.')!;
		for (const [before, after] of [
			['4) Welcome\n5) Demo\n6) Cleanup\n', '4) Welcome\n5) Cleanup\n'],
			['9. Welcome\n10. Demo\n11. Cleanup\n', '9. Welcome\n10. Cleanup\n'],
			['- Parent\n  4) Welcome\n  5) Demo\n  6) Cleanup\n', '- Parent\n  4) Welcome\n  5) Cleanup\n'],
			['4) Welcome\n   - Keep child\n5) Demo\n6) Cleanup\n', '4) Welcome\n   - Keep child\n5) Cleanup\n'],
			['- Welcome\n- Demo\n- Cleanup\n', '- Welcome\n- Cleanup\n'],
		]) {
			const prefix = '# Notebook\n\n## Agenda\n\n';
			writeFileSync(path, prefix + before);
			const binding = (await bindLiteralRequest(request, readers(path)))!;
			assert.equal(binding.operation, "list-remove-item");
			assert.deepEqual(binding.arguments, { list: { heading: "Notebook > Agenda", ordinal: 0 }, match: "Demo" });
			apply(path, binding);
			assert.equal(readFileSync(path, "utf8"), prefix + after);
		}
		for (const list of ['4) Welcome\n5) Cleanup\n', '4) Demo\n5) Demo\n6) Cleanup\n',
			'4) Demo\n   - Keep descendant\n5) Cleanup\n']) {
			writeFileSync(path, '# Notebook\n\n## Agenda\n\n' + list);
			assert.equal(await bindLiteralRequest(request, readers(path)), undefined, list);
		}
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("two-anchor list insertion preserves numbering, delimiters and sibling subtrees", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-two-anchor-"));
	try {
		const path = resolve(work, "note.md");
		const request = literalRequest('In Agenda, place "Questions" after Demo and before Cleanup.')!;
		for (const [before, after] of [
			['4) Welcome\n5) Demo\n6) Cleanup\n', '4) Welcome\n5) Demo\n6) Questions\n7) Cleanup\n'],
			['4) Welcome\n5) Demo\n   - Child\n6) Cleanup\n', '4) Welcome\n5) Demo\n   - Child\n6) Questions\n7) Cleanup\n'],
			['- Parent\n  4) Welcome\n  5) Demo\n  6) Cleanup\n', '- Parent\n  4) Welcome\n  5) Demo\n  6) Questions\n  7) Cleanup\n'],
			['- Welcome\n- Demo\n- Cleanup\n', '- Welcome\n- Demo\n- Questions\n- Cleanup\n'],
		]) {
			const prefix = '# Notebook\n\n## Agenda\n\n';
			writeFileSync(path, prefix + before);
			const binding = (await bindLiteralRequest(request, readers(path)))!;
			assert.equal(binding.operation, "list-add-item");
			assert.deepEqual(binding.arguments, { list: { heading: "Notebook > Agenda", ordinal: 0 }, text: "Questions", after: "Demo" });
			apply(path, binding);
			assert.equal(readFileSync(path, "utf8"), prefix + after);
		}
		for (const list of ['4) Demo\n5) Other\n6) Cleanup\n', '4) Cleanup\n5) Demo\n',
			'4) Demo\n5) Cleanup\n6) Cleanup\n', '4) Demo\n5) Questions\n6) Cleanup\n',
			'4) Demo\n   - Cleanup\n5) End\n']) {
			writeFileSync(path, '# Notebook\n\n## Agenda\n\n' + list);
			assert.equal(await bindLiteralRequest(request, readers(path)), undefined, list);
		}
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("a grounded checkbox binding changes its state without moving the nested item", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-literal-checkbox-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "corpus/lists/tasks.md"), path);
		const before = readFileSync(path, "utf8");
		const request = literalRequest('Mark "child pending" as done in Nested. Preserve the nesting.')!;
		const binding = (await bindLiteralRequest(request, readers(path)))!;
		assert.equal(binding.operation, "list-set-checked");
		apply(path, binding);
		assert.equal(readFileSync(path, "utf8"), before.replace("[ ] child pending", "[x] child pending"));
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("unquoted state changes use the actual nested task and an explicit false boolean", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-literal-uncheck-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "corpus/lists/tasks.md"), path);
		const before = readFileSync(path, "utf8");
		const request = literalRequest('Change child done back to unchecked in Nested, keeping every task in its current position.')!;
		const binding = (await bindLiteralRequest(request, readers(path)))!;
		assert.equal(binding.operation, "list-set-checked");
		assert.deepEqual(binding.arguments, { list: { heading: "Task lists > Nested", ordinal: 0 }, match: "child done", checked: false });
		apply(path, binding);
		assert.equal(readFileSync(path, "utf8"), before.replace("[x] child done", "[ ] child done"));
		assert.equal(await bindLiteralRequest(request, readers(path)), undefined, "already-correct state declines a redundant mutation");
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("leaf removal preserves the parent checkbox, sibling subtree and every other byte", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-literal-remove-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "corpus/lists/tasks.md"), path);
		const before = readFileSync(path, "utf8");
		const request = literalRequest('Drop the child done task only. Preserve the rest of Nested.')!;
		const binding = (await bindLiteralRequest(request, readers(path)))!;
		assert.equal(binding.operation, "list-remove-item");
		assert.deepEqual(binding.arguments, { list: { heading: "Task lists > Nested", ordinal: 0 }, match: "child done" });
		apply(path, binding);
		assert.equal(readFileSync(path, "utf8"), before.replace("  - [x] child done\n", ""));
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("task removal declines parents, plain items, missing targets, ambiguity and mixed snapshots", async () => {
	const actual = readers(resolve(root, "corpus/lists/tasks.md"));
	for (const prompt of ['Drop parent task task only. Preserve the rest of Nested.',
		'Drop child pending task only. Preserve the rest of Nested.',
		'Drop not a task, just an item task only. Preserve the rest of "Mixed with plain items".',
		'Drop missing task only. Preserve the rest of Nested.']) {
		const request = literalRequest(prompt);
		assert.equal(request ? await bindLiteralRequest(request, actual) : undefined, undefined, prompt);
	}
	const request = literalRequest('Drop child done task only. Preserve the rest of Nested.')!;
	assert.equal(await bindLiteralRequest(request, { ...actual, async lists() {
		const packet = (await actual.lists())!; return { ...packet, value: [...packet.value, ...packet.value] };
	} }), undefined);
	assert.equal(await bindLiteralRequest(request, { ...actual, async items(list) {
		const packet = (await actual.items(list))!; return { ...packet, value: [...packet.value, ...packet.value] };
	} }), undefined);
	assert.equal(await bindLiteralRequest(request, { ...actual, async items(list) {
		const packet = (await actual.items(list))!; return { ...packet, hash: "0".repeat(64) };
	} }), undefined);
});

test("actual ambiguous headings and multiple lists do not produce a binding", async () => {
	assert.equal(await bindLiteralRequest({ kind: "append", section: "Notes", text: "New." },
		readers(resolve(root, "corpus/sections/duplicate-siblings.md"))), undefined);
	assert.equal(await bindLiteralRequest({ kind: "add-item", list: "Loose vs tight", text: "New", after: "tight one" },
		readers(resolve(root, "corpus/lists/nested-mixed.md"))), undefined);
});

test("a reader hash mismatch and a later external change both prevent mutation", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-literal-stale-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "corpus/lists/tasks.md"), path);
		const actual = readers(path);
		const request = literalRequest('Mark "child pending" done in Nested.')!;
		assert.equal(await bindLiteralRequest(request, { ...actual, async items(list) {
			const result = (await actual.items(list))!; return { ...result, hash: "0".repeat(64) };
		} }), undefined);
		const binding = (await bindLiteralRequest(request, actual))!;
		const changed = JSON.parse(execFileSync(binary, ["frontmatter-set", path, "--args", '{"key":"external","value":true}',
			"--if-match", binding.hash, "--json"], { encoding: "utf8" }));
		assert.equal(read("check", path).hash, changed.hash);
		const external = readFileSync(path, "utf8");
		const stale = spawnSync(binary, [binding.operation, path, "--args", JSON.stringify(binding.arguments),
			"--if-match", binding.hash, "--json"], { encoding: "utf8" });
		assert.equal(stale.status, 3);
		assert.equal(readFileSync(path, "utf8"), external);
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("direct-child predicate rejects descendants, other parents and ambiguous parent paths", async () => {
	const request = { kind: "append" as const, section: "Guide", requiredChild: "Notes", text: "Approved." };
	const hash = "a".repeat(64);
	const bind = (paths: string[]) => bindLiteralRequest(request, {
		async outline() { return { hash, value: paths.map(path => ({ path })) }; },
		async lists() { throw new Error("not a list request"); }, async items() { throw new Error("not a list request"); },
	});
	assert.equal((await bind(["Notebook > Guide", "Notebook > Guide > Notes"]))?.target, "Notebook > Guide");
	for (const paths of [["Notebook > Guide", "Notebook > Other > Notes"],
		["Notebook > Guide", "Notebook > Guide > Nested > Notes"],
		["Notebook > Guide", "Other > Guide", "Notebook > Guide > Notes"], ["Notebook > Other > Notes"]]) {
		assert.equal(await bind(paths), undefined);
	}
});
