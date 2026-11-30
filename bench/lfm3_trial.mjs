#!/usr/bin/env node
import { readFileSync } from "node:fs";
import { createSession, ideal, run } from "./pi_trial.mjs";

const request = JSON.parse(readFileSync(0, "utf8"));
const session = await createSession(request);
try {
	let result;
	if (request.mode === "probe") {
		result = {
			activeTools: session.getActiveToolNames(),
			systemPrompt: session.systemPrompt,
			tools: request.tools.map((name) => {
				const tool = session.getToolDefinition(name);
				if (!tool) throw new Error(`missing benchmark tool: ${name}`);
				return { name, description: tool.description, parameters: tool.parameters,
					promptSnippet: tool.promptSnippet, promptGuidelines: tool.promptGuidelines };
			}),
		};
	} else if (request.mode === "ideal") result = await ideal(request, session);
	else if (request.mode === "run") result = await run(request, session);
	else throw new Error(`unknown mode: ${request.mode}`);
	process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify(result)}\n`);
} finally {
	session.dispose();
}
