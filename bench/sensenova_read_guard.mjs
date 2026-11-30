import { realpath } from "node:fs/promises";
import { resolveReadPathAsync } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/core/tools/path-utils.js";

// Evaluation isolation only; ordinary Pi read behavior is unchanged inside the fixture.
export default async function readGuard(pi) {
	const allowed = await realpath(process.env.SENSENOVA_ALLOWED_READ);
	pi.on("tool_call", async (event, ctx) => {
		if (event.toolName !== "read") return;
		const value = event.input?.path;
		const refusal = { block: true, reason: "This benchmark permits read-back only from the current task fixture." };
		if (typeof value !== "string") return refusal;
		const resolved = await resolveReadPathAsync(value, ctx.cwd);
		const target = await realpath(resolved).catch(() => resolved);
		if (target !== allowed) return refusal;
	});
}
