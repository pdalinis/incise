import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const [oldPath, currentPath, safePath, binary, requestsPath] = process.argv.slice(2);
const before = await import(pathToFileURL(oldPath).href), after = await import(pathToFileURL(currentPath).href);
const { parseTableSummary } = await import(pathToFileURL(safePath).href);
const sha = path => createHash('sha256').update(readFileSync(path)).digest('hex');
let readerCalls = 0, bindingsCompared = 0;
const receipts = [];
for (const request of JSON.parse(readFileSync(requestsPath, 'utf8'))) {
 const initial = sha(request.fixture), readers = [];
 const inspect = (operation, args) => {
  const result = JSON.parse(execFileSync(binary, [operation, request.fixture, ...(args ? ['--args', JSON.stringify(args)] : []), '--json'], { encoding:'utf8' }));
  assert.equal(result.hash, initial); readerCalls++; readers.push({operation, args:args ?? null, result}); return result;
 };
 const api = {
  async tables() { const p = inspect('tables'); return {hash:p.hash, value:parseTableSummary(p.text)}; },
  async rows(table) { const p = inspect('rows', {table:{heading:table.heading, ordinal:table.ordinal}}); return {hash:p.hash, value:p}; }
 };
 const parse = module => module.literalCell(request.prompt) ?? module.literalAssignment(request.prompt) ?? module.literalRowCell(request.prompt) ?? null;
 const left = parse(before), right = parse(after); assert.deepEqual(right,left);
 assert.ok(!left?.entryIdentity && !right?.entryIdentity);
 assert.deepEqual(after.literalRowAdd(request.prompt), before.literalRowAdd(request.prompt));
 const oldBinding = left ? await before.bindLiteralCell(left,api) : null;
 const currentBinding = right ? await after.bindLiteralCell(right,api) : null;
 assert.deepEqual(currentBinding,oldBinding); assert.equal(sha(request.fixture),initial);
 if (left) bindingsCompared++;
 receipts.push({...request, fixture_sha256:initial, literal:left, before:oldBinding ?? null, after:currentBinding ?? null, readers});
}
process.stdout.write(JSON.stringify({n:receipts.length, bindingsCompared, readerCalls, unchanged:true, receipts}));
