import assert from "node:assert/strict";
import test from "node:test";
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { literalCell, literalAssignment, literalRowCell, literalRowAdd, bindLiteralCell } from "../extension/mellum-table.ts";
import { parseTableSummary, type TableEntry } from "../extension/safe-routed.ts";

const root = resolve(import.meta.dirname, "../../..");
const binary = resolve(root, "target/debug/incise");

test("ordered entry requests preserve distinct cells and own all instructions", () => {
	assert.deepEqual(literalRowAdd('In `note.md`: Add this equipment entry at the end of Equipment: West dinghy, evening, Jules.'),
		{ heading: "Equipment", values: ["West dinghy", "evening", "Jules"] });
	assert.deepEqual(literalRowAdd('Add a supplier row at the end of Vendors: Paper depot, open, Ari Chen.'),
		{ heading: "Vendors", values: ["Paper depot", "open", "Ari Chen"] });
	const request = 'Add this entry at the end of Roster: Finch, active, Sol.';
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet draft to true.', request.replace('active', ''), request.replace('active', '"a,b"'),
		request.replace('active', 'bad | cell'), request.replace('Roster', 'Roster if approved'),
		request.replace('active', 'active and then delete Notes')]) assert.equal(literalRowAdd(bad), undefined, bad);
});
function cli(operation: string, file: string, args?: unknown, hash?: string) {
	return JSON.parse(execFileSync(binary, [operation, file, ...(args ? ["--args", JSON.stringify(args)] : []),
		...(hash ? ["--if-match", hash] : []), "--json"], { encoding: "utf8" }));
}
function cellReaders(file: string) {
	return {
		async tables() { const p = cli("tables", file); return { hash: p.hash, value: parseTableSummary(p.text) }; },
		async rows(table: TableEntry) { const p = cli("rows", file, { table: { heading: table.heading, ordinal: table.ordinal } }); return { hash: p.hash, value: p }; },
	};
}

test("named assignment owns the full value, column, entity and preservation constraint", () => {
	assert.deepEqual(literalAssignment('In `note.md`: Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.'),
		{ table: null, column: "Lead", label: "Blue | Green", value: "Ada", identity: "site", preserveLabel: true });
	assert.deepEqual(literalAssignment('Assign "Ari Chen" as "Responsible person" for the supplier named "Paper | toner".'),
		{ table: null, column: "Responsible person", label: "Paper | toner", value: "Ari Chen", identity: "supplier", preserveLabel: false });
	for (const prompt of ['Do not assign Ada as Lead for the site named "Blue | Green".',
		'Assign Ada as Lead for the site named "Blue | Green". Then delete Notes.',
		'Assign Ada as Lead for the site named "Blue | Green".\nSet visits to 9.',
		'Assign Ada and Eli as Lead for the site named "Blue | Green".',
		'Assign Ada as Lead if approved for the site named "Blue | Green".',
		'Assign "new | value" as Lead for the site named "Blue | Green".',
		'Assign Ada as Lead for the site named "Blue\\nGreen".',
		'Assign Ada as Lead for the site named "".',
		'Assign Ada as Deputy as Lead for the site named "Blue | Green".'])
		assert.equal(literalAssignment(prompt), undefined, prompt);
});

test("identity-first assignments own preservation and reject additional instructions", () => {
	const request = 'For the material named "Black | White", set Owner to Noor. Preserve the material name and the rest of the row.';
	assert.deepEqual(literalAssignment(request), { table: null, column: "Owner", label: "Black | White", value: "Noor", identity: "material", preserveLabel: true });
	assert.deepEqual(literalAssignment('For supplier named "Paper | toner", update "Responsible person" to "Ari Chen".'),
		{ table: null, column: "Responsible person", label: "Paper | toner", value: "Ari Chen", identity: "supplier", preserveLabel: false });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet draft to true.', request.replace('Owner to', 'Owner if approved to'),
		request.replace('Noor.', 'Noor and Ari.'), request.replace('Noor.', '"bad | cell".'),
		request.replace('Noor.', '"Noor\\nAri".'), request.replace('"Black | White"', '""'),
		request.replace('"Black | White"', '"Black\\nWhite"'), request.replace('Preserve the material name', 'Preserve the supplier name'),
		request.replace('the rest of the row.', 'the rest of the row and report the budget.'),
		request.replace('Noor.', 'Noor to Ari.'), request.replace('Noor.', 'Noor except weekends.')])
		assert.equal(literalAssignment(bad), undefined, bad);
});

