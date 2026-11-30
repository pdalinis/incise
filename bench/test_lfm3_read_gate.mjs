import test from 'node:test';
import assert from 'node:assert/strict';
import { PendingReadGate } from './lfm3_read_gate.ts';

test('read is hidden while the exact host route is pending and restored after success',()=>{
 const gate=new PendingReadGate(true);
 assert.deepEqual(gate.activate(['read','foreign','table_query']),['foreign','table_query']);
 assert.deepEqual(gate.activate(['table_query','foreign']),['table_query','foreign']);
 assert.deepEqual(gate.activate(['foreign']),['foreign','read']);
 assert.deepEqual(gate.activate(['read','foreign']),['read','foreign']);
});
test('a new unsupported request restores a previously active read, without inventing one',()=>{
 const gate=new PendingReadGate(true);
 gate.activate(['read','frontmatter_clear']);
 assert.deepEqual(gate.reset(['frontmatter_clear']),['frontmatter_clear','read']);
 assert.deepEqual(gate.activate(['read','edit','write','table_get']),['read','edit','write','table_get']);
 const absent=new PendingReadGate(true);
 assert.deepEqual(absent.activate(['section_rename_target']),['section_rename_target']);
 assert.deepEqual(absent.activate([]),[]);
});
test('the control leaves every native, route and foreign tool unchanged',()=>{
 const gate=new PendingReadGate(false);
 const names=['read','foreign','table_query'];
 assert.equal(gate.activate(names),names);
 assert.equal(gate.reset(names),names);
});
