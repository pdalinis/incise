import assert from 'node:assert/strict';
import test from 'node:test';
import { withQueryGuidance, QUERY_COMPLETION_GUIDANCE } from './lfm3_query_guidance.ts';

const success = () => ({ content: [{ type: 'text', text: '{"rows":[],"matched":0,"total":5}' }],
 details: { validated: true, hostComputed: true, report: { rows: [], matched: 0, total: 5 }, sourceHash: 'hash' } });

test('only successful host query text changes; exact data and provenance are preserved', () => {
 const result = success(), before = structuredClone(result), framed = withQueryGuidance(result, true);
 assert.deepEqual(result, before);
 assert.notEqual(framed, result);
 assert.equal(framed.content[0].text, result.content[0].text + '\n\n' + QUERY_COMPLETION_GUIDANCE);
 assert.equal(framed.details, result.details);
 assert.deepEqual(JSON.parse(framed.content[0].text.split('\n\n')[0]), result.details.report);
});

test('control, refusals, and results without both success markers are unchanged', () => {
 const result = success();assert.equal(withQueryGuidance(result, false), result);
 for (const value of [{...result, isError: true}, {...result, details: {hostComputed:true}},
  {...result, details: {validated:true}}, {...result, details:undefined},
  {...result, content:[]}, {...result, content:[{type:'image', data:'x'}]}]) {
  assert.equal(withQueryGuidance(value, true), value);
 }
});

test('zero, one, and multiple matches receive identical generic guidance', () => {
 for (const rows of [[], [['a']], [['a'], ['b']]]) {
  const report = { rows, matched: rows.length, total: 5 };
  const value = {...success(), content:[{type:'text',text:JSON.stringify(report)}]};
  const text = withQueryGuidance(value, true).content[0].text;
  assert.equal(text.slice(JSON.stringify(report).length), '\n\n' + QUERY_COMPLETION_GUIDANCE);
 }
});
