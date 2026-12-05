import assert from 'node:assert/strict';
import test from 'node:test';
import { typedLiteral, typedLiteralRemedy, bindTypedLiteral, mellumReadablePacket } from '../extension/mellum-typed.ts';
import { resolveFrontmatterTypedIntent } from '../extension/safe-routed.ts';
import { execFileSync, spawnSync } from 'node:child_process';
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

test('bounded property assignments retain value types and exact key names', () => {
	for (const key of ['category', 'kind', 'status', 'release.channel', 'authors[1].role']) {
		assert.deepEqual(typedLiteral(`Set ${key} to the literal string "true", not a boolean.`),
			{ key, valueType: 'string', value: 'true', explicitFrontmatter: false });
	}
	assert.deepEqual(typedLiteral('In `field notes.md`: Set draft to the boolean true in this note’s frontmatter.'),
		{ key: 'draft', valueType: 'boolean', value: true, explicitFrontmatter: true });
	assert.deepEqual(typedLiteral('Update the visits frontmatter value to the integer 7.'),
		{ key: 'visits', valueType: 'integer', value: 7, explicitFrontmatter: true });
	assert.deepEqual(typedLiteral('Set key reviewed to null.'),
		{ key: 'reviewed', valueType: 'null', value: null, explicitFrontmatter: false });
});

test('typed metadata cannot be redirected to table cells or a differently typed value', () => {
	const prompt = 'Set kind to the literal string "true", not a boolean.';
	assert.ok(typedLiteralRemedy(prompt, 'table_edit', { action: 'update-cell', column: 'Status', value: 'true' }));
	assert.ok(typedLiteralRemedy(prompt, 'frontmatter_edit', { action: 'set', key: 'kind', value: true }));
	assert.ok(typedLiteralRemedy(prompt, 'frontmatter_edit', { action: 'set', key: 'status', value: 'true' }));
	assert.equal(typedLiteralRemedy(prompt, 'frontmatter_edit', { action: 'set', key: 'kind', value: 'true' }), undefined);
	assert.equal(typedLiteralRemedy('Mark the task done, then set kind to string "ready".', 'list_edit', { action: 'set-checked' }), undefined);
});

test('typed assignment owns an explicit unchanged key without consuming extra intent', () => {
	const prompt = 'Change frontmatter kiln.ready to boolean false without changing kiln.count.';
	assert.deepEqual(typedLiteral(prompt), { key: 'kiln.ready', valueType: 'boolean', value: false, explicitFrontmatter: true, preserveKey: 'kiln.count' });
	assert.deepEqual(typedLiteral('Update `authors[1].role` to string "without changing count" without changing `authors[0].role`.'),
		{ key: 'authors[1].role', valueType: 'string', value: 'without changing count', explicitFrontmatter: false, preserveKey: 'authors[0].role' });
	assert.ok(typedLiteralRemedy(prompt, 'frontmatter_edit', { action: 'set', key: 'kiln.count', value: null }));
	assert.equal(typedLiteralRemedy(prompt, 'frontmatter_edit', { action: 'set', key: 'kiln.ready', value: false }), undefined);
	for (const request of [prompt + ' Also delete Journal.', prompt + ' Ask for approval first.',
		'Do not ' + prompt, 'Only if ready, ' + prompt, prompt.replace('kiln.count', 'kiln.ready'),
		prompt.replace('kiln.count', 'kiln'), prompt.replace('kiln.count', 'kiln.ready.child'),
		prompt.replace('kiln.count', '`kiln.count'), prompt.replace('kiln.count', 'kiln.count and title'),
		prompt + '\n\nSet title to string "Other".']) assert.equal(typedLiteral(request), undefined, request);
});

test('extra steps, conflicting types, unsafe numbers and malformed JSON remain unbound', () => {
	for (const prompt of ['Set status to the literal string "true", not a boolean. Also delete Journal.',
		'Set status to the boolean "true".', 'Set status to the string true.',
		'Set status to the integer 1.5.', 'Set status to the integer 9007199254740993.',
		'Set `status to the string "ready".', 'Do not set status to the string "ready".',
		'Set status to the string "ready", not a string.',
		'Rename Journal.\n\nSet status to the string "ready".']) assert.equal(typedLiteral(prompt), undefined, prompt);
});

test('actual keys bind a type change, preserve other bytes, recognize no-op and retain CAS', () => {
	const binary = process.env.INCISE_BIN ?? fileURLToPath(new URL('../../../target/debug/incise', import.meta.url));
	const work = mkdtempSync(join(tmpdir(), 'incise-mellum-typed-'));
	const path = join(work, 'note.md');
	copyFileSync(fileURLToPath(new URL('../../../corpus/frontmatter/rich.md', import.meta.url)), path);
	const cli = (op: string, args?: unknown, hash?: string) => JSON.parse(execFileSync(binary,
		[op, path, ...(args ? ['--args', JSON.stringify(args)] : []), ...(hash ? ['--if-match', hash] : []), '--json'], { encoding: 'utf8' }));
	try {
		const before = readFileSync(path, 'utf8');
		const request = typedLiteral('Set draft to the literal string "true", not a boolean.')!;
		const binding = bindTypedLiteral(request, cli('keys'))!;
		assert.equal(binding.unchanged, false);
		assert.equal(binding.args.must_exist, true);
		cli('frontmatter-set-typed', binding.args, binding.hash);
		cli('check');
		assert.equal(readFileSync(path, 'utf8'), before.replace(/^draft: false$/m, 'draft: "true"'));
		const keys = cli('keys');
		assert.equal(bindTypedLiteral(request, keys)?.unchanged, true);
		assert.deepEqual(resolveFrontmatterTypedIntent({ key: 'draft', valueType: 'string', currentValue: 'true', value: 'false' },
			mellumReadablePacket(keys)), { key: 'draft', value: 'false', must_exist: true });
		assert.equal(keys.frontmatter.keys.find((key: { path: string }) => key.path === 'draft').value, '"true"', 'normalization never rewrites inspection receipts');
		assert.equal(bindTypedLiteral({ ...request, key: 'missing' }, keys), undefined);
		assert.equal(bindTypedLiteral({ ...request, key: 'build' }, keys), undefined);
		assert.equal(bindTypedLiteral(request, { ...keys, hash: 'invalid' }), undefined);
		const duplicate = { ...keys, frontmatter: { ...keys.frontmatter, keys: [...keys.frontmatter.keys,
			keys.frontmatter.keys.find((key: { path: string }) => key.path === 'draft')] } };
		assert.equal(bindTypedLiteral(request, duplicate), undefined);
		const stale = bindTypedLiteral(typedLiteral('Set draft to the literal string "false".')!, keys)!;
		cli('frontmatter-set', { key: 'build.jobs', value: 9 }, keys.hash);
		cli('check');
		const external = readFileSync(path, 'utf8');
		const refused = spawnSync(binary, ['frontmatter-set-typed', path, '--args', JSON.stringify(stale.args), '--if-match', stale.hash, '--json']);
		assert.equal(refused.status, 3);
		assert.equal(readFileSync(path, 'utf8'), external);
	} finally { rmSync(work, { recursive: true, force: true }); }
});
