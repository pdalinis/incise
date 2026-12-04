import assert from "node:assert/strict";
import test from "node:test";
import { literalRequest } from "../extension/literal-requests.ts";

test("file context does not become part of a literal semantic address", () => {
	assert.deepEqual(literalRequest('In `field notes.md`: Append this exact sentence to Trip log: "Bring the blue bag."'),
		{ kind: "append", section: "Trip log", text: "Bring the blue bag." });
	assert.deepEqual(literalRequest('Under "Departure tasks", insert "Check tickets" immediately after "Book seats" at the same indentation.'),
		{ kind: "add-item", list: "Departure tasks", text: "Check tickets", after: "Book seats" });
});

test("quoted content remains literal even when it contains edit verbs", () => {
	assert.deepEqual(literalRequest('Append this sentence to Journal: "Then delete nothing and check later."'),
		{ kind: "append", section: "Journal", text: "Then delete nothing and check later." });
	assert.deepEqual(literalRequest('Create a first child section named "Then revise" under "Travel > Plans", containing only "Never remove this."'),
		{ kind: "insert-child", section: "Travel > Plans", heading: "Then revise", position: "first-child", body: "Never remove this." });
});

test("checkbox intent retains the exact item and requested boolean state", () => {
	assert.deepEqual(literalRequest('Mark "Collect passport" as done in Departure tasks. Preserve the nesting.'),
		{ kind: "set-checked", list: "Departure tasks", item: "Collect passport", checked: true });
	assert.deepEqual(literalRequest('Mark "Collect passport" unchecked in "Travel > Departure tasks".'),
		{ kind: "set-checked", list: "Travel > Departure tasks", item: "Collect passport", checked: false });
});

test("literal heading levels do not absorb unrelated requested changes", () => {
	assert.deepEqual(literalRequest('Make "Travel > Access" a level-2 heading, retaining its text.'),
		{ kind: "set-level", section: "Travel > Access", level: 2 });
	assert.equal(literalRequest('Make Access a level-2 heading and rename it to Arrival.'), undefined);
});

test("additional steps, missing placement and negation never become a partial binding", () => {
	for (const prompt of [
		'Append this sentence to Journal: "Arrived." Then rename Journal to Visits.',
		'Rename Journal to Visits.\n\nAppend this sentence to Visits: "Arrived."',
		'Do not append this sentence to Journal: "Arrived."',
		'Create a child section called "Kit" inside Trips, containing only "Camera."',
		'Under Trips, insert "Check" after "Book" and delete "Pay".',
		'Mark "Collect passport" done in Trips. Then archive Trips.',
	]) assert.equal(literalRequest(prompt), undefined, prompt);
});
