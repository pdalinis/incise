import assert from "node:assert/strict";
import test from "node:test";
import { miniCpm5Delete, bindMiniCpm5Delete, miniCpm5DeleteRefusal } from "../extension/minicpm5-sections.ts";

test("scoped deletion owns the requested child and a disjoint preservation address", () => {
	const prompt = 'In `notes.md`: Delete the Solaris section under Setup, including everything in that section. Keep Upgrade > Solaris.';
	const request = miniCpm5Delete(prompt)!;
	assert.deepEqual(request, { target: "Setup > Solaris", preserve: "Upgrade > Solaris" });
	const entries = ["Notebook", "Notebook > Setup", "Notebook > Setup > Solaris", "Notebook > Upgrade", "Notebook > Upgrade > Solaris"].map(path => ({ path }));
	assert.deepEqual(bindMiniCpm5Delete(request, entries), { target: "Notebook > Setup > Solaris", preserve: "Notebook > Upgrade > Solaris" });
	assert.equal(bindMiniCpm5Delete(request, [...entries, entries[2]]), undefined);
	assert.equal(bindMiniCpm5Delete({ ...request, preserve: "Setup" }, entries), undefined);
	assert(miniCpm5DeleteRefusal(prompt, "section_delete", { section: { heading: "Setup" }, subtree: true }));
	assert(miniCpm5DeleteRefusal(prompt, "section_delete", { section: { heading: request.target, ordinal: 1 }, subtree: true }));
	assert(miniCpm5DeleteRefusal(prompt, "bash", { command: "remove-file" }));
	assert.equal(miniCpm5DeleteRefusal(prompt, "section_delete", { section: { heading: "Notebook > Setup > Solaris" }, subtree: true }), undefined);
	assert.equal(miniCpm5DeleteRefusal(prompt, "section_delete_target", {}), undefined);
	assert.equal(miniCpm5Delete(prompt + " Then change another file."), undefined);
});
