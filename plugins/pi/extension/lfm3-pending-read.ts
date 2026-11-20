/** Read is withheld only while an explicit LFM3 host route is pending. */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { ROUTED_TOOL_NAMES } from "./safe-routed.ts";

const ROUTES = new Set<string>(ROUTED_TOOL_NAMES);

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

export function withPendingReadGate(pi: ExtensionAPI): ExtensionAPI {
	const gate = new PendingReadGate(true);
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
	return wrapped;
}
