import assert from 'node:assert/strict';
import test from 'node:test';
import {spawnSync} from 'node:child_process';
import {copyFile,mkdtemp,readFile,rm} from 'node:fs/promises';
import {resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {MellumGrounding} from '../extension/mellum-grounding.ts';
import {ownedSectionRename,ownedSectionLevel,ownsLevelSnapshot} from '../extension/mellum-owned-text.ts';
import {bindLiteralRequest,parseLevelOutline} from '../extension/literal-binding.ts';
import {runIncise,type Exec} from '../extension/runner.ts';
import {mellumActionTools} from '../extension/mellum-tools.ts';
import type {ToolSchema} from '../extension/schemas.ts';
import {prepareInvocation} from '../extension/normalize.ts';
const root=resolve(import.meta.dirname,'../../..'),binary=resolve(root,'target/debug/incise');
const exec:Exec=async(c,a)=>{const r=spawnSync(c,a,{encoding:'utf8'});return {code:r.status??1,stdout:r.stdout??'',stderr:r.stderr??'',killed:false,truncated:false};};
const schemas:ToolSchema[]=JSON.parse(spawnSync(binary,['schema'],{encoding:'utf8'}).stdout);
const G='Field station > Research > Rain monitoring';
test('rename owns literal name and complete preservation,never an extra command or unquoted new address',()=>{
 const prompt='Rename Draft notes to Reviewed notes, preserving its existing body and complete child hierarchy.';
 assert.deepEqual(ownedSectionRename(prompt),{kind:'rename',section:'Draft notes',heading:'Reviewed notes'});
 assert.deepEqual(ownedSectionRename('Retitle "Draft notes" as "Revenue > Costs".'),{kind:'rename',section:'Draft notes',heading:'Revenue > Costs'});
 for(const p of [prompt+' Then delete Other.','If approved, '+prompt,prompt.replace('Reviewed notes','Reviewed notes and delete Other'),prompt.replace('Reviewed notes','Root > Reviewed notes'),prompt+'\nRead Other.'])assert.equal(ownedSectionRename(p),undefined,p);
});
test('real source ancestry rejects an unsupplied replacement path and preserves explicitly supplied literal path titles',async()=>{
 const work=await mkdtemp(resolve(tmpdir(),'incise-heading-'));try{
  const path=resolve(work,'note.md');await copyFile(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/station.md'),path);const before=await readFile(path,'utf8');
  const grounding=new MellumGrounding(schemas),bad='Field station > Research > Rainfall survey';
  const args=prepareInvocation('section_edit',{path,action:'rename',section:{heading:G},new_heading:bad},work).args;const original=structuredClone(args);
  const refresh=async(prompt:string)=>{grounding.reset(prompt,work);const p=await runIncise(exec,binary,['outline',path]);await grounding.reader('md_outline',p.payload,exec,binary);grounding.narrow({tools:mellumActionTools(schemas).map(op=>({type:'function',function:op.schema}))});return String(p.payload.hash);};
  let hash=await refresh('In `note.md`: Use Rainfall survey as the new heading for Rain monitoring.');
  assert.throws(()=>grounding.guard('section_rename',path,hash,'section-rename',args),/ancestor address/);
  assert.deepEqual(args,original);assert.equal(await readFile(path,'utf8'),before);
  assert.doesNotThrow(()=>grounding.guard('section_rename',path,hash,'section-rename',{...args,heading:'Rainfall survey'}));
  hash=await refresh('In `note.md`: Rename "Rain monitoring" to '+JSON.stringify(bad)+'.');
  assert.doesNotThrow(()=>grounding.guard('section_rename',path,hash,'section-rename',args));
  const changed=await runIncise(exec,binary,['section-rename',path,'--args',JSON.stringify(args),'--if-match',hash]);assert.equal(changed.code,0);
  assert.equal((await runIncise(exec,binary,['check',path])).payload.hash,changed.payload.hash);
  assert.equal(await readFile(path,'utf8'),before.replace('### Rain monitoring','### '+bad));
 }finally{await rm(work,{recursive:true,force:true});}
});
test('relative level ownership requires exact observed delta and the complete named direct-child branch',async()=>{
 const work=await mkdtemp(resolve(tmpdir(),'incise-level-'));try{
  const path=resolve(work,'note.md');await copyFile(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/station.md'),path);const before=await readFile(path,'utf8');
  const prompt='Change Audit and its Readout subtree upward by one heading level, making Audit level 4. Keep all text.';
  const owned=ownedSectionLevel(prompt)!;assert.ok(owned);
  const p=await runIncise(exec,binary,['outline',path]),entries=parseLevelOutline(String(p.payload.text))!;
  assert.equal(ownsLevelSnapshot(owned,entries),true);
  assert.equal(ownsLevelSnapshot(ownedSectionLevel(prompt.replace('level 4.','level 3.'))!,entries),false);
  assert.equal(ownsLevelSnapshot(ownedSectionLevel(prompt.replace('upward','downward').replace('level 4.','level 6.'))!,entries),false);
  assert.equal(ownedSectionLevel(prompt.replace('making Audit','making References')),undefined);
  assert.equal(ownedSectionLevel(prompt+' Then delete Other.'),undefined);
  const binding=await bindLiteralRequest(owned.request,{async outline(){return {hash:String(p.payload.hash),value:entries};},async lists(){throw new Error('unexpected');},async items(){throw new Error('unexpected');}});assert.ok(binding);
  const changed=await runIncise(exec,binary,[binding.operation,path,'--args',JSON.stringify(binding.arguments),'--if-match',binding.hash]);assert.equal(changed.code,0);
  assert.equal((await runIncise(exec,binary,['check',path])).payload.hash,changed.payload.hash);
  assert.equal(await readFile(path,'utf8'),before.replace('##### Audit','#### Audit').replace('###### Readout','##### Readout'));
  await copyFile(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/station.md'),resolve(work,'branches.md'));
  const branch=resolve(work,'branches.md'),outline=await runIncise(exec,binary,['outline',branch]);
  const extra=await runIncise(exec,binary,['section-insert',branch,'--args',JSON.stringify({section:G+' > References > Audit',position:'last-child',heading:'Other',body:'Keep this branch.'}),'--if-match',String(outline.payload.hash)]);assert.equal(extra.code,0);
  assert.equal((await runIncise(exec,binary,['check',branch])).payload.hash,extra.payload.hash);
  const after=await runIncise(exec,binary,['outline',branch]);assert.equal(ownsLevelSnapshot(owned,parseLevelOutline(String(after.payload.text))!),false);
 }finally{await rm(work,{recursive:true,force:true});}
});

test('actual normalized deletion guards reject a parent target and preserve the complete owned leaf request',async()=>{
 const {ownedLeafDelete,leadingSectionDeletion}=await import('../extension/mellum-owned-text.ts');
 const prompt='Delete Archive shelf > Spare slip. Retain the Archive shelf heading and its introductory paragraph.';
 assert.deepEqual(ownedLeafDelete(prompt),{section:'Archive shelf > Spare slip',parent:'Archive shelf'});
 assert.equal(ownedLeafDelete(prompt+' Then read Other.'),undefined);
 assert.equal(leadingSectionDeletion(prompt),'Archive shelf > Spare slip');
 assert.equal(leadingSectionDeletion('Delete Archive shelf > Spare slip. Then delete Archive shelf.'),undefined);
 const work=await mkdtemp(resolve(tmpdir(),'incise-leaf-scope-'));try{
  const path=resolve(work,'note.md');await copyFile(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/station.md'),path);const before=await readFile(path,'utf8');
  const grounding=new MellumGrounding(schemas);grounding.reset('In `note.md`: '+prompt,work);
  const packet=await runIncise(exec,binary,['outline',path]);await grounding.reader('md_outline',packet.payload,exec,binary);grounding.narrow({tools:mellumActionTools(schemas).map(op=>({type:'function',function:op.schema}))});
  const bad=prepareInvocation('section_edit',{path,action:'delete',section:{heading:'Field station > Archive shelf'},subtree:true},work).args,copy=structuredClone(bad);
  assert.throws(()=>grounding.guard('section_delete',path,String(packet.payload.hash),'section-delete',bad),/single explicit section path/);
  assert.deepEqual(bad,copy);assert.equal(await readFile(path,'utf8'),before);
  const good=prepareInvocation('section_edit',{path,action:'delete',section:{heading:'Field station > Archive shelf > Spare slip'},subtree:false},work).args;
  assert.doesNotThrow(()=>grounding.guard('section_delete',path,String(packet.payload.hash),'section-delete',good));
  const changed=await runIncise(exec,binary,['section-delete',path,'--args',JSON.stringify(good),'--if-match',String(packet.payload.hash)]);assert.equal(changed.code,0);
  assert.equal((await runIncise(exec,binary,['check',path])).payload.hash,changed.payload.hash);
  const cases=JSON.parse(await readFile(resolve(root,'bench/synthetic/mellum-kb-independent8-v1-20261204/cases.json'),'utf8')).cases;
  const {createHash}=await import('node:crypto');assert.equal(createHash('sha256').update(await readFile(path)).digest('hex'),cases.find((c:any)=>c.id==='archive-leaf').expected_sha256);
 }finally{await rm(work,{recursive:true,force:true});}
});
