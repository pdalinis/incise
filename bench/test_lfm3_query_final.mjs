import assert from 'node:assert/strict';
import test from 'node:test';
import {QueryCompletionGate} from './lfm3_query_final.ts';

test('read remains unchanged before success and is withheld afterward',()=>{
 const gate=new QueryCompletionGate(true);
 const names=['read','foreign'];
 assert.equal(gate.activate(names),names);
 assert.deepEqual(gate.succeed(gate.token,names),['foreign']);
 assert.deepEqual(gate.activate(['read','foreign']),['foreign']);
 assert.deepEqual(gate.begin(['foreign']),['foreign','read']);
 assert.deepEqual(gate.activate(['read','edit','write','table_get']),['read','edit','write','table_get']);
});
test('late success from an older request cannot close a new request',()=>{
 const gate=new QueryCompletionGate(true);const old=gate.token;
 gate.begin(['read']);
 const names=['read','foreign'];
 assert.equal(gate.succeed(old,names),names);
 assert.equal(gate.activate(names),names);
});
test('an absent read is never invented, and the control is unchanged',()=>{
 const absent=new QueryCompletionGate(true);
 assert.deepEqual(absent.succeed(absent.token,['foreign']),['foreign']);
 assert.deepEqual(absent.begin(['foreign']),['foreign']);
 const control=new QueryCompletionGate(false);const names=['read','foreign'];
 assert.equal(control.succeed(control.token,names),names);
 assert.equal(control.activate(names),names);
 assert.equal(control.begin(names),names);
});
