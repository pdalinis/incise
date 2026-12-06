import assert from "node:assert/strict";
import test from "node:test";
import { miniCpm5Arguments } from "../extension/minicpm5-arguments.ts";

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