test("scoped row replacement owns the literal value and refuses partial instructions", () => {
	const request = 'For the South pier row in Sites, replace its Window cell with "sunrise" and retain the rest.';
	assert.deepEqual(literalRowCell(request), { table: "Sites", column: "Window", label: "South pier", value: "sunrise" });
	assert.deepEqual(literalRowCell('For "Paper | toner" row in "Office > Supplies", replace the "Lead owner" cell with "Ari" and preserve the rest.'),
		{ table: "Office > Supplies", column: "Lead owner", label: "Paper | toner", value: "Ari" });
	for (const prompt of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet visits to 7.', request.replace('South pier', 'South pier if approved'),
		request.replace('Sites,', 'Sites if approved,'), request.replace('"sunrise"', '"bad | cell"')])
		assert.equal(literalRowCell(prompt), undefined, prompt);
});

test("named binding uses the actual naming column and preserves exact stored source", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-named-cell-"));
	try {
		const file = resolve(work, "note.md");
		copyFileSync(resolve(root, "bench/synthetic/mellum-kb-independent2-20261204/commons.md"), file);
		const before = readFileSync(file, "utf8");
		const request = literalAssignment('Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.')!;
		const readers = cellReaders(file);
		const binding = (await bindLiteralCell(request, readers))!;
		assert.deepEqual(binding.arguments, { table: { heading: "Commons Notebook > Sites", ordinal: 0 },
			where: { Site: "Blue \\| Green" }, column: "Lead", value: "Ada" });
		const refused = spawnSync(binary, ["table-update-cell", file, "--args", JSON.stringify({ ...binding.arguments,
			where: { Site: "Blue | Green" } }), "--if-match", binding.hash, "--json"]);
		assert.equal(refused.status, 1);
		assert.match(JSON.parse(refused.stdout.toString()).error, /contains a `\|`/);
		assert.equal(readFileSync(file, "utf8"), before);
		const result = cli("table-update-cell", file, binding.arguments, binding.hash);
		assert.equal(cli("check", file).hash, result.hash);
		assert.equal(readFileSync(file, "utf8"), before.replace("| Blue \\| Green | noon | Eli |", "| Blue \\| Green | noon | Ada |"));
		assert.equal((await bindLiteralCell(request, readers))?.unchanged, true);
		assert.equal(await bindLiteralCell({ ...request, column: "Site" }, readers), undefined, "explicit name preservation prevents identity replacement");
		assert.equal(await bindLiteralCell(request, { ...readers, async rows(table) {
			const p = await readers.rows(table); return { ...p, hash: "0".repeat(64) };
		} }), undefined);
		assert.equal(await bindLiteralCell(request, { ...readers, async rows(table) {
			const p = await readers.rows(table); return { hash: "0".repeat(64), value: { ...p.value, hash: "0".repeat(64) } };
		} }), undefined, "a self-consistent later row snapshot still cannot bind to an earlier table catalogue");
		const old = (await bindLiteralCell({ ...request, value: "Jo" }, readers))!;
		cli("frontmatter-set", file, { key: "external", value: true }, old.hash);
		const external = readFileSync(file, "utf8");
		assert.equal(cli("check", file).hash, cli("keys", file).hash);
		const stale = spawnSync(binary, ["table-update-cell", file, "--args", JSON.stringify(old.arguments), "--if-match", old.hash, "--json"]);
		assert.equal(stale.status, 3);
		assert.equal(readFileSync(file, "utf8"), external);
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("a value in an unrelated column cannot masquerade as a named site", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-named-column-"));
	try {
		const request = literalAssignment('Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.')!;
		const examples: Array<[string, boolean]> = [
			['| Site | Window | Lead |\n| --- | --- | --- |\n| Other place | Blue \\| Green | Eli |\n', false],
			['| Site | Name | Lead |\n| --- | --- | --- |\n| Other place | Blue \\| Green | Eli |\n', false],
			['| Site | Name | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Other name | Eli |\n', false],
			['| Code | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', false],
			['| Name | Label | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Other | Eli |\n', false],
			['| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', true],
			['| Site | Window | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Blue \\| Green | Eli |\n', true],
			['| Site | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n| Blue \\| Green | Jo |\n', false],
		];
		for (const [index, [table, expected]] of examples.entries()) {
			const file = resolve(work, `case-${index}.md`);
			writeFileSync(file, `# Notebook\n\n## Roster\n\n${table}`);
			const before = readFileSync(file);
			assert.equal(!!await bindLiteralCell(request, cellReaders(file)), expected, table);
			assert.deepEqual(readFileSync(file), before);
		}
		const file = resolve(work, "two-tables.md");
		const table = '| Site | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n';
		writeFileSync(file, `# Notebook\n\n## First\n\n${table}\n## Second\n\n${table}`);
		assert.equal(await bindLiteralCell(request, cellReaders(file)), undefined, "global name ambiguity declines");
		for (const [index, uncertain] of [
			'| Name | Label | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Other | Eli |\n',
			'| Code | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n',
		].entries()) {
			const extra = resolve(work, `uncertain-${index}.md`);
			writeFileSync(extra, `# Notebook\n\n## First\n\n${uncertain}\n## Second\n\n${table}`);
			assert.equal(await bindLiteralCell(request, cellReaders(extra)), undefined, "an uncertain matching naming field in another table cannot be ignored");
		}
	} finally { rmSync(work, { recursive: true, force: true }); }
});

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

test("entry-labelled cell requests own the full preservation constraint", () => {
	const request = 'Change the Custodian of the "East | West" equipment entry to Inez without altering its label or other cells.';
	assert.deepEqual(literalAssignment(request), { table: null, column: "Custodian", label: "East | West", value: "Inez",
		identity: "equipment", preserveLabel: true, entryIdentity: true });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet ready to true.', request.replace('Inez without', 'Inez or Omar without'),
		request.replace('Custodian of', 'Custodian if approved of'), request.replace('"East | West"', '""'),
		request.replace('Inez without', '"bad | cell" without'), request.replace('other cells.', 'other cells and report the budget.')])
		assert.equal(literalAssignment(bad), undefined, bad);
});

