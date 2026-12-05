import assert from "node:assert/strict";
import test from "node:test";
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { tmpdir } from "node:os";
import { ownedCellPair, bindOwnedCellPair } from "../extension/mellum-owned-cells.ts";
import { parseTableSummary } from "../extension/safe-routed.ts";
import { mellumCanFinish } from "../extension/mellum-completion.ts";

test("two-cell ownership retains quoted data and rejects extra work", () => {
	const prompt = 'In `note.md`: Change two cells for "Desk and lamp" in Inventory: Owner must become "Editor Owl" and Count must become 5.';
	assert.equal(ownedCellPair(prompt)?.[0].label, "Desk and lamp");
	assert.equal(ownedCellPair(prompt)?.[0].value, "Editor Owl");
	assert.equal(ownedCellPair(prompt)?.[1].value, "5");
	for (const extra of [" Then delete Notes.", " Ask before editing.", " and set draft to true.", " if approved.", "\nAlso read Notes."])
		assert.equal(ownedCellPair(prompt + extra), undefined, extra);
	for (const bad of [prompt.replace("Count must", "owner must"), prompt.replace("Change two", "Do not change two"),
		prompt.replace('"Editor Owl"', "Mika then delete Notes"), prompt.replace("5.", "5 and delete Notes."),
		prompt.replace("5.", '"a|b".'), prompt.replace('"Desk and lamp"', '""')]) assert.equal(ownedCellPair(bad), undefined, bad);
	const schema = { name: "literal_compound_target", description: "Guarded pair", parameters: { type: "object", properties: {}, additionalProperties: false } };
	assert.equal(mellumCanFinish("literal-compound", prompt, schema), true);
	assert.equal(mellumCanFinish("literal-compound", prompt + " Then report total.", schema), false);
});

test("actual CLI binds both cells at one hash with an unchanged selector and rejects stale or ambiguous evidence", async () => {
	const root = resolve(import.meta.dirname, "../../..");
	const work = mkdtempSync(resolve(tmpdir(), "incise-owned-cells-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "bench/synthetic/mellum-kb-independent7-v1-20261204/kitchen.md"), path);
		const cli = (command: string, args?: unknown, hash?: string) => JSON.parse(execFileSync(resolve(root, "target/debug/incise"),
			[command, path, ...(args ? ["--args", JSON.stringify(args)] : []), ...(hash ? ["--if-match", hash] : []), "--json"], { encoding: "utf8" }));
		const readers = {
			async tables() { const p = cli("tables"); return { hash: p.hash, value: parseTableSummary(p.text) }; },
			async rows(table: { heading: string; ordinal: number }) { const p = cli("rows", { table }); return { hash: p.hash, value: p }; },
		};
		const prompt = "Change two cells for Lentil stew in Meal plan: Cook must become Mika and Portions must become 5.";
		const request = ownedCellPair(prompt)!;
		const before = readFileSync(path, "utf8");
		const binding = (await bindOwnedCellPair(request, readers))!;
		assert.equal(binding.operations.length, 2);
		assert.equal(readFileSync(path, "utf8"), before);
		assert.deepEqual(binding.operations.map(op => op.arguments.where), [{ Meal: "Lentil stew" }, { Meal: "Lentil stew" }]);
		assert.equal(await bindOwnedCellPair(request, { ...readers, async rows(table) { const p = await readers.rows(table); return { ...p, hash: "0".repeat(64) }; } }), undefined);
		assert.equal(await bindOwnedCellPair(ownedCellPair(prompt.replace("Cook must", "Meal must"))!, readers), undefined);
		assert.equal(await bindOwnedCellPair(ownedCellPair(prompt.replace("Cook must", "Absent must"))!, readers), undefined);
		assert.equal(await bindOwnedCellPair(request, { ...readers, async rows(table) { const p = await readers.rows(table); const r = p.value.rows; r.rows.push([...r.rows[0]]); r.total++; r.matched++; return p; } }), undefined);
		let hash = binding.hash;
		for (const op of binding.operations) { hash = cli(op.operation, op.arguments, hash).hash; assert.equal(cli("check").hash, hash); }
		assert.equal(readFileSync(path, "utf8"), before.replace("| Lentil stew | 2 | Ari |", "| Lentil stew | 5 | Mika |"));
		assert.equal((await bindOwnedCellPair(request, readers))?.unchanged, true);
	} finally { rmSync(work, { recursive: true, force: true }); }
});
