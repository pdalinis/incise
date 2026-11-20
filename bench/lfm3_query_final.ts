/** Benchmark-only completion gate around the unchanged integrated package. */
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import packaged from "./lfm3_package_extension.ts";

export class QueryCompletionGate {
	private enabled: boolean;
	private hidden = false;
	private completed = false;
	private epoch = 0;
	constructor(enabled: boolean) { this.enabled = enabled; }
	get token(): number { return this.epoch; }

	begin(names: string[]): string[] {
		this.epoch += 1;
		this.completed = false;
		const restored = this.hidden ? [...new Set([...names, "read"])] : names;
		this.hidden = false;
		return restored;
	}

	activate(names: string[]): string[] {
		if (!this.enabled || !this.completed) return names;
		if (names.includes("read")) this.hidden = true;
		return names.filter(name => name !== "read");
	}

	succeed(token: number, names: string[]): string[] {
		if (token !== this.epoch || !this.enabled) return names;
		this.completed = true;
		return this.activate(names);
	}
}

export default async function extension(pi: ExtensionAPI) {
	const gate = new QueryCompletionGate(process.env.INCISE_LFM3_QUERY_FINAL === "1");
	pi.on("before_agent_start", () => { pi.setActiveTools(gate.begin(pi.getActiveTools())); });
	const wrapped = new Proxy(pi, {
		get(target, property) {
			if (property === "setActiveTools") return (names: string[]) => target.setActiveTools(gate.activate(names));
			if (property === "registerTool") return (definition: any) => {
				if (definition.name !== "table_query") return target.registerTool(definition);
				return target.registerTool({ ...definition,
					async execute(id: string, params: any, ...rest: any[]) {
						const token = gate.token;
						const result = await definition.execute(id, params, ...rest);
						if (result?.details?.validated && result.details.hostComputed) {
							target.setActiveTools(gate.succeed(token, target.getActiveTools()));
						}
						return result;
					},
				});
			};
			const value = Reflect.get(target, property);
			return typeof value === "function" ? value.bind(target) : value;
		},
	});
	await packaged(wrapped);
}
