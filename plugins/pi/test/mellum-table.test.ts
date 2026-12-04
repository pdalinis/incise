import assert from "node:assert/strict";
import test from "node:test";
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { literalCell, bindLiteralCell } from "../extension/mellum-table.ts";
import { parseTableSummary, type TableEntry } from "../extension/safe-routed.ts";

const root = resolve(import.meta.dirname, "../../..");
const binary = resolve(root, "target/debug/incise");
function cli(operation: string, file: string, args?: unknown, hash?: string) {
	return JSON.parse(execFileSync(binary, [operation, file, ...(args ? ["--args", JSON.stringify(args)] : []),
		...(hash ? ["--if-match", hash] : []), "--json"], { encoding: "utf8" }));
}

test("literal cell requests own the complete column, identity and source replacement", () => {
	assert.deepEqual(literalCell('In `office.md`: In the Supplies table, change the Progress for "Paper | toner" to "ordered". Keep its title and owner.'),
		{ table: "Supplies", column: "Progress", label: "Paper | toner", value: "ordered" });
	assert.equal(literalCell('In "Office > Supplies" table, set "Lead owner" for "Paper" to "Ari". Preserve all other cells.')?.column, "Lead owner");
	assert.equal(literalCell('In Supplies table, update Progress for "Paper" to "".')?.value, "");
	for (const prompt of ['Do not change Progress for "Paper" to "ordered" in Supplies.',
		'In Supplies table, change Progress for "Paper" to "ordered". Then delete Notes.',
		'In Supplies table, change Progress for "Paper" to "ordered". Keep Progress unchanged.',
		'In Supplies table, change Progress for "Paper" to "ordered". Keep title and also rename Notes.',
		'In Supplies table, change Progress for "Paper" to "new | cell".',
		'In Supplies table, change Progress for "Paper" to "new\\ncell".',
		'In Supplies table, change Progress for "Paper" to "ordered".\n\nSet draft to true.'])
		assert.equal(literalCell(prompt), undefined, prompt);
});

test("private row binding copies actual stored selectors; the default source contract still refuses bare pipes", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-literal-cell-"));
	try {
		const file = resolve(work, "note.md");
		copyFileSync(resolve(root, "bench/synthetic/mellum-kb-v4-20261204/atlas.md"), file);
		const before = readFileSync(file, "utf8");
		const request = literalCell('In the Reading table, change the Status for "Maps | trails" to "finished". Keep its title and owner.')!;
		const readers = {
			async tables() { const p = cli("tables", file); return { hash: p.hash, value: parseTableSummary(p.text) }; },
			async rows(table: TableEntry) { const p = cli("rows", file, { table: { heading: table.heading, ordinal: table.ordinal } }); return { hash: p.hash, value: p }; },
		};
		const binding = (await bindLiteralCell(request, readers))!;
		assert.equal(readFileSync(file, "utf8"), before);
		assert.deepEqual(binding.arguments, { table: { heading: "Personal Atlas > Reading", ordinal: 0 },
			where: { Book: "Maps \\| trails" }, column: "Status", value: "finished" });
		const refused = spawnSync(binary, ["table-update-cell", file, "--args", JSON.stringify({ ...binding.arguments,
			where: { Book: "Maps | trails" } }), "--if-match", binding.hash, "--json"]);
		assert.equal(refused.status, 1);
		assert.match(JSON.parse(refused.stdout.toString()).error, /contains a `\|`/);
		assert.equal(readFileSync(file, "utf8"), before);
		const result = cli("table-update-cell", file, binding.arguments, binding.hash);
		assert.equal(cli("check", file).hash, result.hash);
		assert.equal(readFileSync(file, "utf8"), before.replace("| Maps \\| trails | reading | Jo |", "| Maps \\| trails | finished | Jo |"));
		assert.equal((await bindLiteralCell(request, readers))?.unchanged, true);
		assert.equal(await bindLiteralCell({ ...request, label: "Mina" }, readers), undefined);
		assert.equal(await bindLiteralCell(request, { ...readers, async tables() {
			const p = await readers.tables(); return { ...p, value: [...p.value, ...p.value] };
		} }), undefined);
		assert.equal(await bindLiteralCell(request, { ...readers, async rows(table) {
			const p = await readers.rows(table); return { ...p, hash: "0".repeat(64) };
		} }), undefined);
		assert.equal(await bindLiteralCell(request, { ...readers, async rows(table) {
			const p = await readers.rows(table); return { ...p, value: { ...p.value, rows: { ...p.value.rows, total: 999 } } };
		} }), undefined);
		const old = (await bindLiteralCell({ ...request, value: "queued" }, readers))!;
		cli("frontmatter-set-typed", file, { key: "visits", value: 9 }, old.hash);
		const external = readFileSync(file, "utf8");
		assert.equal(cli("check", file).hash, cli("keys", file).hash);
		const stale = spawnSync(binary, ["table-update-cell", file, "--args", JSON.stringify(old.arguments), "--if-match", old.hash, "--json"]);
		assert.equal(stale.status, 3);
		assert.equal(readFileSync(file, "utf8"), external);
	} finally { rmSync(work, { recursive: true, force: true }); }
});
