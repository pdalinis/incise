import assert from 'node:assert/strict';
import test from 'node:test';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import {MellumGrounding} from '../extension/mellum-grounding.ts';
import {mellumActionTools} from '../extension/mellum-tools.ts';
import {mellumSerialRequest} from '../extension/mellum-recovery.ts';
const binary=resolve(import.meta.dirname,'../../../target/debug/incise');
const measured=JSON.parse(execFileSync(binary,['schema'],{encoding:'utf8'}));
const path=resolve(import.meta.dirname,'../../../bench/synthetic/mellum-kb-v4-20261204/atlas.md');
const report=JSON.parse(execFileSync(binary,['outline',path,'--json'],{encoding:'utf8'}));
const tools=mellumActionTools(measured).map(op=>({type:'function',function:op.schema}));
const payload={messages:[],tools:[...tools,{type:'function',function:{name:'read',parameters:{type:'object',properties:{path:{type:'string'}},required:['path']}}}]};
const unused:any=async()=>{throw new Error('Unexpected extra inspection');};
async function stale(prompt='In `atlas.md`: update the note.'){
 const g=new MellumGrounding(measured);g.reset(prompt,resolve(path,'..'));
 await g.reader('md_outline',report,unused,binary);g.narrow(payload);
 assert.throws(()=>g.guard('section_rename',path,'f'.repeat(64)),/bytes changed/);
 return g;
}
test('a real offered-hash refusal forces only one advertised inspection, never a write',async()=>{
 const g=await stale();const before=structuredClone(payload),next=g.narrow(payload);
 for(const tool_choice of ['none','required',{type:'function',function:{name:'section_rename'}}])
  assert.equal(g.staleReadRequest({...next,tool_choice}),undefined);
 assert.deepEqual(g.staleReadRequest(next),{...next,tool_choice:{type:'function',function:{name:'read'}}});
 assert.equal(g.staleReadRequest(next),undefined);assert.deepEqual(payload,before);
});
test('recovery never invents a reader, overrides no-read, or survives a new turn',async()=>{
 const g=await stale(),n=g.narrow({messages:[],tools:[...tools,{type:'function',function:{name:'md_outline'}}]});
 assert.deepEqual(g.staleReadRequest(n),{...n,tool_choice:{type:'function',function:{name:'md_outline'}}});
 const absent=await stale();assert.equal(absent.staleReadRequest({tools:[tools.find(t=>t.function.name==='section_rename')]}),undefined);
 assert.ok(absent.staleReadRequest(payload));
 const blocked=await stale('In `atlas.md`: Never read this file.');assert.equal(blocked.staleReadRequest(payload),undefined);
 const reset=await stale();reset.reset('In `atlas.md`: inspect only.',resolve(path,'..'));assert.equal(reset.staleReadRequest(payload),undefined);
});
test('serial hint preserves caller choices and complete payload bytes',()=>{
 const source={...payload,temperature:.6,tool_choice:'none'},before=structuredClone(source);
 assert.deepEqual(mellumSerialRequest(source),{...source,parallel_tool_calls:false});assert.deepEqual(source,before);
 for(const parallel_tool_calls of [true,false])assert.equal(mellumSerialRequest({...source,parallel_tool_calls}),undefined);
 for(const invalid of [null,[],{},'invalid',{tools:[]}])assert.equal(mellumSerialRequest(invalid),undefined);
});
