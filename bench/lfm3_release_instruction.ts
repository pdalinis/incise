/** Benchmark-only correction of one inaccurate release-route sentence. */
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import nativeGate from "./lfm3_native_gate.ts";

export const OLD_RELEASE_SENTENCE = "Incise inspected both existing string keys and activated frontmatter_release_target.";
export const NEW_RELEASE_SENTENCE = "Incise verified the existing version string and the absent released key, and activated frontmatter_release_target.";

export function correctedReleaseInstruction(prompt: string): string {
	if (prompt.split(OLD_RELEASE_SENTENCE).length !== 2) throw new Error("Expected exactly one release instruction to correct.");
	return prompt.replace(OLD_RELEASE_SENTENCE, NEW_RELEASE_SENTENCE);
}

export default async function extension(pi: ExtensionAPI) {
	const corrected = process.env.INCISE_LFM3_RELEASE_INSTRUCTION === "corrected";
	const wrapped = new Proxy(pi, {
		get(target, property) {
			if (property === "on") return (name: string, handler: (...args: any[]) => any) => target.on(name as any, async (...args: any[]) => {
				const result = await handler(...args);
				if (corrected && name === "before_agent_start" && typeof result?.systemPrompt === "string" && result.systemPrompt.includes(OLD_RELEASE_SENTENCE)) {
					return { ...result, systemPrompt: correctedReleaseInstruction(result.systemPrompt) };
				}
				return result;
			});
			const value = Reflect.get(target, property);
			return typeof value === "function" ? value.bind(target) : value;
		},
	});
	await nativeGate(wrapped);
}
