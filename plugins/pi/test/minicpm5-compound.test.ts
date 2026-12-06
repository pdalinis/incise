import assert from "node:assert/strict";
import test from "node:test";
import { miniCpm5AppendCheckbox, bindMiniCpm5AppendCheckbox } from "../extension/minicpm5-compound.ts";
import { miniCpm5ReadCompletion } from "../extension/minicpm5-arguments.ts";
import type { LiteralReaders } from "../extension/literal-binding.ts";

const prompt = 'In `release.md`: Append "Launch soon." to Logs. Then mark Deploy done under Shipping, leaving Review unchecked.';
const hash = "a".repeat(64);
function readers(target = false, preserved = false, itemHash = hash): LiteralReaders {
	return { async outline() { return { hash, value: [{ path: "Notebook > Logs" }] }; },
		async lists() { return { hash, value: [{ heading: "Notebook > Shipping", ordinal: 0 }] }; },
		async items() { return { hash: itemHash, value: [{ text: "Deploy", checked: target, depth: 0, parent: null }, { text: "Review", checked: preserved, depth: 0, parent: null }] }; } };
}

test("a complete ordered append and checkbox request owns both operations", async () => {
	const request = miniCpm5AppendCheckbox(prompt)!;
	assert.deepEqual(request, { section: "Logs", text: "Launch soon.", list: "Shipping", item: "Deploy", preserveItem: "Review" });
	const bound = await bindMiniCpm5AppendCheckbox(request, readers());
	assert.equal(bound?.hash, hash);
	assert.deepEqual(bound?.operations, [
		{ operation: "section-append", arguments: { section: "Notebook > Logs", text: "Launch soon." } },
		{ operation: "list-set-checked", arguments: { list: { heading: "Notebook > Shipping", ordinal: 0 }, match: "Deploy", checked: true } },
	]);
	assert.equal((await bindMiniCpm5AppendCheckbox(request, readers(true)))?.operations.length, 1);
	assert.equal(await bindMiniCpm5AppendCheckbox(request, readers(false, true)), undefined);
	assert.equal(await bindMiniCpm5AppendCheckbox(request, readers(false, false, "b".repeat(64))), undefined);
	assert.equal(miniCpm5AppendCheckbox(prompt + " Then run tests."), undefined);
	assert.equal(miniCpm5AppendCheckbox(prompt.replace('"Launch soon."', '"# A new heading"')), undefined);
	assert.equal(await bindMiniCpm5AppendCheckbox(miniCpm5AppendCheckbox(prompt.replace("Review unchecked", "Deploy unchecked"))!, readers()), undefined);
});

test("only argument-free complete queries can end with their actual native report", () => {
	const schema = { parameters: { type: "object", properties: {}, additionalProperties: false } };
	assert(miniCpm5ReadCompletion(schema, false, "Which packages are urgent?"));
	assert(!miniCpm5ReadCompletion(schema, true, "Query the table, then edit the list."));
	assert(!miniCpm5ReadCompletion(schema, false, "Read the table and explain why the results changed."));
	assert(!miniCpm5ReadCompletion({ parameters: { ...schema.parameters, properties: { filter: {} } } }, false, "Query the table."));
});
