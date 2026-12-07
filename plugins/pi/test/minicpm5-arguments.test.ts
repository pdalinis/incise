import assert from "node:assert/strict";
import test from "node:test";
import { miniCpm5Arguments, miniCpm5ActionNames, miniCpm5RoutingPrompt, miniCpm5InsertRefusal, miniCpm5StructuralOnly, miniCpm5TypedValue, miniCpm5Assignments, miniCpm5ProseOnly, miniCpm5FirstFamily, miniCpm5ActiveRemedy, miniCpm5CodeFiles } from "../extension/minicpm5-arguments.ts";

test("MiniCPM5 literal table values cannot start accidental columns", () => {
	for (const [value, expected] of [["Sol | Team", "Sol \\| Team"], ["Sol \\| Team", "Sol \\| Team"], ["a\\\\|b", "a\\\\\\|b"], ["plain", "plain"]]) {
		assert.equal(miniCpm5Arguments("table_update_cell", { value }).value, expected);
		assert.equal(miniCpm5Arguments("table_edit", { action: "update-cell", value }).value, expected);
	}
	assert.deepEqual(miniCpm5Arguments("table_add_row", { values: ["a|b", 4] }).values, ["a\\|b", 4]);
	assert.deepEqual(miniCpm5Arguments("table_add_row", { values: { Name: "a|b" } }).values, { Name: "a\\|b" });
	const paragraph = { text: "a|b" };
	assert.equal(miniCpm5Arguments("section_append", paragraph), paragraph);
});

test("explicit typed values constrain compound requests without reading quoted instructions", () => {
	assert.equal(miniCpm5RoutingPrompt('Add the sentence "Plan soon." to the "Summary" section, preserving its existing paragraphs.'), 'Add the sentence "Plan soon." to the "Summary" section.');
	for (const prompt of ['Append "Read Services and tell me the names" to Notes.', 'Set frontmatter description to the string "frontmatter enabled flag to the boolean true".', 'Append "task as done in the list under Lab" to Notes.']) assert.equal(miniCpm5RoutingPrompt(prompt), prompt);
	assert.equal(miniCpm5RoutingPrompt('In `notes.md`: Under Guide, add a Solaris subsection saying "Use ports."'), 'In `notes.md`, Under Guide, add a Solaris subsection saying "Use ports."');
	assert.equal(miniCpm5RoutingPrompt('Set the frontmatter enabled flag to the boolean true.'), 'Set the frontmatter enabled to the boolean true.');
	assert.deepEqual({ ...miniCpm5Assignments('First update the table. Then set frontmatter count to the integer 7. Complete both edits.') }, { count: 7 });
	assert.deepEqual({ ...miniCpm5Assignments('Set frontmatter count to the integer 7 and enabled to the boolean true.') }, { count: 7, enabled: true });
	assert.deepEqual({ ...miniCpm5Assignments('Append "Set frontmatter count to the integer 7." to Notes.') }, {});
	assert.deepEqual({ ...miniCpm5Assignments('Set frontmatter count to the integer 7 and count to the integer 8.') }, {});
});

test("explicit cross-family order is distinguished from quoted text and conjunctions", () => {
	assert.equal(miniCpm5FirstFamily('In `notes.md`: First change the table. Then set frontmatter count to the integer 7.'), "table");
	assert.equal(miniCpm5FirstFamily('Append "A sentence. Then some data." to Notes. Then mark Child done under Checklist.'), "section");
	assert.equal(miniCpm5FirstFamily('Set frontmatter count to the integer 7 and update the table.'), undefined);
	assert.equal(miniCpm5FirstFamily('Append "A sentence. Then some data." to Notes.'), undefined);
});

test("explicit scalar types repair only the same JSON scalar value", () => {
	for (const [kind, literal, input, expected] of [["integer", "7", "7", 7], ["boolean", "false", "false", false], ["null", "null", "null", null], ["string", '"7"', 7, "7"]] as const) {
		const prompt = `Set frontmatter count to the ${kind} ${literal}.`;
		const args = { key: "count", value: input };
		assert.equal(miniCpm5Arguments("frontmatter_set", args, prompt).value, expected);
		assert.equal(args.value, input);
		assert.equal(miniCpm5Arguments("frontmatter_set", { key: "other", value: input }, prompt).value, input);
	}
	assert.equal(miniCpm5Arguments("frontmatter_set", { key: "count", value: "8" }, "Set frontmatter count to the integer 7.").value, "8");
	assert.equal(miniCpm5Arguments("frontmatter_set", { key: "count", value: "7" }, 'Append "Set frontmatter count to the integer 7." to Notes.').value, "7");
});

