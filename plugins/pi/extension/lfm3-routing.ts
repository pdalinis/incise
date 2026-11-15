/** Parse only the known file/task/preservation envelope, for routing alone. */
export function lfm3RoutingPrompt(prompt: string): string | undefined {
	if (!/^\s*File:/i.test(prompt)) return prompt;
	const match = prompt.match(
		/^File: `([^`\r\n]+\.md)`\r?\n\r?\n([^\r\n]+)\r?\n\r?\nMake only the requested change\. Preserve all other file content and formatting\.$/,
	);
	if (!match) return undefined;
	const [, path, instruction] = match;
	// Leave conditional or negative requests on the standard surface rather
	// than allowing a narrow positive intent matcher to discard a constraint.
	if (/\b(?:do\s+not|don't|must\s+not|unless|except|instead|if|when|provided)\b/i.test(instruction)) {
		return undefined;
	}
	return `In \`${path}\`, ${instruction}`;
}
