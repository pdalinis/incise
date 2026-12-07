import { realpathSync, statSync } from "node:fs";
import { isAbsolute, relative, resolve } from "node:path";

/** Read-only hints for explicitly named existing code files inside this project. */
export function miniCpm5ExistingCodePaths(prompt: string, cwd: string): string {
	const instructions = prompt.replace(/"[^"\n]*"|“[^”\n]*”/g, " ");
	const names = new Set([...instructions.matchAll(/`([A-Za-z0-9_@./-]+\.(?:py|tsx?|jsx?|rs|go|java|json|ya?ml|toml|sh|cpp|c|h))`/gi)].map(match => match[1]));
	const found: Record<string, string> = {};
	for (const name of names) {
		if (isAbsolute(name)) continue;
		try {
			const root = realpathSync(cwd), path = realpathSync(resolve(root, name)), rel = relative(root, path);
			if (rel === ".." || rel.startsWith("../") || isAbsolute(rel) || !statSync(path).isFile()) continue;
			found[name] = path;
		} catch { /* Missing or unavailable paths supply no observation. */ }
	}
	return Object.keys(found).length ? "Incise observed these explicitly named code files at their project-relative paths: " + JSON.stringify(found) + ". Use these existing absolute paths for native code tools; no search is needed to locate these files. This observation did not edit or execute them." : "";
}
