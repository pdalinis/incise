import assert from "node:assert/strict";
import test from "node:test";
import { compoundLiteral, literalBody, bindCompoundLiteral } from "../extension/mellum-literal-plan.ts";
import { execFileSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { parseOutline } from "../extension/safe-routed.ts";
import { parseListSummary, listItems } from "../extension/minicpm-list.ts";
import { mellumCanFinish } from "../extension/mellum-completion.ts";

const root = resolve(import.meta.dirname, "../../..");
const binary = resolve(root, "target/debug/incise");
function cli(command: string, path: string, args?: unknown, hash?: string) {
	return JSON.parse(execFileSync(binary, [command, path, ...(args ? ["--args", JSON.stringify(args)] : []),
		...(hash ? ["--if-match", hash] : []), "--json"], { encoding: "utf8" }));
}
function readers(path: string) {
	return {
		async outline() { const p = cli("outline", path); return { hash: p.hash, value: parseOutline(p.text) }; },
		async lists() { const p = cli("lists", path); return { hash: p.hash, value: parseListSummary(p.text) }; },
		async items(list: Parameters<typeof listItems>[1]) { const p = cli("items", path, { list }); return { hash: p.hash, value: listItems(p, list) }; },
		async keys() { const p = cli("keys", path); return { hash: p.hash, value: p }; },
	};
}

test("body ownership includes exact JSON text and optional preservation clause", () => {
	assert.deepEqual(literalBody('In `journal.md`: Replace only the body directly under Lantern with "Cost: 25. Owner: Ari." Keep Risks unchanged.'),
		{ section: "Lantern", body: "Cost: 25. Owner: Ari.", preservedChild: "Risks" });
	assert.deepEqual(literalBody('Rewrite the own body beneath "Research > Draft" with "First.\\nSecond." Preserve all descendants.'),
		{ section: "Research > Draft", body: "First.\nSecond." });
	assert.equal(literalBody('Replace body under Summary with "".'), undefined);
	for (const prompt of ['Do not replace body under Summary with "Changed".',
		'Replace body under Summary with "Changed". Then delete Risks.',
		'Replace body under Summary with "Changed".\n\nSet draft to true.',
		'Replace body under Summary with "Changed". Keep Summary unchanged.']) assert.equal(literalBody(prompt), undefined);
});

test("composed checkbox and scalar requests own both operations and preserve order", () => {
	const result = compoundLiteral('In `office.md`: Mark "Replace toner" done in Supplies, then set frontmatter counter to 42. Complete both edits.');
	assert.deepEqual(result, [{ kind: "set-checked", list: "Supplies", item: "Replace toner", checked: true },
		{ key: "counter", value: 42, valueType: "integer", explicitFrontmatter: true }]);
	assert.deepEqual(compoundLiteral('Set frontmatter enabled to boolean false and then mark "Print and file" pending in Admin.'),
		[{ key: "enabled", value: false, valueType: "boolean", explicitFrontmatter: true },
		 { kind: "set-checked", list: "Admin", item: "Print and file", checked: false }]);
	assert.deepEqual(compoundLiteral('Mark "Read then write" done in Tasks then set frontmatter code to "true".')?.[1],
		{ key: "code", value: "true", valueType: "string", explicitFrontmatter: true });
});

test("composed plans decline extra steps, negation, containers and ambiguous domains", () => {
	for (const prompt of ['Mark "Print" done in Tasks, then set count to 7.',
		'Do not mark "Print" done in Tasks, then set frontmatter count to 7.',
		'Mark "Print" done in Tasks, then set frontmatter count to 7, then delete Notes.',
		'Mark "Print" done in Tasks, then set frontmatter count to {"value":7}.',
		'Mark "Print" done in Tasks, then set frontmatter count to 9007199254740992.',
		'Mark "Print" done in Tasks.\n\nSet frontmatter count to 7.',
		'Mark "Print" done in Tasks, then set frontmatter count to 7. Ask before editing.'])
		assert.equal(compoundLiteral(prompt), undefined, prompt);
});

test("native compound completion requires ownership of the complete request and an empty argument schema", () => {
	const prompt = 'Mark "Print" done in Tasks, then set frontmatter count to 7. Complete both edits.';
	const schema = { name: "literal_compound_target", description: "Bound operations", parameters: {
		type: "object", properties: {}, additionalProperties: false } };
	assert.equal(mellumCanFinish("literal-compound", prompt, schema), true);
	assert.equal(mellumCanFinish("literal-compound", prompt + " Then delete Notes.", schema), false);
	assert.equal(mellumCanFinish("literal-compound", prompt + " Ask for approval before editing.", schema), false);
	assert.equal(mellumCanFinish("literal-compound", prompt, { ...schema, parameters: {
		...schema.parameters, properties: { text: { type: "string" } } } }), false);
});

test("compound binding uses one real input snapshot, preserves bytes and detects already-complete states", async () => {
	const work = mkdtempSync(resolve(tmpdir(), "incise-compound-"));
	try {
		const path = resolve(work, "note.md");
		copyFileSync(resolve(root, "bench/synthetic/mellum-kb-v4-20261204/atlas.md"), path);
		const before = readFileSync(path, "utf8");
		const request = compoundLiteral('Mark "Pay library fee" done in Routines, then set frontmatter visits to 7. Complete both edits.')!;
		const actual = readers(path);
		const binding = (await bindCompoundLiteral(request, actual))!;
		assert.equal(readFileSync(path, "utf8"), before);
		assert.equal(binding.hash, cli("keys", path).hash);
		assert.deepEqual(binding.operations.map(op => op.operation), ["list-set-checked", "frontmatter-set-typed"]);
		assert.equal(binding.unchanged, false);
		let hash = binding.hash;
		for (const op of binding.operations) {
			const result = cli(op.operation, path, op.arguments, hash);
			hash = result.hash;
			assert.equal(cli("check", path).hash, hash);
		}
		assert.equal(readFileSync(path, "utf8"), before.replace("[ ] Pay library fee", "[x] Pay library fee").replace("visits: 3", "visits: 7"));
		assert.equal((await bindCompoundLiteral(request, actual))?.unchanged, true);
		assert.equal(await bindCompoundLiteral(request, { ...actual, async keys() {
			const p = await actual.keys(); return { hash: "0".repeat(64), value: { ...p.value, hash: "0".repeat(64) } };
		} }), undefined);
		assert.equal(await bindCompoundLiteral(request, { ...actual, async keys() {
			const p = await actual.keys(); return { ...p, value: { ...p.value, hash: "0".repeat(64) } };
		} }), undefined);
		assert.equal(await bindCompoundLiteral(compoundLiteral('Mark "Pay library fee" done in Routines then set frontmatter absent to 7.')!, actual), undefined);
		assert.equal(readFileSync(path, "utf8"), before.replace("[ ] Pay library fee", "[x] Pay library fee").replace("visits: 3", "visits: 7"));
	} finally { rmSync(work, { recursive: true, force: true }); }
});

test('paragraph pairs own both literal texts and reject extra or conditional steps',()=>{
 const prompt='Append "Budget, and labels checked." as a new paragraph to Journal, and append "Links checked." as a new paragraph to Index.';
 assert.deepEqual(compoundLiteral(prompt),[{kind:'append',section:'Journal',text:'Budget, and labels checked.'},{kind:'append',section:'Index',text:'Links checked.'}]);
 assert.deepEqual(compoundLiteral(prompt.replace('to Index.','to Journal.'))?.map(s=>'kind' in s?s.kind:undefined),['append','append']);
 for(const text of [prompt+' Then delete Other.','If approved, '+prompt,prompt.replace('Links checked.','# New heading'),prompt.replace('Links checked.','- New item'),prompt.replace('Links checked.','First.\\nSecond.'),prompt+' Ask before editing.'])assert.equal(compoundLiteral(text),undefined,text);
});
test('real paragraph compound uses only matching outline snapshots and exact ordered changes',async()=>{
 const work=mkdtempSync(resolve(tmpdir(),'incise-paragraph-pair-'));try{
  const path=resolve(work,'note.md');copyFileSync(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/station.md'),path);const before=readFileSync(path,'utf8');
  const request=compoundLiteral('Append "Crate packed." as a new paragraph to Supply run, and append "Links checked." as a new paragraph to Observation index.')!;
  const actual=readers(path),binding=await bindCompoundLiteral(request,actual);assert.ok(binding);
  assert.deepEqual(binding.readers,['outline']);assert.deepEqual(binding.operations.map(op=>op.operation),['section-append','section-append']);
  let n=0;assert.equal(await bindCompoundLiteral(request,{...actual,async outline(){const p=await actual.outline();return ++n===2?{...p,hash:'0'.repeat(64)}:p;}}),undefined);
  assert.equal(readFileSync(path,'utf8'),before);
  let hash=binding.hash;for(const op of binding.operations){hash=cli(op.operation,path,op.arguments,hash).hash;assert.equal(cli('check',path).hash,hash);}
  const cases=JSON.parse(readFileSync(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/cases.json'),'utf8')).cases;
  assert.equal(hash,cases.find((c:any)=>c.id==='two-paragraphs').expected_sha256);
 }finally{rmSync(work,{recursive:true,force:true});}
});
