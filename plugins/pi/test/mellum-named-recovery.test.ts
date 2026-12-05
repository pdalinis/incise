import assert from 'node:assert/strict';
import test from 'node:test';
import { mellumRecoveryRequest } from '../extension/mellum-recovery.ts';
import { senseNovaRequestPolicy } from '../extension/request-policy.ts';
const tool=(name:string)=>({type:'function',function:{name,parameters:{type:'object',properties:{path:{type:'string'}},required:['path']}}});
test('named correction offers only actual requested-family aliases and preserves all arguments/messages/sampling',()=>{
 for(const family of ['list','table','section','frontmatter'] as const){
  const aliases={list:['list_add_item','list_remove_item','list_set_checked'],table:['table_add_row','table_update_cell','table_delete_row'],section:['section_append','section_rename','section_set_level'],frontmatter:['frontmatter_set','frontmatter_delete']}[family];
  const request={messages:[{role:'user',content:'Original request.'}],temperature:.6,tools:[tool('edit'),tool('md_lists'),...aliases.map(tool),tool('list_unpublished')]};
  const original=structuredClone(request),result=mellumRecoveryRequest(request,family);
  assert.deepEqual(result,{...request,tools:aliases.map(tool),tool_choice:'required'});
  assert.deepEqual(request,original);
  for(const tool_choice of ['none','required',{type:'function',function:{name:'read'}}])
   assert.equal(mellumRecoveryRequest({...request,tool_choice},family),undefined);
 }
 assert.equal(mellumRecoveryRequest({tools:[tool('list_unpublished'),tool('read')]},'list'),undefined);
});
test('complete leave-file-alone readonly language is Mellum-scoped and never resolves a prerequisite',()=>{
 for(const noun of ['file','note','document'])for(const state of ['alone','untouched','unchanged']){
  const prompt=`In \`note.md\`: Read the catalogue and report every matching entry. Leave the ${noun} ${state}.`;
  assert.equal(senseNovaRequestPolicy(prompt,true)?.mode,'read-only',prompt);
  assert.equal(senseNovaRequestPolicy(prompt),undefined,prompt);
 }
 for(const prompt of ['If Evidence exists, edit the file. Otherwise leave the document unchanged.',
  'Assuming that Evidence exists, append text. Leave the file unchanged.',
  'Provided that Evidence exists, append text. Leave the file unchanged.'])
  assert.equal(senseNovaRequestPolicy(prompt,true)?.mode,'conditional',prompt);
 assert.equal(senseNovaRequestPolicy('Append "Leave the file unchanged." to Project.',true),undefined);
 assert.equal(senseNovaRequestPolicy('Leave the file unchanged except metadata.',true),undefined);
 assert.equal(senseNovaRequestPolicy('Ask for my approval. Leave the file alone.',true)?.approvalRequired,true);
});
