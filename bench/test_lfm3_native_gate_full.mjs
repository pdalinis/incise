import assert from "node:assert/strict";
import test from "node:test";
import { NativeWriteGate } from "./lfm3_native_gate_full.ts";

test("gate removes only native writes after a resolved route is activated", () => {
    const gate = new NativeWriteGate(true);
    assert.deepEqual(gate.activate(["read", "edit", "write", "list_edit"]), ["read", "edit", "write", "list_edit"]);
    assert.deepEqual(gate.activate(["read", "edit", "write", "list_append_target"]), ["read", "list_append_target"]);
    assert.deepEqual(gate.activate(["read", "edit", "write"]), ["read"]);
});

test("unsupported subsequent requests recover the original native tools", () => {
    const gate = new NativeWriteGate(true);
    gate.activate(["read", "edit", "write", "section_rename_target"]);
    const restored = gate.reset(["read"]);
    assert.deepEqual(restored, ["read", "edit", "write"]);
    assert.deepEqual(gate.activate([...restored, "section_edit"]), ["read", "edit", "write", "section_edit"]);
    // Never invent a tool that was not originally present.
    const partial = new NativeWriteGate(true);
    partial.activate(["read", "edit", "list_append_target"]);
    assert.deepEqual(partial.reset(["read"]), ["read", "edit"]);
});

test("control retains the same tools before and after a resolved route", () => {
    const gate = new NativeWriteGate(false);
    const names = ["read", "edit", "write", "frontmatter_clear"];
    assert.deepEqual(gate.activate(names), names);
    assert.deepEqual(gate.activate(["read", "edit", "write"]), ["read", "edit", "write"]);
});
