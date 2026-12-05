import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import test from "node:test";
import { literalMellumTaskState, bindMellumTaskState } from "../extension/mellum-task-state.ts";
import type { LiteralReaders } from "../extension/literal-binding.ts";
import { parseListSummary, listItems } from "../extension/minicpm-list.ts";

const root = resolve(import.meta.dirname, "../../.."), binary = resolve(root, "target/debug/incise");
const prompt = "In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.";
const request = literalMellumTaskState(prompt)!;
const read = (operation: string, path: string, args?: unknown) => JSON.parse(execFileSync(binary,
	[operation, path, ...(args ? ["--args", JSON.stringify(args)] : []), "--json"], { encoding: "utf8" }));

test("Mellum owns the entire task state and explicit nesting preservation request", () => {
	assert.deepEqual(request, { kind: "set-checked", list: "Evening routine", item: "Switch off lamp", checked: true,
		requiredParent: "Close reading room" });
	assert.deepEqual(literalMellumTaskState("In `notes.md`: " + prompt), request);
	for (const text of [
		'Within Closing, set "Inspect locks" to unchecked. Retain it nested beneath "Secure doors".',
		'Make "Inspect locks" pending under Closing. Leave it nested under "Secure doors".',
		'Under Closing, uncheck "Inspect locks". Keep it nested under "Secure doors".',
	]) assert.deepEqual(literalMellumTaskState(text), { kind: "set-checked", list: "Closing", item: "Inspect locks",
		checked: false, requiredParent: "Secure doors" });
	for (const text of [prompt + " Then change metadata.", "Do not " + prompt, "If approved, " + prompt,
		prompt + "\nAlso delete Archive.", prompt.replace("Evening routine", "Evening routine and Morning routine"),
		prompt.replace("Switch off lamp done", "Switch off lamp and Lock door done"),
		prompt.replace("Close reading room", "Close reading room and File receipts"),
		prompt.replace("Close reading room", "Switch off lamp"), prompt.replace("Keep it nested", "Move it"),
	]) assert.equal(literalMellumTaskState(text), undefined, text);
});

test("Mellum nested checkbox requires unique real parent and item at one reader hash", async () => {
	const hash = "a".repeat(64), heading = "Home library > Evening routine";
	const items = [
		{ text: "Close reading room", depth: 0, parent: null, checked: false },
		{ text: "Switch off lamp", depth: 1, parent: 0, checked: false },
		{ text: "File receipts", depth: 0, parent: null, checked: true },
	];
	const api = (value = items, itemHash = hash, headings = [{ heading, ordinal: 0 }]): LiteralReaders => ({
		async outline() { throw new Error("not a section operation"); },
		async lists() { return { hash, value: headings }; },
		async items() { return { hash: itemHash, value }; },
	});
	const bound = (await bindMellumTaskState(request, api()))!;
	assert.deepEqual(bound.arguments, { list: { heading, ordinal: 0 }, match: "Switch off lamp", checked: true });
	assert.equal(bound.hash, hash);
	assert.equal(await bindMellumTaskState(request, api(items, "b".repeat(64))), undefined);
	assert.equal(await bindMellumTaskState(request, api(items, hash, [{ heading, ordinal: 0 }, { heading, ordinal: 1 }])), undefined);
	for (const value of [items.filter(i => i.text !== "Close reading room"), [...items, { ...items[0] }],
		[...items, { ...items[1] }], items.map(i => i.text === request.item ? { ...i, parent: null } : i),
		items.map(i => i.text === request.item ? { ...i, parent: 2 } : i),
		items.map(i => i.text === request.item ? { ...i, depth: 0 } : i),
		items.map(i => i.text === request.item ? { ...i, checked: true } : i),
	]) assert.equal(await bindMellumTaskState(request, api(value)), undefined);
	assert.equal(await bindMellumTaskState({ ...request, requiredParent: "File receipts" }, api()), undefined);
	assert.equal(await bindMellumTaskState(request, { ...api(), async lists() { return undefined; } }), undefined);
});

test("actual readers bind only existing nested checkbox and stale hashes refuse", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-mellum-nested-state-")), path = resolve(work, "library.md");
	try {
		copyFileSync(resolve(root, "bench/synthetic/mellum-kb-independent6-v1-20261204/library.md"), path);
		const before = readFileSync(path), calls: string[] = [];
		const readers: LiteralReaders = {
			async outline() { throw new Error("not used"); },
			async lists() { calls.push("lists"); const p = read("lists", path); return { hash: p.hash, value: parseListSummary(p.text) }; },
			async items(list) { calls.push("items"); const p = read("items", path, { list }); return { hash: p.hash, value: listItems(p, list) }; },
		};
		const bound = (await bindMellumTaskState(request, readers))!;
		assert.deepEqual(calls, ["lists", "items"]);
		const changed = JSON.parse(execFileSync(binary, [bound.operation, path, "--args", JSON.stringify(bound.arguments),
			"--if-match", bound.hash, "--json"], { encoding: "utf8" }));
		assert.equal(readFileSync(path, "utf8"), before.toString().replace("  * [ ] Switch off lamp\n", "  * [x] Switch off lamp\n"));
		assert.equal(read("check", path).hash, changed.hash);
		const undo = { ...request, checked: false }, stale = (await bindMellumTaskState(undo, readers))!;
		const inspected = read("outline", path);
		execFileSync(binary, ["section-append", path, "--args", JSON.stringify({ section: "Home library > Archive", text: "External update." }),
			"--if-match", inspected.hash, "--json"]);
		const external = readFileSync(path);
		const refused = spawnSync(binary, [stale.operation, path, "--args", JSON.stringify(stale.arguments), "--if-match", stale.hash, "--json"], { encoding: "utf8" });
		assert.notEqual(refused.status, 0);
		assert.deepEqual(readFileSync(path), external);
		assert.equal(read("check", path).hash, read("outline", path).hash);
	} finally { rmSync(work, { recursive: true, force: true }); }
});
