import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveQuery, exactPredicates } from './lfm3_strict_query.ts';
const tables=[{heading:'Wiki > Packages',ordinal:0,columns:['Name','Version','Priority','Owner']}];
test('complete predicates retain quoted connectors and exact literal values',()=>{
 assert.deepEqual(exactPredicates(tables[0].columns,'owner "Ava AND Noor" AND version 7.2.0'),{Owner:'Ava AND Noor',Version:'7.2.0'});
 assert.deepEqual(exactPredicates(tables[0].columns,'Priority "high OR low"'),{Priority:'high OR low'});
 for(const text of ['priority high OR priority low','priority high AND priority low','priority high and owned by Nia','priority high AND','priority high extra','priority high AND version >= 7']) assert.equal(exactPredicates(tables[0].columns,text),undefined,text);
});
test('whole request must parse, including projection and trailing constraints',()=>{
 for(const prompt of ['Which packages in the Packages table are priority high? Return only one.','List every active package in the Packages table with its name and version.','Which packages in the Packages table are priority high? Give their secret codes.']) assert.equal(resolveQuery(tables,prompt),undefined,prompt);
 assert.deepEqual(resolveQuery(tables,'Which packages in the Packages table are priority high? Give their names and versions.'),{table:{heading:'Wiki > Packages',ordinal:0},filter:{Priority:'high'}});
});
test('ambiguous headings and case-colliding columns decline',()=>{
 assert.equal(resolveQuery([...tables,{...tables[0],heading:'Archive > Packages'}],'Which packages in the Packages table are priority high?'),undefined);
 assert.equal(resolveQuery([{...tables[0],columns:['Priority','priority']}],'Which packages in the Packages table are priority high?'),undefined);
});

test('special object keys remain literal columns',()=>{
 const value=exactPredicates(['__proto__'], '__proto__ literal');
 assert.equal(Object.hasOwn(value,'__proto__'),true);
 assert.equal(value.__proto__,'literal');
 assert.equal(exactPredicates(['Priority'],'Priority is'),undefined);
});
