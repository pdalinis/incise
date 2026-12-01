export interface PreparedRequestPolicy {
	mode: "read-only" | "standard";
	context: string;
}

/** Preserve prerequisites outside quoted item/heading/code data before preparing an edit. */
export function senseNovaRequestPolicy(prompt: string): PreparedRequestPolicy | undefined {
	const instructions = prompt
		.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, "$1 ");
	const permission = instructions
		.replace(/\b(?:do\s+not|don't|never)\s+(?:ask|wait)\b[^.!?\n]*/gi, " ")
		.replace(/\b(?:no\s+need|you\s+(?:do\s+not|don't)\s+need|you\s+need\s+not)\s+to\s+(?:ask|wait)\b[^.!?\n]*/gi, " ");
	const approval = /\bask(?:\s+me)?\s+(?:for\s+)?(?:approval|confirmation)\b/i.test(permission) ||
		/\b(?:confirm|check)\s+with\s+me\s+before\b/i.test(permission) ||
		/\bwait\s+(?:until|for)\b[^.!?\n]{0,80}\b(?:approve|approval|confirm|confirmation)\b/i.test(permission) ||
		/\b(?:do\s+not|don't|must\s+not)\s+(?:edit|change|add|insert|remove|delete|modify)\b[^.!?\n]{0,100}\buntil\b[^.!?\n]{0,60}\b(?:approve|confirm)\b/i.test(permission);
	if (approval) return {
		mode: "read-only",
		context: "The user requires approval or confirmation before changes. No approval has been provided in this request. " +
			"Ask for that approval and wait; do not perform or claim an edit. Incise mutation tools are withheld for this request. " +
			"Inspect only if needed to ask the question accurately.",
	};
	if (/\b(?:ask(?:\s+me)?\s+(?:which|to\s+clarify)|do\s+not\s+guess|don't\s+guess)\b/i.test(instructions)) return {
		mode: "read-only",
		context: "The user requires clarification rather than guessing a target. Ask the requested clarification and wait. " +
			"Incise mutation tools are withheld for this request. Do not perform or claim an edit.",
	};
	if (/\b(?:do\s+not|don't|must\s+not|never)\s+(?:edit|modify|change|alter)\s+(?:the\s+file|this\s+(?:file|document)|anything)\s*(?:[.!?;]|$)/i.test(instructions) ||
		/\b(?:do\s+not|don't)\s+add,?\s*remove\s+or\s+change\s+anything\s*(?:[.!?;]|$)/i.test(instructions) ||
		/\b(?:do\s+not|don't)\s+(?:edit|modify|change)\s+(?:yet|for\s+now)\b/i.test(instructions)) return {
		mode: "read-only",
		context: "The user explicitly requested inspection without editing. Use only inspection tools and answer the requested question. " +
			"Incise mutation tools are withheld for this request. Do not perform or claim an edit.",
	};
	if (/\b(?:if|unless|until|provided|only\s+when)\b/i.test(instructions)) return {
		mode: "standard",
		context: "The request has a condition that this preparer has not evaluated. No unconditional edit has been prepared. " +
			"Inspect as needed and respect the user's condition before considering any mutation. " +
			"If the condition is false, leave the document unchanged and explain that result.",
	};
	return undefined;
}
