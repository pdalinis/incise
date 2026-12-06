/** Encode literal table pipes once; preserve already escaped Markdown pipes. */
export function miniCpm5Arguments(name: string, input: Record<string, unknown>): Record<string, unknown> {
	const encode = (value: unknown): unknown => typeof value === "string"
		? value.replace(/(\\*)\|/g, (match, slashes: string) => slashes.length % 2 ? match : `${slashes}\\|`) : value;
	if (name === "table_update_cell" || name === "table_edit" && input.action === "update-cell") return { ...input, value: encode(input.value) };
	if (name === "table_add_row" || name === "table_edit" && input.action === "add-row") {
		const values = input.values;
		return { ...input, values: Array.isArray(values) ? values.map(encode) :
			values && typeof values === "object" ? Object.fromEntries(Object.entries(values).map(([key,value]) => [key,encode(value)])) : values };
	}
	return input;
}
