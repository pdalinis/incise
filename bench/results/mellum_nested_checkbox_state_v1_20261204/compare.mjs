import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const root=process.cwd();
const {literalMellumTaskState}=await import(pathToFileURL(root+'/plugins/pi/extension/mellum-task-state.ts').href);
const receipts=[];
for(const stem of ['mellum_pi_kb_regression_v40_studio_20261204','mellum_pi_kb_regression_v45_original_20261204']){
 const plan=JSON.parse(readFileSync('bench/'+stem+'_plan.json','utf8'));
 const cases=JSON.parse(readFileSync(plan.cases,'utf8')).cases;
 for(const seed of plan.seeds)for(const task of plan.tasks){
  const c=cases.find(c=>c.id===task),parsed=literalMellumTaskState(c.instruction)??null;
  assert.equal(parsed,null,task);receipts.push({id:stem+':'+task+':s'+seed,prompt:c.instruction,parsed});
 }
}
const plan=JSON.parse(readFileSync('bench/mellum_pi_kb_v49_checkbox_append_20261204_plan.json','utf8'));
const cases=JSON.parse(readFileSync(plan.cases,'utf8')).cases;
const request=cases.find(c=>c.id==='routine-complete');
const focused=plan.seeds.map(seed=>({seed,parsed:literalMellumTaskState(request.instruction)}));
assert.equal(receipts.length,128);assert.ok(focused.every(r=>r.parsed?.requiredParent==='Close reading room'));
process.stdout.write(JSON.stringify({old_pi_requests:128,new_binding_requests:2,old_unchanged:true,receipts,focused}));
