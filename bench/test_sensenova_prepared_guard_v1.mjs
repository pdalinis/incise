import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtemp, copyFile, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';

test('prepared recovery names the active tool and closes completed and read-only mutations', async () => {
  const root=resolve(import.meta.dirname,'..'), packagePath=process.env.INCISE_PI_INSPECTION_PACKAGE??join(root,'plugins/pi');
  const saved={...process.env}, directory=await mkdtemp(join(tmpdir(),'incise-prepared-guard-'));
  process.env.INCISE_BIN=saved.INCISE_BIN??join(root,'target/debug/incise');process.env.INCISE_PROFILE='auto';delete process.env.INCISE_MODEL_FAMILY;
  try {
    const path=join(directory,'table.md');await copyFile(join(root,'corpus/tables/aligned.md'),path);
    const handlers=new Map(),tools=new Map();let active=['read','bash','edit','write'];
    const pi={
      async exec(command,args) {const r=spawnSync(command,args,{encoding:'utf8'});return {code:r.status??1,stdout:r.stdout??'',stderr:r.stderr??'',killed:false};},
      registerTool(tool) {tools.set(tool.name,tool);active.push(tool.name);},registerCommand() {},
      on(name,fn) {handlers.set(name,[...(handlers.get(name)??[]),fn]);return ()=>{};},
      getActiveTools() {return [...active];},setActiveTools(names) {active=[...names];},
    };
    const {default:extension}=await import(pathToFileURL(join(packagePath,'extension/index.ts')).href);await extension(pi);
    const ctx={cwd:directory,model:{id:'sensenova-loop-9b-q8'}};
    async function start(prompt) {
      const options={selectedTools:[...active],hiddenTools:[],toolSnippets:{},toolGuidelines:{},promptGuidelines:[],sections:{}};
      for(const fn of handlers.get('before_agent_start')??[]) await fn({type:'before_agent_start',prompt,systemPrompt:'Operator',systemPromptOptions:options},ctx);
    }
    async function guard(name,input) {
      for(const fn of handlers.get('tool_call')??[]) {const result=await fn({toolName:name,input},ctx);if(result?.block)return result;}
    }
    await start(`Tables in \`${path}\`:\n\nRemove the gadget row from the Components table.`);
    assert.ok(active.includes('table_delete_row_target'));
    for(const name of ['edit','table_edit','list_edit']) assert.match((await guard(name,{path})).reason,/table_delete_row_target/);
    assert.match((await guard('bash',{command:`incise table-delete-row '${path}' --table Components --where Component=gadget`})).reason,/table_delete_row_target/);
    assert.equal(await guard('bash',{command:`incise table-delete-row '${path}' --help`}),undefined);
    assert.equal(await guard('bash',{command:`incise table-delete-row '${path}' --table Components --where Component=gadget --dry-run`}),undefined);
    assert.equal(await guard('table_delete_row_target',{}),undefined);
    const result=await tools.get('table_delete_row_target').execute('prepared',{},undefined,undefined,ctx);
    assert.equal(result.details.changed,true);
    let checked;
    for(const fn of handlers.get('tool_result')??[]) checked=await fn({toolName:'table_delete_row_target',content:result.content,details:result.details,isError:false},ctx)??checked;
    assert.equal(checked.details.verification.verified,true);
    assert.match((await guard('edit',{path})).reason,/already completed/);
    assert.match((await guard('bash',{command:`incise table-delete-row '${path}' --table Components --where Component=widget`})).reason,/already completed/);
    const final=await readFile(path);
    await start(`Tables in \`${path}\`:\n\nShow all rows from the Components table.`);
    assert.ok(active.includes('table_query'));
    for(const name of ['write','table_edit']) assert.match((await guard(name,{path})).reason,/read-only.*table_query/);
    const payload={messages:[{role:'user',content:'Show all rows from the Components table.'}],tools:active.map(name=>({type:'function',function:{name}})),temperature:1,max_tokens:4096};
    async function request() {
      let selected=payload;
      for(const fn of handlers.get('before_provider_request')??[]) selected=await fn({payload:selected},ctx)??selected;
      return selected;
    }
    assert.deepEqual((await request()).tool_choice,{type:'function',function:{name:'table_query'}});
    assert.match((await guard('read',{path})).reason,/table_query.*not executed/);
    const queried=await tools.get('table_query').execute('read-binding',{},undefined,undefined,ctx);
    assert.equal(queried.terminate,true);assert.equal(queried.details.changed,false);
    assert.match(queried.content[0].text,/widget-core/);
    assert.deepEqual(await readFile(path),final);
    assert.equal((await request()).tool_choice,undefined);
    assert.equal(await guard('write',{path:join(directory,'code.ts'),content:'const n=1;'}),undefined);
    await start(`In ${path}, add frontmatter key title (string "alpha"). Preserve the body.`);
    assert.match((await guard('frontmatter_edit',{path,action:'set',key:'title',value:'"alpha"'})).reason,/current request explicitly assigns/);
    assert.equal(await guard('frontmatter_edit',{path,action:'set',key:'title',value:'alpha'}),undefined);
    await start(`Add an unchecked task "literal task" under Tasks in ${path}. Preserve the body.`);
    assert.match((await guard('list_edit',{path,action:'add-item',text:'Literal task'})).reason,/exact item content/);
    assert.equal(await guard('list_edit',{path,action:'add-item',text:'literal task'}),undefined);
    assert.deepEqual(await readFile(path),final);
    await start(`Tables in \`${path}\`:\n\nShow all rows from the Components table. Then explain what the data means.`);
    assert.equal((await request()).tool_choice,undefined);
    assert.equal(await guard('read',{path}),undefined);
    await start(`Tables in \`${path}\`:\n\nShow all rows from the Components table.`);
    assert.ok((await request()).tool_choice);
    const inspected=JSON.parse(spawnSync(process.env.INCISE_BIN,['rows',path,'--table','Components','--json'],{encoding:'utf8'}).stdout);
    const changed=spawnSync(process.env.INCISE_BIN,['table-update-cell',path,'--table','Components','--where','Component=widget','--column','Status','--value','external','--if-match',inspected.hash,'--json'],{encoding:'utf8'});
    assert.equal(changed.status,0);assert.equal(spawnSync(process.env.INCISE_BIN,['check',path,'--json']).status,0);
    await assert.rejects(tools.get('table_query').execute('stale-read-binding',{},undefined,undefined,ctx),/changed after table resolution/);
    assert.equal((await request()).tool_choice,undefined);
    assert.equal(await guard('read',{path}),undefined);
  } finally {
    for(const key of ['INCISE_BIN','INCISE_PROFILE','INCISE_MODEL_FAMILY']) {if(saved[key]===undefined)delete process.env[key];else process.env[key]=saved[key];}
    await rm(directory,{recursive:true,force:true});
  }
});
