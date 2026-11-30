/** Copy-only filesystem and process boundary for the real-document pilot. */
import { createHash, randomUUID } from "node:crypto";
import { execFile } from "node:child_process";
import { lstat, mkdir, readFile, readdir, realpath, rename, unlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, dirname, isAbsolute, relative, resolve, sep } from "node:path";
import { promisify } from "node:util";
import type { Exec } from "../plugins/pi/extension/runner.ts";

const execute = promisify(execFile);
export const RUNTIME_MARKER = ".incise-wiki-runtime.json";
const inside = (path: string, root: string) => {
	const rel = relative(root, path);
	return !rel || (!isAbsolute(rel) && rel.split(sep)[0] !== "..");
};
const sha = (bytes: Buffer) => createHash("sha256").update(bytes).digest("hex");
const knownRead = new Set(["tables", "lists", "outline", "rows", "items", "keys", "check"]);

async function temporaryRoot(root: string): Promise<string> {
	const canonical = await realpath(root);
	const candidates = [await realpath(tmpdir()), await realpath("/tmp").catch(() => "")].filter(Boolean);
	if (!candidates.some(p => canonical !== p && inside(canonical, p))) throw new Error("Wiki pilot requires a temporary copied runtime, outside the live wiki and repository.");
	return canonical;
}

/** Trusted preparation only; this function is never exposed as an agent tool. */
export async function markWikiCopy(cwd: string): Promise<void> {
	const root = await temporaryRoot(cwd);
	await writeFile(resolve(dirname(root), RUNTIME_MARKER), JSON.stringify({ schema_version: 1, root }) + "\n", { flag: "wx", mode: 0o600 });
}

export function fileGlob(pattern: string): RegExp {
	if (!pattern || pattern.length > 200 || /[\x00-\x1f\\]/.test(pattern)) throw new Error("Use a filename glob of at most 200 characters; only * and ? are wildcards.");
	let expression = "";
	for (let i = 0; i < pattern.length; i++) {
		const c = pattern[i];
		if (c === "*" && pattern[i + 1] === "*") {
			i++;
			if (pattern[i + 1] === "/") { i++; expression += "(?:.*/)?"; }
			else expression += ".*";
		} else if (c === "*") expression += "[^/]*";
		else if (c === "?") expression += "[^/]";
		else expression += c.replace(/[.+^${}()|[\]\\]/g, "\\$&");
	}
	return new RegExp(`^${expression}$`, "iu");
}

export class WikiBoundary {
	readonly root: string;
	readonly audit: Array<{ operation: string; path?: string; allowed: boolean; reason?: string }> = [];
	readonly checks: unknown[] = [];
	private binary: string;
	private editHashes = new Map<string, string>();
	private constructor(root: string, binary: string) { this.root = root; this.binary = binary; }
	static async open(cwd: string, binary: string): Promise<WikiBoundary> {
		const root = await temporaryRoot(cwd);
		const marker = resolve(dirname(root), RUNTIME_MARKER);
		const info = await lstat(marker);
		if (!info.isFile() || info.isSymbolicLink() || (info.mode & 0o077) || (process.getuid && info.uid !== process.getuid())) throw new Error("Wiki runtime marker must be an owner-only regular file.");
		const data = JSON.parse(await readFile(marker, "utf8"));
		if (data.schema_version !== 1 || data.root !== root) throw new Error("Wiki runtime marker does not match this copied root.");
		return new WikiBoundary(root, await realpath(binary));
	}

