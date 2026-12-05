import assert from 'node:assert/strict';
import test from 'node:test';
import { labelledRowAdd,labelledRowValues,ownedSectionAppend,ownedSectionBody } from '../extension/mellum-owned-text.ts';
const sentence='Put a new row last in Catalogue: Pencil kit has Units 3, Editor "Editor Owl", and Area lower.';
test('labelled row uses actual header order and retains all literal values including header-like prefixes',()=>{
 const row=labelledRowAdd(sentence);assert.ok(row);
 assert.deepEqual(labelledRowValues(row,['Entry','Units','Editor','Area']),['Pencil kit','3','Editor Owl','lower']);
 assert.deepEqual(labelledRowValues(row,['Entry','Area','Editor','Units']),['Pencil kit','lower','Editor Owl','3']);
 for(const prompt of ['Add a new row at the end of "Catalogue": "Pencil, kit" has Units 3, Editor "Editor Owl", and Area "Lower. Near door".',sentence]){
  const r=labelledRowAdd(prompt);assert.ok(r);assert.ok(labelledRowValues(r,['Entry','Units','Editor','Area']));
 }
});
test('row rejects unknown or duplicate actual columns, missing fields and unowned instructions',()=>{
 const row=labelledRowAdd(sentence)!;
 for(const columns of [['Entry','Units','Editor'],['Entry','Units','Editor','Unknown'],['Entry','units','UNITS','Area']])
  assert.equal(labelledRowValues(row,columns),undefined);
 const duplicate=labelledRowAdd(sentence.replace('Editor "Editor Owl"','Units 7'))!;
 assert.equal(labelledRowValues(duplicate,['Entry','Units','Editor','Area']),undefined);
 for(const suffix of [' Then remove Old.',' Also update metadata.','\nDelete another section.']){const r=labelledRowAdd(sentence+suffix);assert.equal(r&&labelledRowValues(r,['Entry','Units','Editor','Area']),undefined);}
 assert.equal(labelledRowAdd('If approved, '+sentence),undefined);
 assert.equal(labelledRowValues({heading:'Catalogue',first:'New',fields:['Units 3','Delete Other']},['Entry','Units','Delete']),undefined);
 for(const value of ['lower and delete Other','lower if approved','lower except Other','lower | other']){
  const r=labelledRowAdd(sentence.replace('Area lower','Area '+value));
  assert.equal(r&&labelledRowValues(r,['Entry','Units','Editor','Area']),undefined,value);
 }
});
test('section append owns exact literal and complete target with no trailing action',()=>{
 const quoted='Use "if" literally.';
 assert.deepEqual(ownedSectionAppend('Append one paragraph at the end of "Project > Notes": '+JSON.stringify(quoted)),{kind:'append',section:'Project > Notes',text:quoted});
 const prompt='Add another sentence at the end of Project notes: "Bring both folders."';
 assert.deepEqual(ownedSectionAppend(prompt),{kind:'append',section:'Project notes',text:'Bring both folders.'});
 for(const text of [prompt+' Then delete Other.','If approved, '+prompt,prompt+'\nAlso edit.',prompt.replace('Project notes','Project notes if approved')])
  assert.equal(ownedSectionAppend(text),undefined,text);
});
test('quoted opening-body assignment preserves entire explicit subtree clause and rejects extras',()=>{
 const prompt='Rewrite only the opening body of Project notes to "Keep every label." Leave the child headings and their content as-is.';
 assert.deepEqual(ownedSectionBody(prompt),{section:'Project notes',body:'Keep every label.'});
 for(const text of [prompt+' Then delete Other.',prompt.replace('Project notes','Project notes if approved'),prompt.replace('Keep every label.','# New heading'),prompt.replace('Keep every label.','First.\\nSecond.')])
  assert.equal(ownedSectionBody(text),undefined,text);
 assert.equal(ownedSectionBody(prompt.replace(JSON.stringify('Keep every label.'),JSON.stringify('First.\nSecond.'))),undefined);
 assert.equal(ownedSectionBody('Replace the body of Project notes to "New." Leave Other unchanged.'),undefined);
});

test('complete numbered insertion owns preservation wording without accepting later steps',async()=>{
 const {ownedListInsertion,isRootOrderedList}=await import('../extension/mellum-owned-text.ts');
 const {mellumCanFinish,mellumNeedsContinuation}=await import('../extension/mellum-completion.ts');
 const prompt='Place Pause between Build and Deploy in Run steps, with consecutive numbers afterward.';
 assert.deepEqual(ownedListInsertion(prompt),{kind:'add-item',list:'Run steps',text:'Pause',after:'Build',before:'Deploy'});
 assert.equal(mellumNeedsContinuation(prompt),true);
 assert.equal(mellumCanFinish('list-append-target',prompt,{name:'list_append_target',description:'owned',parameters:{type:'object',properties:{},additionalProperties:false}}),true);
 for(const text of [prompt+' Then delete Other.','If approved, '+prompt,prompt.replace('Build and Deploy','Build and Build')])assert.equal(ownedListInsertion(text),undefined);
 const entry={heading:'Notebook > Run steps',ordinal:0},line='  heading "Notebook > Run steps"  ordinal 0\n';
 assert.equal(isRootOrderedList(line+'    ordered list, marker "10.", 3 items',entry),true);
 assert.equal(isRootOrderedList(line+'    unordered list, marker "-", 3 items',entry),false);
 assert.equal(isRootOrderedList(line+'    ordered list, marker "10.", 3 items',{...entry,ordinal:1}),false);
 assert.equal(isRootOrderedList((line+'    ordered list, marker "10.", 3 items\n').repeat(2),entry),false);
});

test('relative ordered insertion owns the complete numbering and marker preservation request',async()=>{
 const {ownedListInsertion}=await import('../extension/mellum-owned-text.ts');
 const {mellumCanFinish}=await import('../extension/mellum-completion.ts');
 const prompt='Insert Pause immediately after Build in Run steps and renumber the following entries consecutively. Preserve the starting number and marker style.';
 assert.deepEqual(ownedListInsertion(prompt),{kind:'add-item',list:'Run steps',text:'Pause',after:'Build'});
 assert.equal(mellumCanFinish('list-append-target',prompt,{name:'list_append_target',description:'owned',parameters:{type:'object',properties:{},additionalProperties:false}}),true);
 assert.equal(ownedListInsertion(prompt.replace('Pause','"Wait and see"'))?.text,'Wait and see');
 for(const word of ['Wait','Delete','if'])assert.equal(ownedListInsertion(prompt.replace('Pause',word))?.text,word);
 for(const text of [prompt+' Then delete Other.','If approved, '+prompt,prompt.replace('Pause','Build'),prompt.replace('Pause','Pause and remove Old'),prompt+' Ask before editing.',prompt.replace('marker style','checkbox state')])
  assert.equal(ownedListInsertion(text),undefined,text);
});
