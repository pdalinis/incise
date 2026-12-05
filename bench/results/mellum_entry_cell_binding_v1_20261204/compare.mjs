import { pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';
const [beforePath, afterPath, requestsPath] = process.argv.slice(2);
const before = await import(pathToFileURL(beforePath).href);
const after = await import(pathToFileURL(afterPath).href);
const names = ['literalCell', 'literalAssignment', 'literalRowCell', 'literalRowAdd'];
const requests = JSON.parse(readFileSync(requestsPath, 'utf8'));
const changes = [];
for (const request of requests) {
 const left = Object.fromEntries(names.map(name => [name, before[name](request.prompt) ?? null]));
 const right = Object.fromEntries(names.map(name => [name, after[name](request.prompt) ?? null]));
 if (JSON.stringify(left) !== JSON.stringify(right)) changes.push({...request, before:left, after:right});
}
process.stdout.write(JSON.stringify({n:requests.length, changes}));
