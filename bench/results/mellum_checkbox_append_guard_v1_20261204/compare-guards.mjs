import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const [oldRoot,currentRoot,requestsPath]=process.argv.slice(2);
const load=(root,file)=>import(pathToFileURL(root+'/plugins/pi/extension/'+file+'.ts').href);
const old=await load(oldRoot,'mellum-arguments'), current=await load(currentRoot,'mellum-arguments');
const tools=await load(currentRoot,'mellum-tools');
const cases=JSON.parse(readFileSync(requestsPath,'utf8'));let calls=0, invalid=0, intersections=0;
const receipts=[];
for(const row of cases){
 const compared=[];
 for(const call of row.calls){
  const f=call.function;let args;
  try{args=typeof f.arguments==='string'?JSON.parse(f.arguments):f.arguments;}catch{invalid++;continue;}
  if(!args||typeof args!=='object'||Array.isArray(args)){invalid++;continue;}
  const bound=tools.mellumBaseCall(f.name,args),name=bound?.name??f.name,input=bound?.args??args;
  const before=old.mellumArgumentRemedy(row.prompt,name,input)??null;
  const after=current.mellumArgumentRemedy(row.prompt,name,input)??null;
  const reached=!!current.mellumCheckboxAppendRemedy(row.prompt,name,input);
  if(reached)intersections++;
  assert.equal(after,before,row.id+':'+name);assert.equal(reached,false);
  compared.push({name,args:input,before,after,newBranchReached:reached});calls++;
 }
 receipts.push({id:row.id,prompt:row.prompt,compared});
}
assert.equal(cases.length,128);
process.stdout.write(JSON.stringify({workflows:cases.length,calls,invalid,intersections,unchanged:true,receipts}));
