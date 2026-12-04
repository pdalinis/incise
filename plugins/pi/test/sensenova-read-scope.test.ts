import assert from 'node:assert/strict';
import test from 'node:test';
import { preserveSenseNovaForeignRead } from '../extension/safe-routed.ts';

test('ordinary SenseNova coding tools preserve foreign read across native completion and resume', () => {
  assert.equal(preserveSenseNovaForeignRead('sensenova-loop-9b-q8', ['read','bash','edit','write']), true);
  assert.equal(preserveSenseNovaForeignRead('sensenova-loop-9b-q8', ['read','bash']), true);
});

test('restricted SenseNova and other model deferral behavior remains selected', () => {
  assert.equal(preserveSenseNovaForeignRead('sensenova-loop-9b-q8', ['read','table_edit']), false);
  assert.equal(preserveSenseNovaForeignRead('inkling-2-mini-q3', ['read','bash']), false);
  assert.equal(preserveSenseNovaForeignRead(undefined, ['read','bash']), false);
});
