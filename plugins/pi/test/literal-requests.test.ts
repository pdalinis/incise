import assert from "node:assert/strict";
import test from "node:test";
import { clarifyingRename, literalRequest } from "../extension/literal-requests.ts";

test("ambiguity-aware rename requires the repeated target and complete wait instruction", () => {
	const request = 'Rename Log to "Updates". If multiple sections match Log, ask which full heading path I mean and wait without editing.';
	assert.deepEqual(clarifyingRename(request), { kind: "rename", section: "Log", heading: "Updates" });
	assert.deepEqual(literalRequest(request), { kind: "rename", section: "Log", heading: "Updates" });
	assert.deepEqual(clarifyingRename('In `notes.md`: Rename the "Research and Notes" heading to "Next steps". If multiple headings match "Research and Notes", ask me which full heading path I mean and wait without editing.'),
		{ kind: "rename", section: "Research and Notes", heading: "Next steps" });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Archive.', request + '\nInspect the note.',
		request.replace('match Log,', 'match Journal,'), request.replace('Log to', 'Log if approved to'),
		request.replace('"Updates"', '" Updates"'), request.replace('without editing.', 'without editing unless approved.')])
		assert.equal(clarifyingRename(bad), undefined, bad);
});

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

test("parent-first child insertion owns placement, heading and literal body", () => {
	const request = 'Under Research notes, add a last child heading called "Cooling" containing "Wait until Monday.".';
	assert.deepEqual(literalRequest(request), { kind: "insert-child", section: "Research notes", heading: "Cooling", position: "last-child", body: "Wait until Monday." });
	assert.deepEqual(literalRequest('Under "Plans > If approved", insert a first subsection named "Next" with body "Then delete nothing."'),
		{ kind: "insert-child", section: "Plans > If approved", heading: "Next", position: "first-child", body: "Then delete nothing." });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Delete Archive.', request + '\nSet draft to true.',
		request.replace('Research notes,', 'Research notes if approved,'), request.replace('last child', 'child'),
		request.replace('"Cooling"', '" Cooling"'), request.replace('Research notes,', 'Research notes, then wait,')])
		assert.equal(literalRequest(bad), undefined, bad);
});

test("checkbox preservation wording owns the whole request", () => {
	for (const verb of ["Keep", "Preserve"]) for (const structure of ["nesting", "hierarchy"]) {
		assert.deepEqual(literalRequest(`Mark "Collect passport" as complete in Departure tasks. ${verb} the ${structure}.`),
			{ kind: "set-checked", list: "Departure tasks", item: "Collect passport", checked: true });
		assert.deepEqual(literalRequest(`Mark "Collect passport" unchecked in Departure tasks. ${verb} the ${structure}.`),
			{ kind: "set-checked", list: "Departure tasks", item: "Collect passport", checked: false });
	}
	const request = 'Mark "Wash brushes" as complete in Weekend tasks. Keep the hierarchy.';
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet draft to true.', request.replace('hierarchy.', 'hierarchy and rename Tasks.'),
		request.replace('Weekend tasks.', 'Weekend tasks if approved.'), request.replace('hierarchy.', 'hierarchy except the children.'),
		request.replace('"Wash brushes"', '" Wash brushes"')]) assert.equal(literalRequest(bad), undefined, bad);
});

test("scoped checkbox state owns a separate list-preservation constraint", () => {
	const request = 'Make "Label pigments" unchecked under Weekend tasks; leave the backup list alone.';
	assert.deepEqual(literalRequest(request), { kind: "set-checked", list: "Weekend tasks", item: "Label pigments", checked: false, preserveList: "backup" });
	assert.deepEqual(literalRequest('Make "File receipts" checked in "Office > Errands"; leave the "Archive tasks" list alone.'),
		{ kind: "set-checked", list: "Office > Errands", item: "File receipts", checked: true, preserveList: "Archive tasks" });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet draft to true.', request.replace('Weekend tasks;', 'Weekend tasks if approved;'),
		request.replace('backup list', 'backup and archive list'), request.replace('alone.', 'alone and report the budget.'),
		request.replace('"Label pigments"', '" Label pigments"')]) assert.equal(literalRequest(bad), undefined, bad);
});

test("relative insertion owns both anchors and rejects additional instructions", () => {
	const request = 'In Session order, place "Questions" after Demonstration and before Cleanup.';
	assert.deepEqual(literalRequest(request), { kind: "add-item", list: "Session order", text: "Questions", after: "Demonstration", before: "Cleanup" });
	assert.deepEqual(literalRequest('In "Office > Agenda", insert "Discuss and decide" after "Open meeting" and before "Close meeting".'),
		{ kind: "add-item", list: "Office > Agenda", text: "Discuss and decide", after: "Open meeting", before: "Close meeting" });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
		request + '\nSet draft to true.', request.replace('Demonstration and', 'Demonstration if approved and'),
		request.replace('Cleanup.', 'Cleanup and report the budget.'), request.replace('"Questions"', '" Questions"')])
		assert.equal(literalRequest(bad), undefined, bad);
});

test("list removal owns the item, list and order-preservation constraint", () => {
	const request = 'Delete Demonstration from Session order while keeping the other ordered items in order.';
	assert.deepEqual(literalRequest(request), { kind: "remove-item", list: "Session order", item: "Demonstration" });
	assert.deepEqual(literalRequest('Remove "Discuss and decide" from "Office > Agenda" while preserving the other items in order.'),
		{ kind: "remove-item", list: "Office > Agenda", item: "Discuss and decide" });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Archive.', request + '\nSet draft to true.',
		request.replace('Demonstration from', 'Demonstration if approved from'), request.replace('order while', 'order and Archive while'),
		request.replace('in order.', 'in order unless approved.'), request.replace('Demonstration from', '" Demonstration" from')])
		assert.equal(literalRequest(bad), undefined, bad);
});

