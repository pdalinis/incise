import assert from 'node:assert/strict';
import test from 'node:test';
import { withExecutedQuery, EXECUTED_QUERY_PREFIX } from './lfm3_query_receipt.ts';

const success = () => ({content:[{type:'text',text:'{"rows":[],"matched":0,"total":5}\n\nOriginal completion note.'}],
 details:{validated:true,hostComputed:true,query:{table:{heading:'H',ordinal:0},filter:{Priority:'high OR low'}},report:{rows:[],matched:0,total:5},sourceHash:'hash'}});

test('receipt preserves the complete original result and structured provenance',()=>{
 const value=success(),before=structuredClone(value),result=withExecutedQuery(value,true);
 assert.deepEqual(value,before);assert.equal(result.details,value.details);
 assert.equal(result.content[0].text,EXECUTED_QUERY_PREFIX+JSON.stringify(value.details.query)+'\n\n'+value.content[0].text);
 assert.deepEqual(JSON.parse(result.content[0].text.slice(EXECUTED_QUERY_PREFIX.length).split('\n\n')[0]),value.details.query);
});
test('control, refusals, editing results and missing query metadata are unchanged',()=>{
 const value=success();assert.equal(withExecutedQuery(value,false),value);
 for(const result of [{...value,isError:true},{...value,details:{validated:true}},
  {...value,details:{...value.details,query:null}},{...value,details:{...value.details,query:[]}},
  {...value,details:{...value.details,query:{table:{heading:'H',ordinal:0}}}},
  {...value,details:{...value.details,query:{table:{heading:'H',ordinal:0},filter:{}}}},
  {...value,details:{...value.details,validated:false}},{...value,content:[]}]){
  assert.equal(withExecutedQuery(result,true),result);
 }
});
test('receipt serializes only actual host query data, preserving quoted predicates',()=>{
 const value=success();value.details.query={table:{heading:'H',ordinal:0},filter:{Owner:'Ava AND Noor',Priority:'high OR low'}};
 const result=withExecutedQuery(value,true);
 assert.equal(result.content[0].text.split('\n\n')[0],EXECUTED_QUERY_PREFIX+'{"table":{"heading":"H","ordinal":0},"filter":{"Owner":"Ava AND Noor","Priority":"high OR low"}}');
 assert(!result.content[0].text.split('\n\n')[0].includes('report'));
});
