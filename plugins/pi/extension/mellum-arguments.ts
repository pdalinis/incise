import { typedLiteralRemedy } from "./mellum-typed.ts";

function instructionText(prompt: string): string {
	return prompt.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, " ");
}

/** A section append cannot change the state of an existing task checkbox. */
export function mellumCheckboxAppendRemedy(prompt: string, toolName: string, args: Record<string, unknown>): string | undefined {
	if (toolName !== "section_edit" || args.action !== "append" || typeof args.text !== "string") return;
	const payload = args.text.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ");
	if (!/^[ \t]*(?:[-+*]|\d+[.)])\s+\[[ xX]\](?:\s|$)/m.test(payload)) return;
	const instructions = instructionText(prompt);
	if (!/\b(?:check|uncheck|complete|finish|tick|untick)\b/i.test(instructions) &&
		!/\b(?:mark|set|make|change|clear)\b[^.!?;\r\n]*\b(?:done|complete|completed|pending|checked|unchecked|checkmark|checkbox)\b/i.test(instructions)) return;
	return "A section append cannot change an existing task checkbox; it creates a separate item and may lose its nesting. " +
		"Inspect with md_lists and list_get, then use list_edit action set-checked with the existing item's exact match " +
		"and requested checked boolean. This call was not executed.";
}

/** Reject known cross-operation mistakes before an Incise mutation is attempted. */
export function mellumArgumentRemedy(prompt: string, toolName: string, args: Record<string, unknown>): string | undefined {
	const typed = typedLiteralRemedy(prompt, toolName, args);
	if (typed) return typed;
	const checkbox = mellumCheckboxAppendRemedy(prompt, toolName, args);
	if (checkbox) return checkbox;
	const instructions = instructionText(prompt);
	if (["edit", "patch", "write", "write_file"].includes(toolName) && /\.(?:md|markdown)$/i.test(String(args.path ?? args.file_path ?? ""))) {
		for (const action of instructions.matchAll(/\b(?:replace|rewrite|overwrite|clear|empty)\b/gi)) {
			if (/\b(?:do\s+not|don't|never)\s*$/i.test(instructions.slice(0, action.index))) continue;
			const clause = instructions.slice(action.index! + action[0].length).split(/[.!?;\n]/, 1)[0];
			if (/\b(?:body|contents?)\b.*\b(?:under|beneath|section|heading)\b/i.test(clause) ||
				/\b(?:section|heading)\b.*\b(?:body|contents?)\b/i.test(clause)) {
				return "This request replaces a section body. Use md_outline and section_edit action replace-body " +
					"with overwrite=true for a nonempty body. The semantic operation preserves descendants. " +
					"A generic paragraph edit does not perform this request through the required structured interface. This call was not executed.";
			}
		}
	}
	if (toolName !== "section_edit") return;
	if (args.action === "replace-body") {
		let authorized = false;
		for (const action of instructions.matchAll(/\b(?:replace|rewrite|overwrite|revise|reset|clear|empty)\b/gi)) {
			if (/\b(?:do\s+not|don['’]t|never|without|avoid)\s*(?:\w+\s+){0,2}$/i.test(instructions.slice(0,action.index))) continue;
			const clause = instructions.slice(action.index! + action[0].length).split(/[.!?;\n]/,1)[0];
			if (/\b(?:body|contents?|description|prose)\b/i.test(clause)) authorized = true;
		}
		if (!authorized) return "Replacing an entire section body requires an explicit request to replace, rewrite or clear that body. " +
			"Use md_lists and list_get, then list_edit for an existing list item, or md_tables and table_edit for a table. " +
			"Use section_edit append or insert for a requested addition. This call was not executed.";
		const body = String(args.text ?? args.body ?? "").replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g," ");
		if (/^ {0,3}#{1,6}(?:[ \t]|$)/m.test(body) || /^[^\n]+\n {0,3}(?:=+|-+)[ \t]*$/m.test(body)) {
			return "A section's own-body replacement cannot contain a heading: that would create or duplicate section structure. " +
				"Pass only the requested body text, without its heading. Use section_edit insert for a new section. This call was not executed.";
		}
	}
	if (args.action === "append" && /\b(?:add|insert)\b[^\n]*\bafter\b/i.test(instructions) &&
		/^(?:[-+*]\s|\d+[.)]\s)/.test(String(args.text ?? "").trimStart())) {
		return "The request inserts an item relative to an existing item. Use list_edit action add-item with the exact anchor in after " +
			"and item content in text, without bullet or checkbox markers. Inspect the list address with md_lists. " +
			"Section append would place the text outside the requested list position. This call was not executed.";
	}
	const child = /\b(?:create|add|insert)\s+(?:(?:a|an|the|new|final|first|last|nested)\s+)*(?:child\s+(?:section|heading)|subsection)\b/i.test(instructions);
	if (child && args.action === "insert" && args.position === undefined) {
		return "Creating a child section requires an explicit position. Use first-child or last-child relative to " +
			"the existing parent in section.heading; before and after create siblings of the addressed section. " +
			"Put the new section's name in new_heading and its own text in body. This call was not executed.";
	}
	return undefined;
}
