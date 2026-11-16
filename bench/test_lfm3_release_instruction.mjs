import assert from "node:assert/strict";
import test from "node:test";
import { correctedReleaseInstruction, OLD_RELEASE_SENTENCE, NEW_RELEASE_SENTENCE } from "./lfm3_release_instruction.ts";

test("only the incorrect release-state sentence changes", () => {
    const before = `All existing system instructions.\n${OLD_RELEASE_SENTENCE} Use the tool once with no arguments.`;
    const after = correctedReleaseInstruction(before);
    assert.equal(after, `All existing system instructions.\n${NEW_RELEASE_SENTENCE} Use the tool once with no arguments.`);
    assert.equal(after.replace(NEW_RELEASE_SENTENCE, OLD_RELEASE_SENTENCE), before);
});

test("missing or duplicate anchors refuse an uncontrolled correction", () => {
    assert.throws(() => correctedReleaseInstruction("other instruction"), /exactly one/);
    assert.throws(() => correctedReleaseInstruction(OLD_RELEASE_SENTENCE.repeat(2)), /exactly one/);
});
