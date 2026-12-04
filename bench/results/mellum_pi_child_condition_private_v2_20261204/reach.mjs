import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
const root=process.cwd(), candidate='/private/tmp/incise-mellum-pi-child-condition-v1';
const old=await import(pathToFileURL(join(root,'plugins/pi/extension/literal-requests.ts')).href);
const next=await import(pathToFileURL(join(candidate,'plugins/pi/extension/literal-requests.ts')).href);
const oldPolicy=await import(pathToFileURL(join(root,'plugins/pi/extension/request-policy.ts')).href);
const nextPolicy=await import(pathToFileURL(join(candidate,'plugins/pi/extension/request-policy.ts')).href);
const oldCompletion=await import(pathToFileURL(join(root,'plugins/pi/extension/mellum-completion.ts')).href);
const nextCompletion=await import(pathToFileURL(join(candidate,'plugins/pi/extension/mellum-completion.ts')).href);
const populations=[];
for(const name of ['bench/mellum_pi_kb_regression_v15_full_20261204_plan.json','bench/mellum_pi_kb_independent3_v16_20261204_plan.json']) {
 const plan=JSON.parse(readFileSync(name,'utf8'));
 const cases=Object.fromEntries(JSON.parse(readFileSync(plan.cases,'utf8')).cases.map(c=>[c.id,c]));
 const changed=[];
 for(const seed of plan.seeds)for(const id of plan.tasks) {
  const c=cases[id], prompt=`In \`${c.fixture}\`: ${c.instruction}`;
  const before=old.literalRequest(prompt),after=next.literalRequest(prompt);
  assert.deepEqual(oldPolicy.senseNovaRequestPolicy(prompt,true),nextPolicy.senseNovaRequestPolicy(prompt,true));
  if(JSON.stringify(before)!==JSON.stringify(after))changed.push({id,seed,before:before??null,after:after??null});
 }
 populations.push({plan:name,turns:plan.tasks.length*plan.seeds.length,changed_literal_bindings:changed.length,policy_classification_changes:0,changed});
}
assert.equal(populations[0].changed_literal_bindings,0);
assert.equal(populations[1].changed_literal_bindings,2);
assert(populations[1].changed.every(r=>r.id==='present-prerequisite'));
const plan=JSON.parse(readFileSync('bench/mellum_pi_kb_regression_v15_full_20261204_plan.json','utf8'));
const cases=Object.fromEntries(JSON.parse(readFileSync(plan.cases,'utf8')).cases.map(c=>[c.id,c]));
const rows=readFileSync(join(plan.results_dir,'raw.jsonl'),'utf8').trim().split('\n').map(JSON.parse);
const completions=[];
for(const row of rows)for(const tool of row.tool_results) {
 const kind=tool.details?.route;if(!kind)continue;
 const schema=row.provider_requests.flatMap(r=>r.payload.tools??[]).map(t=>t.function).find(t=>t.name===tool.name);
 const c=cases[row.task_id], prompt=`In \`${c.fixture}\`: ${c.instruction}`;
 const before=oldCompletion.mellumCanFinish(kind,prompt,schema),after=nextCompletion.mellumCanFinish(kind,prompt,schema);
 assert.equal(before,after);completions.push({id:row.task_id,seed:row.seed,kind,unchanged:before===after});
}
assert.equal(completions.length,30);
const out='bench/results/mellum_pi_child_condition_private_v1_20261204';mkdirSync(out,{recursive:true});
const report={scope:'Pure request/policy/native-completion reach replay against actual full56 and preregistered new72. No model generation or new full-model/source qualification. Private candidate not applied to root.',populations,actual_native_completion_decisions_replayed:completions.length,completion_decisions_unchanged:true,completions,candidate_gate:false};
writeFileSync(join(out,'reach.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({changed_bindings:populations.map(p=>p.changed_literal_bindings),actual_completion_decisions_unchanged:completions.length,candidate_gate:false}));
