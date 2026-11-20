import assert from "node:assert/strict";
import test from "node:test";
import { PendingReadGate } from "../extension/lfm3-pending-read.ts";
import { ROUTED_TOOL_NAMES } from "../extension/safe-routed.ts";

test("every bound route withholds read, preserves foreign tools and restores read after success", () => {
	for (const name of ROUTED_TOOL_NAMES) {
		const gate = new PendingReadGate(true);
		assert.deepEqual(gate.activate(["read", "foreign", name]), ["foreign", name]);
		assert.deepEqual(gate.activate(["foreign", name]), ["foreign", name]);
		assert.deepEqual(gate.activate(["foreign"]), ["foreign", "read"]);
		assert.deepEqual(gate.activate(["read", "foreign"]), ["read", "foreign"]);
	}
});

test("abandoning a pending route restores a present read and preserves ordinary fallback", () => {
	const gate = new PendingReadGate(true);
	gate.activate(["read", "table_query"]);
	assert.deepEqual(gate.reset(["table_query"]), ["table_query", "read"]);
	assert.deepEqual(gate.activate(["read", "edit", "write", "table_get"]), ["read", "edit", "write", "table_get"]);
	const absent = new PendingReadGate(true);
	assert.deepEqual(absent.activate(["table_query"]), ["table_query"]);
	assert.deepEqual(absent.reset([]), []);
	assert.deepEqual(absent.activate([]), []);
});

test("disabled gate preserves the original lists exactly", () => {
	const gate = new PendingReadGate(false);
	const names = ["read", "foreign", "table_query"];
	assert.equal(gate.activate(names), names);
	assert.equal(gate.reset(names), names);
});