	async path(raw: string, mode: "read" | "new" | "directory" = "read"): Promise<string> {
		try {
			if (typeof raw !== "string" || !raw || /[\x00-\x1f\\]/.test(raw)) throw new Error("Supply a normal Markdown path inside the copied wiki.");
			const absolute = resolve(this.root, raw.startsWith("@") ? raw.slice(1) : raw);
			const rel = relative(this.root, absolute);
			if (!inside(absolute, this.root) || (mode !== "directory" && (!rel || !/\.md$/i.test(absolute))) || rel.split(sep).some(p => p.startsWith("."))) throw new Error("Only non-hidden Markdown files inside the copied wiki are accessible.");
			let current = this.root;
			const parts = rel ? rel.split(sep) : [];
			let finalExists = true;
			for (let i = 0; i < parts.length; i++) {
				current = resolve(current, parts[i]);
				const info = await lstat(current).catch((e: NodeJS.ErrnoException) => {
					if (e.code === "ENOENT" && mode !== "read") return undefined;
					throw e;
				});
				if (!info) { finalExists = false; continue; }
				if (info.isSymbolicLink()) throw new Error("Symlink traversal is refused in the copied wiki.");
				if (i < parts.length - 1 || mode === "directory") {
					if (!info.isDirectory()) throw new Error("A path ancestor is not a directory.");
				} else if (!info.isFile()) throw new Error("Only regular Markdown files are accessible.");
			}
			if (mode === "new" && finalExists) throw new Error("write creates new wiki files only. Use semantic Incise tools for existing structures or edit for a prose correction.");
			this.audit.push({ operation: `path:${mode}`, path: rel, allowed: true });
			return absolute;
		} catch (error) {
			this.audit.push({ operation: `path:${mode}`, allowed: false, reason: String(error) });
			throw error;
		}
	}

	async read(raw: string): Promise<Buffer> { return readFile(await this.path(raw)); }
	async readForEdit(raw: string): Promise<Buffer> {
		const path = await this.path(raw), data = await readFile(path);
		this.editHashes.set(path, sha(data)); return data;
	}
	async editWrite(raw: string, content: string): Promise<void> {
		const path = await this.path(raw), expected = this.editHashes.get(path);
		this.editHashes.delete(path);
		if (!expected || sha(await readFile(path)) !== expected) throw new Error("Copied source changed during native edit; read and edit the current text again.");
		const temporary = resolve(dirname(path), `.incise-native-${randomUUID()}`);
		try {
			await writeFile(temporary, content, { flag: "wx", mode: (await lstat(path)).mode & 0o777 });
			await this.path(path);
			if (sha(await readFile(path)) !== expected) throw new Error("Copied source changed before native edit commit.");
			await rename(temporary, path);
		} finally { await unlink(temporary).catch((e: NodeJS.ErrnoException) => { if (e.code !== "ENOENT") throw e; }); }
		await this.check(path);
	}
	async create(raw: string, content: string): Promise<void> { const path = await this.path(raw, "new"); await writeFile(path, content, { flag: "wx", mode: 0o600 }); await this.check(path); }
	async directory(raw: string): Promise<void> { await mkdir(await this.path(raw, "directory"), { recursive: true, mode: 0o700 }); }

	/** No shell or arbitrary executable is available through the extension's exec API. */
	confineExec(original: Exec): Exec {
		return async (command, args, options) => {
			try {
				if (await realpath(command) !== this.binary) throw new Error("The wiki host permits only the pinned Incise executable.");
				const global = JSON.stringify(args);
				if (global === '["--version"]' || global === '["schema"]' || global === '["schema","--profile","safe-small"]') return original(this.binary, args, options);
				if (!(knownRead.has(args[0]) || /^(?:table|list|section|frontmatter)-[a-z-]+$/.test(args[0] ?? ""))) throw new Error("Unsupported Incise command in the copied-wiki host.");
				const path = await this.path(args[1]);
				for (let i = 2; i < args.length; i++) {
					if (["--json", "--dry-run", "--confirm"].includes(args[i])) continue;
					if (args[i] === "--if-match" && /^[a-f0-9]{1,64}$/.test(args[i + 1] ?? "")) { i++; continue; }
					if (args[i] !== "--args" || typeof args[i + 1] !== "string") throw new Error("Only inline structured arguments and guarded Incise options are permitted.");
					const payload = JSON.parse(args[++i]);
					if (!payload || typeof payload !== "object" || Array.isArray(payload)) throw new Error("Incise arguments must be an object.");
					for (const key of ["path", "file"]) if (Object.hasOwn(payload, key) && await this.path(payload[key]) !== path) throw new Error("The argument file must match the confined Incise file.");
				}
				this.audit.push({ operation: `incise:${args[0]}`, path: relative(this.root, path), allowed: true });
				const guarded = [...args]; guarded[1] = path;
				const result = await original(this.binary, guarded, { ...options, cwd: this.root });
				if (result.code === 0 && !knownRead.has(args[0]) && !args.includes("--dry-run") && JSON.parse(result.stdout).changed === true) await this.check(path);
				return result;
			} catch (error) {
				this.audit.push({ operation: "exec", allowed: false, reason: String(error) });
				throw error;
			}
		};
	}

