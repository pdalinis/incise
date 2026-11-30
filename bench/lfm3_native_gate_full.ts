/** Benchmark-only write-tool exposure control around the unchanged profile. */
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import confinedIncise from "./lfm3_extension.ts";

const ROUTES = new Set([
		"section_rename_target", "section_replace_target", "section_insert_target",
		"section_append_target", "section_delete_target", "section_set_level_target",
		"frontmatter_clear", "frontmatter_set_string", "frontmatter_set_integer",
		"frontmatter_set_boolean", "frontmatter_create_target", "frontmatter_delete_target",
		"frontmatter_release_target", "list_remove_target",
		"list_append_target", "list_set_checked_target",
		"table_add_row_target", "table_delete_row_target", "table_update_cell_target",
		"table_query",
	]);

export class NativeWriteGate {
	private routed = false;
	private blocked = new Set<string>();
	private enabled: boolean;
	constructor(enabled: boolean) { this.enabled = enabled; }

	activate(names: string[]): string[] {
		if (names.some(name => ROUTES.has(name))) this.routed = true;
		if (!this.enabled || !this.routed) return names;
		return names.filter(name => {
			if (name !== "edit" && name !== "write") return true;
			this.blocked.add(name);
			return false;
		});
	}

	reset(names: string[]): string[] {
		const restored = [...new Set([...names, ...this.blocked])];
		this.routed = false;
		this.blocked.clear();
		return restored;
	}
}

export default async function extension(pi: ExtensionAPI) {
	const gate = new NativeWriteGate(process.env.INCISE_LFM3_HIDE_NATIVE_WRITES === "1");
	// Register before Incise's handlers. Restore tools hidden on the preceding
	// request before the profile resolves a new route or its standard fallback.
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
	await confinedIncise(wrapped);
}
