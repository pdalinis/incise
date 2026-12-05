import assert from "node:assert/strict";
import test from "node:test";
import { mellumArgumentRemedy } from "../extension/mellum-arguments.ts";
import { sectionDeleteIntent } from "../extension/safe-routed.ts";

test("checkbox state changes cannot become appended task duplicates", () => {
	for (const prompt of ['In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.',
		'Check "Inspect locks" under Closing.', 'Uncheck "Inspect locks" under Closing.',
		'Complete the existing Inspect locks task.', 'Clear the checkmark for Inspect locks.',
		'Set Inspect locks to unchecked in Closing.', 'Tick Inspect locks in Closing.']) {
		for (const text of ['* [x] Inspect locks', '  - [ ] Inspect locks', '3. [X] Inspect locks']) {
			assert.match(mellumArgumentRemedy(prompt, "section_edit", { action: "append", text })!, /set-checked/);
			assert.equal(mellumArgumentRemedy(prompt, "list_edit", { action: "set-checked", match: "Inspect locks", checked: true }), undefined);
		}
	}
	for (const [prompt,text] of [
		['Append "Check the forecast." to Notes.','Check the forecast.'],
		['Append "Mark Inspect locks done" as a quotation.','* [x] Inspect locks'],
		['Check the syntax, then append this fenced example.','```markdown\n* [x] Inspect locks\n```'],
		['Add a new unchecked task Inspect locks.','* [ ] Inspect locks'],
	]) assert.equal(mellumArgumentRemedy(prompt,"section_edit",{action:"append",text}),undefined);
});

test("explicit section-body operations cannot become generic paragraph edits", () => {
	for (const prompt of ['Replace only the body directly under Lantern with "New budget." Keep its children.',
		'Rewrite the Summary section body as "New summary."', 'Clear the contents beneath Summary.']) {
		assert.match(mellumArgumentRemedy(prompt, "edit", { path: "note.md" })!, /section_edit action replace-body/);
		assert.equal(mellumArgumentRemedy(prompt, "section_edit", { action: "replace-body", overwrite: true }), undefined);
		assert.equal(mellumArgumentRemedy(prompt, "edit", { path: "app.py" }), undefined);
	}
	for (const prompt of ['Correct the spelling inside the existing paragraph under Summary.',
		'Do not replace the body under Summary; correct one spelling.', 'Append "Replace the body under Summary" to the diary.'])
		assert.equal(mellumArgumentRemedy(prompt, "edit", { path: "note.md" }), undefined);
});

test("item insertion cannot silently become a section-body replacement", () => {
	assert.match(mellumArgumentRemedy('Under Errands, insert "Collect parcel" after "Buy tea".',
		"section_edit", { action: "replace-body", overwrite: true, body: "## Errands\n..." })!, /not executed/);
	assert.equal(mellumArgumentRemedy('Under Errands, insert "Collect parcel" after "Buy tea".',
		"list_edit", { action: "add-item", text: "Collect parcel", after: "Buy tea" }), undefined);
});

test("explicit body replacement stays available", () => {
	assert.equal(mellumArgumentRemedy('Replace the section body and add "Revised." to it.',
		"section_edit", { action: "replace-body", body: "Revised.", overwrite: true }), undefined);
	assert.equal(mellumArgumentRemedy('Revise the description to remove outdated text.',
		"section_edit", { action: "replace-body", body: "Current.", overwrite: true }), undefined);
});

test("child insertion must declare how it relates to its existing parent", () => {
	const prompt = 'Create a final child section called "Equipment" inside Observatory.';
	assert.match(mellumArgumentRemedy(prompt, "section_edit", { action: "insert", new_heading: "Equipment" })!, /last-child/);
	assert.equal(mellumArgumentRemedy(prompt, "section_edit", { action: "insert", position: "last-child", new_heading: "Equipment" }), undefined);
	assert.equal(mellumArgumentRemedy(prompt, "section_edit", { action: "append", section: { heading: "Observatory > Equipment" }, text: "Take a map." }), undefined);
});

test("quoted payload and appending to an existing subsection do not invent a child-creation instruction", () => {
	assert.equal(mellumArgumentRemedy('Append "Create a new child section." to Journal.', "section_edit", { action: "append" }), undefined);
	assert.equal(mellumArgumentRemedy('Add "Revised." to the existing subsection.', "section_edit", { action: "append" }), undefined);
	assert.equal(mellumArgumentRemedy('Insert "Equipment" before the existing section.', "section_edit", { action: "insert" }), undefined);
});

test("explicit whole-subtree requests resolve only a unique existing section", () => {
	const entries = [{ path: "Cabin > Work > Studio", heading: "Studio" },
		{ path: "Cabin > Work > Studio > Questions", heading: "Questions" }];
	const prompt = 'In `notes.md`: Delete Studio section and all its descendants. Leave other projects intact.';
	assert.deepEqual(sectionDeleteIntent(prompt, entries, true), { target: "Cabin > Work > Studio" });
	assert.equal(sectionDeleteIntent(prompt, entries), undefined);
	assert.equal(sectionDeleteIntent(prompt, [...entries, { path: "Cabin > Archive > Studio", heading: "Studio" }], true), undefined);
	assert.equal(sectionDeleteIntent('Delete Studio section but keep its descendants.', entries, true), undefined);
});