	private async check(path: string): Promise<void> {
		await this.path(path);
		const result = await execute(this.binary, ["check", path, "--json"]);
		const report = JSON.parse(result.stdout);
		if (report.schema_version !== 1 || !Array.isArray(report.findings)) throw new Error("Invalid copied-document checker report; preserve this trial for investigation.");
		// Observe only. Automatic, explicit and manual findings are never silently repaired.
		this.checks.push(report);
	}

	async inventory(): Promise<string[]> {
		const names: string[] = [];
		const visit = async (dir: string) => {
			for (const entry of await readdir(dir, { withFileTypes: true })) {
				if (entry.name.startsWith(".")) continue;
				const full = resolve(dir, entry.name);
				if (entry.isSymbolicLink()) throw new Error("Unexpected symlink in copied wiki; inventory refused.");
				if (entry.isDirectory()) await visit(full);
				else if (entry.isFile() && /\.md$/i.test(entry.name)) names.push(relative(this.root, full).split(sep).join("/"));
				else if (!entry.isFile()) throw new Error("Unexpected special file in copied wiki.");
			}
		};
		await visit(this.root); return names.sort();
	}

	async hashes(): Promise<Record<string, string>> {
		const hashes: Record<string, string> = Object.create(null);
		const visit = async (dir: string) => {
			for (const entry of await readdir(dir, { withFileTypes: true })) {
				const path = resolve(dir, entry.name);
				if (entry.isSymbolicLink()) throw new Error("Snapshot checkpoint refuses symlinks.");
				if (entry.isDirectory()) await visit(path);
				else if (entry.isFile()) hashes[relative(this.root, path).split(sep).join("/")] = sha(await readFile(path));
				else throw new Error("Snapshot checkpoint refuses special files.");
			}
		};
		await visit(this.root); return Object.fromEntries(Object.entries(hashes).sort(([a], [b]) => a.localeCompare(b)));
	}

	async search(input: { target: "files" | "content"; pattern: string; limit?: number; path?: string }) {
		if (!input || !["files", "content"].includes(input.target) || typeof input.pattern !== "string" || !input.pattern.trim() || input.pattern.length > 200 ||
			(input.limit !== undefined && (!Number.isInteger(input.limit) || input.limit < 1 || input.limit > 50))) throw new Error("Choose files/content, a short literal pattern or filename glob, and limit 1..50.");
		if (input.path !== undefined && (input.target !== "content" || typeof input.path !== "string")) throw new Error("path scopes content search to one copied Markdown file.");
		const scopedPath = input.path === undefined ? undefined : relative(this.root, await this.path(input.path)).split(sep).join("/");
		const limit = input.limit ?? 20, names = scopedPath === undefined ? await this.inventory() : [scopedPath], matches: unknown[] = [];
		if (input.target === "files") {
			const pattern = fileGlob(input.pattern);
			for (const name of names) if (pattern.test(input.pattern.includes("/") ? name : basename(name))) matches.push(name);
		} else {
			const terms = input.pattern.toLocaleLowerCase("en-US").split("|").map(t => t.trim());
			if (terms.length > 8 || terms.some(t => !t)) throw new Error("Content search accepts one to eight literal alternatives separated by |.");
			for (const name of names) {
				const lines = (await this.read(name)).toString("utf8").split(/\r?\n/);
				for (let i = 0; i < lines.length; i++) if (terms.some(t => lines[i].toLocaleLowerCase("en-US").includes(t))) matches.push({ path: name, line: i + 1, text: lines[i].slice(0, 400), ...(lines[i].length > 400 ? { text_truncated: true } : {}) });
			}
		}
		const selected: unknown[] = []; let bytes = 0;
		for (const match of matches.slice(0, limit)) {
			bytes += Buffer.byteLength(JSON.stringify(match));
			if (bytes > 8000) break;
			selected.push(match);
		}
		return { target: input.target, ...(scopedPath === undefined ? {} : { path: scopedPath }), matches: selected, total_matches: matches.length, truncated: selected.length < matches.length };
	}
}

/** Fixed executable/arguments, not a model-controlled shell. */
export async function wikiDate(): Promise<string> {
	const result = (await execute("date", ["+%Y-%m-%d %Z"])).stdout.trim();
	if (!/^\d{4}-\d{2}-\d{2} \S+$/.test(result)) throw new Error("Cannot resolve the local date.");
	return result;
}
