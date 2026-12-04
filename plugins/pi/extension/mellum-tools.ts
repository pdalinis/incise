import type { ToolSchema } from "./schemas.ts";

// The base schemas remain the measured CLI contract. This explicit-model menu
// removes action multiplexing while forwarding the same arguments to Incise.
const OPERATIONS = [
	["table_add_row", "table_edit", "add-row", ["table", "values", "position"], ["table", "values"], "Add one row to an existing Markdown table. Preserve every other row."],
	["table_update_cell", "table_edit", "update-cell", ["table", "where", "column", "value"], ["table", "where", "column", "value"], "Update one cell in the uniquely matching table row. Copy column names and row values from Incise readers."],
	["table_delete_row", "table_edit", "delete-row", ["table", "where"], ["table", "where"], "Delete only the uniquely matching row from an existing Markdown table."],
	["table_realign", "table_edit", "realign", ["table"], ["table"], "Reformat padding across the whole selected table. Use only when the user requests realignment."],
	["list_add_item", "list_edit", "add-item", ["list", "text", "after", "position", "checked"], ["list", "text"], "Add one item to an existing list. For relative placement and nesting, copy the exact existing item text into after. Omit bullet and checkbox markers from text."],
	["list_remove_item", "list_edit", "remove-item", ["list", "match"], ["list", "match"], "Remove one existing list item by its exact text, preserving unrelated items."],
	["list_set_checked", "list_edit", "set-checked", ["list", "match", "checked"], ["list", "match", "checked"], "Set one existing task checkbox to the requested boolean state, preserving its nesting."],
	["section_append", "section_edit", "append", ["section", "text"], ["section", "text"], "Append text to the own body of an existing section. Use list_add_item for additions to an existing list. Cannot create a child section."],
	["section_replace_body", "section_edit", "replace-body", ["section", "text", "overwrite"], ["section", "text"], "Replace the entire own body of a section, preserving its descendants. Discards existing body text; requires overwrite=true when nonempty. Use only for an explicit body replacement."],
	["section_insert", "section_edit", "insert", ["section", "position", "new_heading", "body"], ["section", "position", "new_heading", "body"], "Create a new section relative to an existing section. first-child/last-child create children of section; before/after create siblings. Pass body text without the new heading; use an empty body string for a heading without text."],
	["section_delete", "section_edit", "delete", ["section", "subtree"], ["section", "subtree"], "Delete a complete section. Pass subtree=true only when removing all its descendants is intended. Core refuses unsafe deletion without confirmation."],
	["section_rename", "section_edit", "rename", ["section", "new_heading"], ["section", "new_heading"], "Rename one existing section heading, retaining its body and descendants."],
	["section_set_level", "section_edit", "set-level", ["section", "level", "subtree"], ["section", "level"], "Change an existing heading level. Descendants move with it by default; use subtree=false only when explicitly reparenting them."],
	["frontmatter_set", "frontmatter_edit", "set", ["key", "value"], ["key", "value"], "Set one frontmatter key to the requested JSON value. Preserve boolean, integer, string and null types; do not add extra quote characters."],
	["frontmatter_delete", "frontmatter_edit", "delete", ["key"], ["key"], "Remove one frontmatter key and its value without changing other keys or body text."],
] as const;

export interface MellumActionTool {
	schema: ToolSchema;
	baseName: string;
	action: string;
}

export const MELLUM_ACTION_NAMES = OPERATIONS.map(operation => operation[0]);

export function mellumActionTools(measured: readonly ToolSchema[]): MellumActionTool[] {
	return OPERATIONS.map(([name, baseName, action, fields, required, description]) => {
		const base = measured.find(schema => schema.name === baseName);
		const source = base?.parameters.properties as Record<string, unknown> | undefined;
		if (!source || !source.path) throw new Error(`Missing measured schema for ${baseName}`);
		const properties: Record<string, unknown> = { path: structuredClone(source.path) };
		for (const field of fields) {
			if (!(field in source)) throw new Error(`Missing measured ${baseName}.${field}`);
			properties[field] = structuredClone(source[field]);
		}
		if (name === "section_delete") properties.subtree = { type: "boolean",
			description: "Confirm that deletion includes every descendant. Required explicitly; true authorizes complete subtree deletion." };
		return { baseName, action, schema: { name, description, parameters: {
			type: "object", properties, required: ["path", ...required], additionalProperties: false,
		} } };
	});
}

export function mellumBaseCall(name: string, args: Record<string, unknown>): { name: string; args: Record<string, unknown> } | undefined {
	const operation = OPERATIONS.find(item => item[0] === name);
	return operation ? { name: operation[1], args: { ...args, action: operation[2] } } : undefined;
}
