import { typedLiteralRemedy } from "./mellum-typed.ts";

function instructionText(prompt: string): string {
	return prompt.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, " ");
}

/** Quoted item content is data, not a request to create a task checkbox. */
export function mellumTaskInsertionRequested(prompt: string): boolean {
	const text = instructionText(prompt);
	return [...text.matchAll(/\b(?:task|todo|checkbox|checked|unchecked|pending|done)\b/gi)].some(match =>
		!/\b(?:do\s+not|don['’]t|never|without|not|no)\s+(?:\w+\s+){0,3}$/i.test(text.slice(0,match.index)));
}

/** The fallback inserter owns one plain item, never a reconstructed list. */
export function mellumItemPayloadRemedy(args: Record<string,unknown>): string | undefined {
	if (typeof args.text !== "string") return;
	if (/[\r\n]/.test(args.text) || /^\s*(?:[-+*]|\d+[.)])\s+/.test(args.text) || /^\s*\[[ xX]\](?:\s|$)/.test(args.text))
		return "This Mellum fallback insertion accepts one unmarked line of new item content. Do not include existing items, list numbering, bullets or checkbox markers. Use one list_add_item call per requested new item; set checked separately as an argument when needed. No edit was attempted.";
}

function operationAuthorization(prompt: string, name: string, args: Record<string,unknown>): string | undefined {
	const text = instructionText(prompt);
	const adding = /\b(?:add|append|insert|create|recreate|reinsert|restore|duplicate|copy)\b/i.test(text);
	const removing = /\b(?:remove|delete|drop|erase|discard)\b/i.test(text);
	const state = /\b(?:check|uncheck|tick|untick)\b|\b(?:mark|set|make|clear)\b[^.!?;\n]*\b(?:done|pending|checked|unchecked|tick|checkmark|checkbox)\b/i.test(text);
	// A positive request to place a plain item treats its unquoted name as data.
	const plainInsertion = [...text.matchAll(/\b(?:place|put)\s+(?:(?:the|a|an)\s+)?(?:new\s+)?plain\s+(?:list\s+)?item\b/gi)].some(match =>
		!/\b(?:do\s+not|don['’]t|never|without|avoid|not)\s+(?:\w+\s+){0,2}$/i.test(text.slice(0,match.index)));
	if (name === "list_edit" && plainInsertion && !removing && args.action === "remove-item")
		return "This request adds an item and does not request removing an existing item. Do not undo the requested insertion. Use list_add_item for the addition and report its actual result. This call was not executed.";
	if (name === "list_edit" && state && !plainInsertion && !adding && !removing && ["add-item","remove-item"].includes(String(args.action)))
		return "The request changes an existing checkbox state. Use list_set_checked with the exact existing item and requested checked boolean; adding or removing an item would be a different edit. This call was not executed.";
	const replacement = /\b(?:replace|rewrite|overwrite|revise|update|change|set|clear)\b/i.test(text);
	const positive = (verbs: string) => [...text.matchAll(new RegExp(`\\b(?:${verbs})\\b`, "gi"))].some(match =>
		!/\b(?:do\s+not|don['’]t|never|without|avoid|not)\s+(?:\w+\s+){0,2}$/i.test(text.slice(0,match.index)));
	if (name === "list_edit" && args.action === "remove-item" && (plainInsertion || positive("add|append|insert|create|recreate|reinsert|restore|duplicate|copy")) &&
		!positive("remove|delete|drop|erase|discard") && !replacement)
		return "This request adds an item and does not request removing an existing item. Do not undo the requested insertion. Use list_add_item for the addition and report its actual result. This call was not executed.";
	if (name === "list_edit" && args.action === "add-item" && removing && !adding && !replacement &&
		!/\b(?:word|phrase|text|character|spelling|substring)\b/i.test(text))
		return "This request removes existing content and does not request a new list item. Use list_remove_item with the actual existing item text. This call was not executed.";
	if (name === "table_edit" && args.action !== "delete-row" && removing && /\brows?\b/i.test(text) &&
		!adding && !replacement && !/\b(?:cell|column|field|value|text|word)\b/i.test(text))
		return "This request removes a whole table row. Use table_delete_row with the actual table and row selector; blanking or renaming a cell does not remove the row. This call was not executed.";
	if (name === "section_edit" && args.action !== "set-level" && /\b(?:raise|lower|promote|demote)\b/i.test(text) &&
		/\b(?:heading|level)\b/i.test(text) && !adding && !removing &&
		!/\b(?:rename|retitle|name|title|label|replace|rewrite)\b/i.test(text))
		return "This request changes heading levels. Use section_set_level with the actual section and requested level; renaming or replacing the heading text does not change its level. This call was not executed.";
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
	const authorization = operationAuthorization(prompt,toolName,args);
	if (authorization) return authorization;
	if (toolName === "list_edit" && args.action === "add-item") {
		const payload = mellumItemPayloadRemedy(args);
		if (payload) return payload;
	}
	const typed = typedLiteralRemedy(prompt, toolName, args);
	if (typed) return typed;
	const checkbox = mellumCheckboxAppendRemedy(prompt, toolName, args);
	if (checkbox) return checkbox;
	const instructions = instructionText(prompt);
	if (["edit", "patch", "write", "write_file"].includes(toolName) && /\.(?:md|markdown)$/i.test(String(args.path ?? args.file_path ?? ""))) {
		for (const action of instructions.matchAll(/\b(?:replace|rewrite|overwrite|clear|empty)\b/gi)) {
			if (/\b(?:do\s+not|don't|never)\s*$/i.test(instructions.slice(0, action.index))) continue;
			const clause = instructions.slice(action.index! + action[0].length).split(/[.!?;\n]/, 1)[0];
			if (/\b(?:body|contents?)\b.*\b(?:of|under|beneath|section|heading)\b/i.test(clause) ||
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
			"Use section_delete for whole-section removal, or section_append/section_insert for an addition. This call was not executed.";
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
