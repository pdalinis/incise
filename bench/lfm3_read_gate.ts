/** Benchmark-only read exposure around the unchanged frozen package. */
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import packaged from "./lfm3_package_extension.ts";

const ROUTES = new Set([
	"section_rename_target", "section_replace_target", "section_insert_target",
	"section_append_target", "section_delete_target", "section_set_level_target",
	"frontmatter_clear", "frontmatter_set_string", "frontmatter_set_integer",
	"frontmatter_set_boolean", "frontmatter_create_target", "frontmatter_delete_target",
	"frontmatter_release_target", "list_remove_target", "list_append_target",
	"list_set_checked_target", "table_add_row_target", "table_delete_row_target",
	"table_update_cell_target", "table_query",
]);

export class PendingReadGate {
	private hidden = false;
	private enabled: boolean;
	constructor(enabled: boolean) { this.enabled = enabled; }

	activate(names: string[]): string[] {
		if (!this.enabled) return names;
		if (names.some(name => ROUTES.has(name))) {
			if (names.includes("read")) this.hidden = true;
			return names.filter(name => name !== "read");
		}
		return this.reset(names);
	}

	reset(names: string[]): string[] {
		const restored = this.hidden ? [...new Set([...names, "read"])] : names;
		this.hidden = false;
		return restored;
	}
}

export default async function extension(pi: ExtensionAPI) {
	const gate = new PendingReadGate(process.env.INCISE_LFM3_HIDE_PENDING_READ === "1");
	pi.on("before_agent_start", () => {
		pi.setActiveTools(gate.reset(pi.getActiveTools()));
	});
	const wrapped = new Proxy(pi, {
		get(target, property) {
			if (property === "setActiveTools") return (names: string[]) => target.setActiveTools(gate.activate(names));
			const value = Reflect.get(target, property);
			return typeof value === "function" ? value.bind(target) : value;
		},
	});
	await packaged(wrapped);
}