test("literal paragraph requests preserve the native edit surface", () => {
	assert(miniCpm5ProseOnly('In `notes.md`: In the existing Summary paragraph, replace only cold with warm, preserving everything else.'));
	assert(!miniCpm5ProseOnly('Replace the whole Summary body with "warm".'));
	assert(!miniCpm5ProseOnly('In the existing Summary paragraph, replace only cold with warm, preserving everything else. Then update the table.'));
});

test("mixed coding requests retain coding tools and ordinary scalar styles", () => {
	assert.equal(miniCpm5StructuralOnly('Append "Review soon." to Notes. Then mark Child done under Checklist.'), true);
	assert.equal(miniCpm5StructuralOnly('Update the table in `notes.md`.'), true);
	assert.equal(miniCpm5StructuralOnly('Update the table in `notes.md` and run the tests.'), false);
	assert.equal(miniCpm5StructuralOnly('Update the table in `notes.md` and change `main.py`.'), false);
	assert.equal(miniCpm5StructuralOnly('Append "Use settings.json" to the Notes section.'), true);
	for (const value of ["false", "4", "", "a: b", " padded "]) assert.equal(miniCpm5TypedValue(value), true);
	for (const value of ["debug", "maintainer", "0.5.0", 4, false]) assert.equal(miniCpm5TypedValue(value), false);
});

test("checkbox intent cannot advertise removal and quoted verbs are data", () => {
	const names = ["list_set_checked", "list_remove_item", "list_add_item", "table_delete_row", "section_delete", "frontmatter_set"];
	assert.deepEqual(miniCpm5ActionNames('Mark only the "delete draft" task as done.', names), ["list_set_checked", "frontmatter_set"]);
	assert(miniCpm5ActionNames('Remove the old task from the list.', names).includes("list_remove_item"));
	assert(miniCpm5ActionNames('Mark Child done and add another item.', names).includes("list_add_item"));
	assert.equal(miniCpm5RoutingPrompt('Mark only the "Calibrate" task as done in the list under "Lab".'), 'Mark the "Calibrate" task as done, in the list under "Lab".');
});

test("a named child body cannot be duplicated into its new parent", () => {
	assert(miniCpm5InsertRefusal('Under Guide, add a Solaris subsection after the existing ones, saying "Use ports."', { new_heading: "Solaris", position: "after" }));
	assert.equal(miniCpm5InsertRefusal('Under Guide, add a Solaris subsection after the existing ones, saying "Use ports."', { new_heading: "Solaris", position: "last-child" }), undefined);
	const prompt = 'Add a release for version 8.3. Give it a Changed subsection containing the line "- Preserve literal content."';
	assert(miniCpm5InsertRefusal(prompt, { new_heading: "8.3", body: "- Preserve literal content." }));
	assert.equal(miniCpm5InsertRefusal(prompt, { new_heading: "8.3", body: "" }), undefined);
	assert.equal(miniCpm5InsertRefusal(prompt, { new_heading: "Changed", body: "- Preserve literal content." }), undefined);
	assert(miniCpm5InsertRefusal(prompt, { new_heading: "Changed", body: "- Preserve literal content.\\n" }));
});

test("MiniCPM5 recovery names advertised tools and keeps code paths at cwd", () => {
	const remedy = miniCpm5ActiveRemedy("frontmatter", ["read", "frontmatter_set", "frontmatter_get"]);
	assert.match(remedy, /frontmatter_set/);
	assert.doesNotMatch(remedy, /frontmatter_edit|frontmatter_get/);
	assert.equal(miniCpm5CodeFiles('In `notes.md`: edit `helper.py`.'), true);
	assert.equal(miniCpm5CodeFiles('Append "helper.py" to Notes.'), false);
	assert.equal(miniCpm5CodeFiles('Change the table in `notes.md`.'), false);
});
