import assert from "node:assert/strict";
import test from "node:test";
import { lfm3RoutingPrompt } from "../extension/lfm3-routing.ts";
import { listContainsAppendIntent, sectionInsertIntent } from "../extension/safe-routed.ts";

const frame = (instruction: string, path = "wiki.md") =>
	`File: \`${path}\`\n\n${instruction}\n\nMake only the requested change. Preserve all other file content and formatting.`;

test("LFM3 framing preserves exact literal item text for the containing-list route", () => {
	const instruction = 'Under "Mixed markers at the same level", add an item "second star item" to the list that contains the star item.';
	const normalized = lfm3RoutingPrompt(frame(instruction));
	assert.equal(normalized, `In \`wiki.md\`, ${instruction}`);
	assert.deepEqual(listContainsAppendIntent(normalized!), {
		heading: "Mixed markers at the same level", text: "second star item", existingItem: "star item",
	});
});

test("LFM3 framing retains the full parent/children insertion tree", () => {
	const instruction = 'At the end of Wiki, add a Troubleshooting section with two subsections: Logs, saying "Log here.", and Common errors, saying "See FAQ."';
	assert.deepEqual(sectionInsertIntent(lfm3RoutingPrompt(frame(instruction))!, [
		{ path: "Wiki", heading: "Wiki" },
	]), {
		target: "Wiki", position: "last-child", heading: "Troubleshooting",
		children: [{ heading: "Logs", body: "Log here." }, { heading: "Common errors", body: "See FAQ." }],
	});
});

test("unknown framing and extra constraints decline routing", () => {
	const valid = frame('Add a section.');
	assert.equal(lfm3RoutingPrompt(`${valid}\nDo not change anything.`), undefined);
	assert.equal(lfm3RoutingPrompt(valid.replace("Preserve all other file content and formatting.", "Preserve headings only.")), undefined);
	assert.equal(lfm3RoutingPrompt(frame('Add a section unless it exists.')), undefined);
	assert.equal(lfm3RoutingPrompt(frame('If it is missing, add a section.')), undefined);
	assert.equal(lfm3RoutingPrompt(`  ${valid}`), undefined);
	assert.equal(lfm3RoutingPrompt(frame('Do not add a section.')), undefined);
	assert.equal(lfm3RoutingPrompt(frame('Add a section.\nAlso delete another.')), undefined);
	assert.equal(lfm3RoutingPrompt('File: `a.md`\n\nFile: `b.md`'), undefined);
});

test("unframed requests and paths with spaces retain their text", () => {
	const plain = 'In @wiki.md, add a subsection.';
	assert.equal(lfm3RoutingPrompt(plain), plain);
	assert.equal(lfm3RoutingPrompt(frame('Add an item "* literal".', 'my wiki.md')),
		'In `my wiki.md`, Add an item "* literal".');
	assert.equal(lfm3RoutingPrompt(frame('Add an item.').replaceAll('\n', '\r\n')),
		'In `wiki.md`, Add an item.');
});
