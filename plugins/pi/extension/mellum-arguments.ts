import { typedLiteralRemedy } from "./mellum-typed.ts";

/** Reject known cross-operation mistakes before an Incise mutation is attempted. */
export function mellumArgumentRemedy(prompt: string, toolName: string, args: Record<string, unknown>): string | undefined {
	const typed = typedLiteralRemedy(prompt, toolName, args);
	if (typed) return typed;
	if (toolName !== "section_edit") return;
	const instructions = prompt.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, " ");
	if (args.action === "replace-body" && /\b(?:add|insert|append|remove|delete|mark)\b/i.test(instructions) &&
		!/\b(?:replace|rewrite|overwrite|revise)\b/i.test(instructions)) {
		return "This request adds, removes or updates an item; replacing the section body would rewrite unrelated structure. " +
			"Use md_lists and list_edit for an existing list item, or md_tables and table_edit for an existing table. " +
			"Use section_edit append or insert for an explicitly requested section change. This call was not executed.";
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
