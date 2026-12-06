import assert from "node:assert/strict";
import test from "node:test";
import { realpathSync, mkdtempSync, mkdirSync, writeFileSync, symlinkSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { miniCpm5ExistingCodePaths } from "../extension/minicpm5-code-paths.ts";

test("MiniCPM5 code hints observe existing requested project files without guessing", () => {
	const root = mkdtempSync(join(tmpdir(), "incise-code-path-"));
	try {
		const project = join(root, "project"); mkdirSync(project);
		writeFileSync(join(project, "worker.ts"), "export const value = 3;\n");
		writeFileSync(join(root, "outside.py"), "value = 7\n");
		symlinkSync(join(root, "outside.py"), join(project, "linked.py"));
		const result = miniCpm5ExistingCodePaths('In `manual.md`, update metadata. Edit `worker.ts`.', project);
		assert.match(result, /worker\.ts/);
		assert(result.includes(realpathSync(join(project, "worker.ts"))));
		for (const prompt of ['Append "worker.ts" to Notes.', 'Append "`worker.ts`" to Notes.', 'Edit `missing.py`.', 'Edit `../outside.py`.', 'Edit `linked.py`.', 'Update `manual.md`.']) assert.equal(miniCpm5ExistingCodePaths(prompt, project), "");
	} finally { rmSync(root, { recursive: true, force: true }); }
});