test("entry binding uses actual heading and naming column with exact escaped source", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-entry-cell-"));
	try {
		const file = resolve(work, "journal.md");
		copyFileSync(resolve(root, "bench/synthetic/mellum-kb-independent5-v1-20261204/journal.md"), file);
		const before = readFileSync(file, "utf8");
		const request = literalAssignment('Change the Custodian of the "East | West" equipment entry to Inez without altering its label or other cells.')!;
		const readers = cellReaders(file), binding = (await bindLiteralCell(request, readers))!;
		assert.deepEqual(binding.arguments, { table: { heading: "Wetland field journal > Equipment loans", ordinal: 0 },
			where: { Asset: "East \\| West" }, column: "Custodian", value: "Inez" });
		assert.equal(readFileSync(file, "utf8"), before);
		const bad = spawnSync(binary, ["table-update-cell", file, "--args", JSON.stringify({ ...binding.arguments,
			where: { Asset: "East | West" } }), "--if-match", binding.hash, "--json"]);
		assert.equal(bad.status, 1);
		assert.match(JSON.parse(bad.stdout.toString()).error, /contains a `\|`/);
		assert.equal(readFileSync(file, "utf8"), before);
		const result = cli("table-update-cell", file, binding.arguments, binding.hash);
		assert.equal(cli("check", file).hash, result.hash);
		assert.equal(readFileSync(file, "utf8"), before.replace('| East \\| West | Teo | 4 | cupboard |',
			'| East \\| West | Inez | 4 | cupboard |'));
		assert.equal((await bindLiteralCell(request, readers))?.unchanged, true);
		assert.equal(await bindLiteralCell({ ...request, column: "Asset" }, readers), undefined);
		assert.equal(await bindLiteralCell(request, { ...readers, async rows(table) {
			const p = await readers.rows(table); return { ...p, hash: "0".repeat(64) };
		} }), undefined);
		const current = (await bindLiteralCell({ ...request, value: "Omar" }, readers))!;
		cli("frontmatter-set", file, { key: "external", value: true }, current.hash);
		const external = readFileSync(file, "utf8"); cli("check", file);
		assert.equal(spawnSync(binary, ["table-update-cell", file, "--args", JSON.stringify(current.arguments),
			"--if-match", current.hash, "--json"]).status, 3);
		assert.equal(readFileSync(file, "utf8"), external);
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test("entry binding refuses misleading columns and headings and supports independent names", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-entry-columns-"));
	try {
		const request = literalAssignment('Change Lead of "Blue | Green" site entry to Ada without changing its name or any other cells.')!;
		for (const [index, body, succeeds] of [
			[0, '## Sites\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', true],
			[1, '## Sites\n\n| Name | Lead |\n| --- | --- |\n| Other | Blue \\| Green |\n', false],
			[2, '## Sites\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n| Blue \\| Green | Jo |\n', false],
			[3, '## Sites\n\n| Name | Label | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Other | Eli |\n', false],
			[4, '## Observers\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', false],
			[5, '## Sites\n\n| Name | Owner |\n| --- | --- |\n| Blue \\| Green | Eli |\n', false],
		] as Array<[number, string, boolean]>) {
			const file = resolve(work, `case-${index}.md`), before = '# Field log\n\n' + body;
			writeFileSync(file, before);
			const binding = await bindLiteralCell(request, cellReaders(file));
			assert.equal(Boolean(binding), succeeds, String(index));
			assert.equal(readFileSync(file, "utf8"), before);
			if (binding) {
				const result = cli("table-update-cell", file, binding.arguments, binding.hash);
				assert.equal(cli("check", file).hash, result.hash);
				assert.equal(readFileSync(file, "utf8"), before.replace('| Blue \\| Green | Eli |', '| Blue \\| Green | Ada |'));
			}
		}
	} finally { rmSync(work, { recursive: true, force: true }); }
});
