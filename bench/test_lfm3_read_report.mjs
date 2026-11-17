import assert from "node:assert/strict";
import test from "node:test";
import { readRequest, resolveQuery, exactReport, READ_SUFFIX } from "./lfm3_read_report.ts";

test("query resolution keeps real filters including a value with no matches", () => {
    const entries = [{ heading: "Wiki > Packages", ordinal: 0, columns: ["Name", "Version", "Priority"] }];
    assert.deepEqual(resolveQuery(entries, "Which packages in the Packages table are priority urgent?"),
        { table: { heading: "Wiki > Packages", ordinal: 0 }, filter: { Priority: "urgent" } });
    assert.deepEqual(resolveQuery(entries, "In the Packages table, find the package that is priority low AND at version 2.0.0. What date was it released?"),
        { table: { heading: "Wiki > Packages", ordinal: 0 }, filter: { Version: "2.0.0", Priority: "low" } });
    assert.equal(resolveQuery(entries, "Show the Packages table, perhaps just a few rows."), undefined);
});

test("report preserves raw strings and refuses inconsistent counts", () => {
    const r = { heading: "H", columns: ["A"], rows: [["a \\| b"]], matched: 1, total: 3 };
    assert.deepEqual(exactReport(r), r);
    assert.throws(() => exactReport({ ...r, matched: 2 }), /Invalid/);
    assert.throws(() => exactReport({ ...r, rows: [["x", "y"]] }), /Invalid/);
    assert.deepEqual(exactReport({ ...r, rows: [], matched: 0 }), { ...r, rows: [], matched: 0 });
});

test("only the known read envelope is accepted", () => {
    const frame = `File: \`wiki.md\`\n\nList every component in the Components table with its status and owner.\n\n${READ_SUFFIX}`;
    assert.equal(readRequest(frame)?.path, "wiki.md");
    assert.equal(readRequest(frame + " Extra constraint."), undefined);
    assert.equal(readRequest(frame.replace("List every", "If allowed, list every")), undefined);
});
