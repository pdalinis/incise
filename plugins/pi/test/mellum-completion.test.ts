import assert from "node:assert/strict";
import test from "node:test";
import { mellumCanFinish, mellumNeedsContinuation } from "../extension/mellum-completion.ts";
import type { ToolSchema } from "../extension/schemas.ts";

const bound: ToolSchema = { name: "section_append_target", description: "Bound operation.",
	parameters: { type: "object", properties: {}, additionalProperties: false } };

test("native completion requires a fully bound argument-free mutation", () => {
	assert.equal(mellumCanFinish("section-append", 'Append "Bring the red notebook." to Journal.', bound), true);
	assert.equal(mellumCanFinish("section-append", 'Append "Bring the red notebook." to Journal.'), false);
	assert.equal(mellumCanFinish("section-replace-body", 'Replace the section body.', {
		...bound, parameters: { type: "object", properties: { body: { type: "string" } }, required: ["body"] },
	}), false);
	assert.equal(mellumCanFinish("section-append", 'Append a sentence.', {
		...bound, parameters: { type: "object", properties: {}, additionalProperties: true },
	}), false);
});

test("compound edits and requested follow-up inspection cannot finish at the first operation", () => {
	for (const prompt of [
		'Append "Scope agreed." to Beacon, then mark the task done.',
		'Rename Beacon to Harbor and append "Scope agreed." to it.',
		'Complete both edits: rename Beacon and change draft.',
		'Append "Scope agreed." to Beacon. Also explain the change.',
		'Append "Scope agreed." to Beacon and verify the resulting section.',
		'First read the note, append "Scope agreed." to Beacon, and show the result.',
	]) assert.equal(mellumCanFinish("section-append", prompt, bound), false, prompt);
});

test("literal payload words do not invent a follow-up task", () => {
	for (const prompt of [
		'Append "Then inspect both samples." to Journal.',
		'Append “Verify and report both readings.” to Journal.',
		"Append 'Check both batteries.' to Journal.",
	]) assert.equal(mellumCanFinish("section-append", prompt, bound), true, prompt);
});

test("read and approval capabilities retain their existing completion behavior", () => {
	for (const kind of ["table-query", "condition-result", "approval-request", "list-inspection"] as const)
		assert.equal(mellumCanFinish(kind, "Use the prepared capability.", bound), false);
});

test("explicit approval and an inspected false prerequisite can finish with their native factual result", () => {
	assert.equal(mellumCanFinish("approval-request",
		'Before adding "Bring binoculars." to Journal, ask for my approval and wait. Do not edit yet.'), true);
	assert.equal(mellumCanFinish("condition-result",
		'If a heading named "Travel" exists, append "Pack a compass." to it. Otherwise report that it is absent and make no changes.'), true);
	assert.equal(mellumCanFinish("approval-request", 'Show the preview, then ask for approval.'), false);
	assert.equal(mellumCanFinish("condition-result", 'If the file is ready, edit it.'), false);
	assert.equal(mellumCanFinish("condition-result", 'If a heading named "Travel" exists, append "Ready". Also count all tasks.'), false);
	assert.equal(mellumCanFinish("section-append", 'If a heading named "Travel" exists, append "Pack a compass." to it. Otherwise report that it is absent and make no changes.', bound), true);
	assert.equal(mellumCanFinish("condition-result", 'If a heading named "Travel" exists, append "Ready." to it. Otherwise schedule a reminder.'), false);
});

test("resolved ambiguous rename can finish only the completely owned clarification request", () => {
	const prompt = 'Rename the Notes section to "Observations". If more than one section matches, ask me which one; do not guess.';
	assert.equal(mellumCanFinish("section-clarification", prompt), true);
	assert.equal(mellumCanFinish("section-clarification", prompt + ' Also show all tasks.'), false);
});

test("compound requests remain available for all requested edits and answers", () => {
	assert.equal(mellumNeedsContinuation('Mark "Pay library fee" done, then set visits to 7.'), true);
	assert.equal(mellumNeedsContinuation('Rename Beacon and append "Scope agreed." to it.'), true);
	assert.equal(mellumNeedsContinuation('Append "Scope agreed." and show the resulting section.'), true);
	assert.equal(mellumNeedsContinuation('Append "Then inspect both samples." to Journal.'), false);
	assert.equal(mellumNeedsContinuation('Add "Read and report both values" to the task list.'), false);
	assert.equal(mellumNeedsContinuation('Rename Journal to Visits.\n\nAppend "Arrived." to Visits.'), true);
	assert.equal(mellumNeedsContinuation('In `note.md`: Set version to "0.5.0".\n\nSet released to "2026-09-12".'), true);
	assert.equal(mellumNeedsContinuation('Append "Arrived." to Visits. Ensure its links are valid.'), true);
	assert.equal(mellumNeedsContinuation('Sections in `note.md`:\n  Journal (body)\n\nAppend "Arrived." to Journal.'), false);
});
