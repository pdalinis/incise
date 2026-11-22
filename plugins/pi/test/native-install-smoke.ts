/** Pack, install offline, and execute the native dependency on this host. */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { chmodSync, copyFileSync, cpSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { currentRuntime, nativePackageFor } from "../extension/binary.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const sourceBinary = resolve(process.argv[2] ?? join(root, "..", "..", "target", "debug", "incise"));
const manifest = JSON.parse(readFileSync(join(root, "package.json"), "utf8"));
const nativeName = nativePackageFor(currentRuntime());
assert(nativeName, "This smoke check requires a supported native-package host");
const nativeDirectory = nativeName.replace("@pdalinis/pi-incise-", "");
const temporary = realpathSync(mkdtempSync(join(tmpdir(), "pi-incise-native-install-")));
const environment = { ...process.env, npm_config_cache: join(temporary, "npm-cache") };

function run(command: string, args: string[], cwd = temporary, input?: string): string {
	return execFileSync(command, args, { cwd, env: environment, input, encoding: "utf8", timeout: 60_000, maxBuffer: 8 * 1024 * 1024 });
}

function pack(directory: string, destination: string): string {
	const result = JSON.parse(run("npm", ["pack", "--offline", "--json", "--ignore-scripts", "--pack-destination", destination], directory));
	assert.equal(result.length, 1);
	assert.equal(basename(result[0].filename), result[0].filename);
	return join(destination, result[0].filename);
}

try {
	const native = join(temporary, "native");
	cpSync(join(root, "native", nativeDirectory), native, { recursive: true });
	const nativeManifest = JSON.parse(readFileSync(join(native, "package.json"), "utf8"));
	assert.equal(nativeManifest.name, nativeName);
	assert.equal(nativeManifest.version, manifest.version);
	assert.equal(manifest.optionalDependencies[nativeName], manifest.version);
	mkdirSync(join(native, "bin"), { recursive: true });
	copyFileSync(sourceBinary, join(native, "bin", "incise"));
	chmodSync(join(native, "bin", "incise"), 0o755);
	copyFileSync(join(root, "LICENSE"), join(native, "LICENSE"));
	const binaryHash = createHash("sha256").update(readFileSync(sourceBinary)).digest("hex");
	writeFileSync(join(native, "SHA256SUMS"), `${binaryHash}  bin/incise\n`);
	const archives = join(temporary, "archives");
	mkdirSync(archives);
	const mainArchive = pack(root, archives);
	const nativeArchive = pack(native, archives);

	const installation = join(temporary, "installation");
	mkdirSync(installation);
	writeFileSync(join(installation, "package.json"), JSON.stringify({ name: "incise-native-install-smoke", version: "0.0.0", private: true, type: "module" }));
	// Install the selected archive as an explicit dependency. Other optional
	// platforms and Pi peers are omitted; all input archives are local and npm
	// is offline, with scripts disabled and a fresh private cache.
	run("npm", ["install", "--offline", "--ignore-scripts", "--legacy-peer-deps", "--omit=optional", "--package-lock=false", "--no-audit", "--no-fund", mainArchive, nativeArchive], installation);
	const installedRoot = join(installation, "node_modules", manifest.name);
	// Pi uses jiti for installed TypeScript extensions. Node's bare loader
	// deliberately refuses type stripping inside node_modules.
	const hostLoader = new URL("./core/extensions/jiti-loader.js", import.meta.resolve("@earendil-works/pi-coding-agent"));
	const { createJiti } = await import(hostLoader.href);
	const installed = await createJiti(hostLoader.href, { moduleCache: false }).import(pathToFileURL(join(installedRoot, "extension", "binary.ts")).href);
	const selected = installed.resolveBinary({ env: { PATH: "" }, startDirectory: installation });
	assert(selected, "The installed package must find its native dependency without a PATH or development fallback");
	assert.equal(selected.source, "package");
	assert.equal(selected.packageName, nativeName);
	assert(selected.path.startsWith(join(installation, "node_modules") + sep));
	assert.equal(createHash("sha256").update(readFileSync(selected.path)).digest("hex"), binaryHash);
	assert.equal(run(selected.path, ["--version"]).trim(), `incise ${manifest.version}`);

	const document = join(temporary, "smoke.md");
	// Bootstrap only the new root. Every subsequent Markdown change goes
	// through the installed CLI, after inspection and with the inspected hash.
	writeFileSync(document, "# Native install smoke\n");
	const outline = JSON.parse(run(selected.path, ["outline", document, "--json"]));
	assert.equal(outline.ok, true);
	run(selected.path, ["section-append", document, "--args-file", "-", "--if-match", outline.hash], temporary,
		JSON.stringify({ section: { heading: "Native install smoke" }, text: "- [ ] preserve $(literal)\n- [ ] finish item" }));
	function check(): void {
		const report = JSON.parse(run(selected.path, ["check", document, "--json"]));
		assert.deepEqual(report.findings, []);
		assert.equal(report.written, false);
	}
	check();
	const lists = JSON.parse(run(selected.path, ["lists", document, "--json"]));
	assert.equal(lists.ok, true);
	assert.match(lists.text, /^  heading "Native install smoke"  ordinal 0$/m);
	run(selected.path, ["list-set-checked", document, "--args-file", "-", "--if-match", lists.hash], temporary,
		JSON.stringify({ list: { heading: "Native install smoke", ordinal: 0 }, match: "finish item", checked: true }));
	check();
	assert.equal(readFileSync(document, "utf8"), "# Native install smoke\n\n- [ ] preserve $(literal)\n- [x] finish item\n");
	console.log(`native install smoke passed (${nativeName}, ${manifest.version})`);
	rmSync(temporary, { recursive: true, force: true });
} catch (error) {
	console.error(`Native installation smoke artifacts retained at ${temporary}`);
	throw error;
}
