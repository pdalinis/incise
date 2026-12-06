import assert from "node:assert/strict";
import test from "node:test";
import { miniCpm5Release, bindMiniCpm5Release } from "../extension/minicpm5-release.ts";

test("a complete release request binds both sections without authored levels or duplicated body", () => {
	const prompt = 'In `changes.md`: Add a new release section for version 8.2.0, dated 2027-02-03, immediately above the [8.1.0] release. Give it a Changed subsection containing the line "- Preserve **literal** content."';
	const request = miniCpm5Release(prompt)!;
	assert.deepEqual(request, { heading: "[8.2.0] - 2027-02-03", anchor: "[8.1.0]", child: "Changed", body: "- Preserve **literal** content." });
	const entries = [{ path: "History > [8.1.0] - 2027-01-01", heading: "[8.1.0] - 2027-01-01" }];
	const bound = bindMiniCpm5Release(request, entries)!;
	assert.deepEqual(bound.operations, [
		{ operation: "section-insert", arguments: { section: entries[0].path, position: "before", heading: request.heading } },
		{ operation: "section-insert", arguments: { section: "History > " + request.heading, position: "last-child", heading: "Changed", text: request.body } },
	]);
	assert.equal(bindMiniCpm5Release(request, []), undefined);
	assert.equal(bindMiniCpm5Release(request, [...entries, { ...entries[0], path: "Archive > " + entries[0].heading }]), undefined);
	assert.equal(bindMiniCpm5Release(request, [...entries, { path: bound.parent, heading: request.heading }]), undefined);
	for (const value of [prompt + " Ask for approval first.", "Only if approved, " + prompt, prompt + " Then remove an older release."]) assert.equal(miniCpm5Release(value), undefined);
});
