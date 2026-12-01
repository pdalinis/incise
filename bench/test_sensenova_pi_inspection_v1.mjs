import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtemp, copyFile, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';
import { inspectBeforeEdit } from './sensenova_pi_inspection_v1.ts';

test('table discovery and current-row inspection must share one input hash', async () => {
  const calls=[];
  const exec=async (_command,args) => { calls.push(args);return {code:0,stdout:JSON.stringify({ok:true,hash:'a'.repeat(64)}),stderr:'',killed:false}; };
  const table={heading:'Services'},where={Service:'gamma'};
  const report=await inspectBeforeEdit(exec,'incise','table-update-cell','a.md',{table,where});
  assert.equal(report.hash,'a'.repeat(64));
  assert.deepEqual(calls,[['tables','a.md','--json'],['rows','a.md','--args',JSON.stringify({table,where}),'--json']]);
  let count=0;
  await assert.rejects(inspectBeforeEdit(async()=>({code:0,stdout:JSON.stringify({hash:String(count++).repeat(64)}),stderr:'',killed:false}),
    'incise','table-update-cell','a.md',{table}),/changed during structural inspection/);
});

test('private Pi handler protects external changes and records genuine inspection on success', async () => {
  const root=resolve(import.meta.dirname,'..');
  const packagePath=process.env.INCISE_PI_INSPECTION_PACKAGE;
  assert.ok(packagePath,'Run with the private candidate package path');
  const binary=join(root,'target/release/incise');
  const previous={binary:process.env.INCISE_BIN,profile:process.env.INCISE_PROFILE};
  process.env.INCISE_BIN=binary;process.env.INCISE_PROFILE='auto';
  const directory=await mkdtemp(join(tmpdir(),'incise-pi-inspection-race-'));
  try {
    const path=join(directory,'table.md');await copyFile(join(root,'corpus/tables/aligned.md'),path);
    const plain=(command,args) => {
      const r=spawnSync(command,args,{encoding:'utf8',timeout:10000});
      return {code:r.status??1,stdout:r.stdout??'',stderr:r.stderr??'',killed:false};
    };
    const tools=new Map();const calls=[];let external;
    const args={path,action:'update-cell',table:{heading:'Components'},where:{Component:'widget'},column:'Status',value:'paused'};
    const pi={
      async exec(command,argv) {
        calls.push(argv);const result=plain(command,argv);
        if(argv[0]==='rows'&&!external) {
          const outside={...args,where:{Component:'widget-core'},column:'Owner',value:'external'};
          assert.equal(plain(binary,['table-update-cell',path,'--args',JSON.stringify(outside),'--json']).code,0);
          assert.equal(plain(binary,['check',path,'--json']).code,0);
          external=await readFile(path);
        }
        return result;
      },
      registerTool(tool) {tools.set(tool.name,tool);},registerCommand() {},on() {return ()=>{};},
      getActiveTools() {return ['read','bash','edit','write',...tools.keys()];},setActiveTools() {},
    };
    const {default:extension}=await import(pathToFileURL(join(packagePath,'extension/index.ts')).href);
    await extension(pi);
    const ctx={cwd:directory,model:{id:'sensenova-loop-9b-q8'}};
    await assert.rejects(tools.get('table_edit').execute('race',args,undefined,undefined,ctx),error=>error.kind==='stale');
    assert.ok(calls.at(-1).includes('--if-match'));
    assert.deepEqual(await readFile(path),external);
    // A subsequent intentional edit inspects the new state and succeeds.
    const result=await tools.get('table_edit').execute('fresh',args,undefined,undefined,ctx);
    assert.deepEqual(result.details.inspection.readers,['tables','rows']);
    assert.notEqual(result.details.inspection.hash,result.details.hash);
    assert.equal(plain(binary,['check',path,'--json']).code,0);
    assert.match((await readFile(path)).toString(),/paused/);
  } finally {
    if(previous.binary===undefined) delete process.env.INCISE_BIN;else process.env.INCISE_BIN=previous.binary;
    if(previous.profile===undefined) delete process.env.INCISE_PROFILE;else process.env.INCISE_PROFILE=previous.profile;
    await rm(directory,{recursive:true,force:true});
  }
});