test("literal heading levels do not absorb unrelated requested changes", () => {
	assert.deepEqual(literalRequest('Make "Travel > Access" a level-2 heading, retaining its text.'),
		{ kind: "set-level", section: "Travel > Access", level: 2 });
	assert.equal(literalRequest('Make Access a level-2 heading and rename it to Arrival.'), undefined);
});

test("subtree promotion owns the numeric level and named descendant constraint", () => {
	const request = 'Move Validation up to heading level 4, moving its Witness subsection together with it.';
	assert.deepEqual(literalRequest(request), { kind: "set-level", section: "Validation", level: 4, requiredDescendant: "Witness", direction: "up" });
	assert.deepEqual(literalRequest('Move "Research > Checks" up to heading level 3, moving its "Before and after" subsection together with it.'),
		{ kind: "set-level", section: "Research > Checks", level: 3, requiredDescendant: "Before and after", direction: "up" });
	for (const bad of ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Archive.', request + '\nRead the note.',
		request.replace('Validation up', 'Validation if approved up'), request.replace('Witness subsection', 'Witness and Notes subsection'),
		request.replace('level 4', 'level 7'), request.replace('with it.', 'with it unless approved.')]) assert.equal(literalRequest(bad), undefined, bad);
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
test("conditional rename owns the full request and preserves extra-step fallback", () => {
	assert.deepEqual(literalRequest('In `notes.md`: Rename the Notes section to "Observations". If more than one section matches, ask me which one; do not guess.'),
		{ kind: "rename", section: "Notes", heading: "Observations" });
	assert.equal(literalRequest('Rename the Notes section to "Observations". If more than one section matches, ask me which one; do not guess. Also update draft.'), undefined);
});

test("conditional append owns both the positive action and no-edit else", () => {
	assert.deepEqual(literalRequest('In `trip.md`: If the heading named "Visits" exists, append "Arrived." to it. Otherwise leave the file unchanged.'),
		{ kind: "append", section: "Visits", text: "Arrived." });
	assert.equal(literalRequest('If the heading "Visits" exists, append "Arrived." to it. Otherwise delete Journal.'), undefined);
	assert.equal(literalRequest('If the heading "Visits" exists, append "Arrived." to it. Also mark tasks done.'), undefined);
});

test("unquoted task state owns the exact item, boolean and preservation clause", () => {
	assert.deepEqual(literalRequest('In `note.md`: Change Calibrate scale back to unchecked in Errands, keeping every task in its current position.'),
		{ kind: "set-checked", list: "Errands", item: "Calibrate scale", checked: false });
	assert.deepEqual(literalRequest('Set "Read and file" to checked in "Office > Tasks".'),
		{ kind: "set-checked", list: "Office > Tasks", item: "Read and file", checked: true });
});

test("task removal owns the whole request without choosing a checkbox action", () => {
	assert.deepEqual(literalRequest('Drop the Label jars task only. Preserve the rest of Errands.'),
		{ kind: "remove-task", list: "Errands", item: "Label jars" });
	assert.deepEqual(literalRequest('Remove "Read then file" task only. Keep the rest of "Office > Tasks".'),
		{ kind: "remove-task", list: "Office > Tasks", item: "Read then file" });
});

test("task binding refuses extra steps, negation, conditions and ambiguous unquoted clauses", () => {
	for (const prompt of [
		'Do not change Calibrate scale to unchecked in Errands.',
		'Change Calibrate scale to unchecked in Errands if approved.',
		'Change Calibrate scale to unchecked in Errands, then delete Notes.',
		'Change Calibrate scale to unchecked in Errands. Also report the budget.',
		'Drop Label jars task only. Preserve the rest of Errands. Then check Collect samples.',
		'Drop Label jars and Collect samples task only. Preserve the rest of Errands.',
		'If approved, drop Label jars task only. Preserve the rest of Errands.',
		'Drop Label jars task only. Preserve the rest of Errands.\nSet draft to true.',
	]) assert.equal(literalRequest(prompt), undefined, prompt);
});

test("direct-child conditional append owns all names, literal text and no-edit alternative", () => {
	const base = `Only if Guide still contains a Notes child, append "Inspection booked." to Guide's own body. Otherwise leave everything alone.`;
	for (const prompt of [base, base.replace("Only if", "If").replace("still ", ""),
		base.replaceAll("Guide", '"Notebook > Guide"').replace("a Notes", 'the "Notes"'),
		base.replace("everything alone", "the file unchanged")]) {
		const value = literalRequest(prompt)!;
		assert.equal(value.kind, "append");
		if (value.kind === "append") { assert.equal(value.requiredChild, "Notes"); assert.equal(value.text, "Inspection booked."); }
	}
	for (const prompt of ["Do not " + base, base + " Then delete Notes.", base + "\nDelete Notes.",
		base.replace("contains", "does not contain"), base.replace("contains", "contains only if approved"),
		base.replace("to Guide's", "to Other's"), base.replace("Notes child", "Notes and Tasks child"),
		base.replace("Inspection booked.", " Inspection booked."), base.replace("Inspection booked.", ""),
		base.replace("Inspection booked.", "Inspection\\nbooked."), base.replace("Otherwise leave everything alone.", "Otherwise delete Notes.")]) {
		assert.equal(literalRequest(prompt), undefined, prompt);
	}
});
