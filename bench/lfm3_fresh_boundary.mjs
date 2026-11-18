/** CPU-only boundary and stale-source audit; never invokes a model. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { readFile, writeFile, mkdir, copyFile, mkdtemp, realpath } from 'node:fs/promises';
import { resolve, dirname, join } from 'node:path';
import { tmpdir } from 'node:os';
import { resolveQuery as previous } from './lfm3_read_report.ts';
import { resolveQuery as candidate } from './lfm3_strict_query.ts';
import extension, { READ_SUFFIX } from './lfm3_read_report_v2.ts';
import { parseTableSummary } from '../plugins/pi/extension/safe-routed.ts';
const exec = promisify(execFile);
const config = JSON.parse(await readFile(process.argv[2], 'utf8'));
const { root, binary, output } = config;
const work = await realpath(await mkdtemp(join(tmpdir(), 'incise-fresh-boundary-')));
const records = [];
const run = async (op, path, args) => exec(binary, [op, path, ...(args ? ['--args', JSON.stringify(args)] : []), '--json']);
const registry = config.tasks.find(t => t.id === 'fresh-read-high-priority').fixture;
const inspected = JSON.parse((await run('tables', resolve(root, registry))).stdout);
const entries = parseTableSummary(inspected.text);
const unsafe = [
 ['or','Which packages in the Packages table are priority high OR priority low?'],
 ['unparsed-owner','Which packages in the Packages table are priority high and owned by Nia?'],
 ['contradictory','Which packages in the Packages table are priority high AND priority low?'],
 ['repeated-identical','Which packages in the Packages table are priority high AND priority high?'],
 ['extra-sentence','Which packages in the Packages table are priority high? Return only the first match.'],
 ['comparison','Which packages in the Packages table are priority high and version later than 7.0.0?'],
 ['unknown-column','Which packages in the Packages table are priority high AND department sales?'],
 ['sorting','Which packages in the Packages table are priority high sorted by version?'],
 ['limit','Which packages in the Packages table are priority high LIMIT 1?'],
 ['prefix-not','Which packages in the Packages table are not priority high?'],
 ['duplicate-second-value','Which packages in the Packages table are priority high and priority low and owner Nia?'],
 ['whole-table-extra','List every component in the Components table with its status and owner, excluding retired rows.'],
 ['whole-table-adjective','List every active component in the Components table with its status and owner.'],
 ['unknown-projection','Which packages in the Packages table are priority high? Give their names and secret codes.'],
 ['trailing-and','Which packages in the Packages table are priority high AND?'],
 ['unsupported-paraphrase','Show only critical packages and explain their ownership.'],
];
for (const [id, instruction] of unsafe) {
 const old = previous(entries, instruction), next = candidate(entries, instruction);
 records.push({id, kind:'unsupported-query', instruction, previous_query:old ?? null, candidate_query:next ?? null, pass:next === undefined});
}
const duplicate = entries.flatMap(t => t.heading.endsWith(' > Packages') ? [t, {...t, heading:'Archive > Packages'}] : [t]);
records.push({id:'ambiguous-leaf-heading',kind:'unsupported-query',pass:candidate(duplicate,'Which packages in the Packages table are priority high?')===undefined});
const duplicateColumn = [{heading:'X > Packages',ordinal:0,columns:['Priority','priority']}];
records.push({id:'ambiguous-column',kind:'unsupported-query',pass:candidate(duplicateColumn,'Which packages in the Packages table are priority high?')===undefined});
for (const task of [...config.tasks.filter(t => t.family === 'table-get'), ...config.retention]) {
 const result = JSON.parse((await run('tables',resolve(root,task.fixture))).stdout);
 const query = candidate(parseTableSummary(result.text), task.instruction);
 const expected = {...task.ideal_call.args, table:{heading:task.expect_heading,ordinal:task.ideal_call.args.table.ordinal ?? 0}};
 records.push({id:task.id,kind:'supported-query',query:query ?? null,expected,pass:JSON.stringify(sort(query))===JSON.stringify(sort(expected))});
}
function sort(v) { return v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])) : v; }

async function loaded(task, name, injection) {
 const cwd = await mkdtemp(join(work,name+'-'));
 const path = resolve(cwd,task.fixture);await mkdir(dirname(path),{recursive:true});await copyFile(resolve(root,task.fixture),path);
 Object.assign(process.env,{INCISE_BIN:binary,INCISE_PROFILE:'lfm3-routed',INCISE_LFM3_ARM:'incise',INCISE_LFM3_HIDE_NATIVE_WRITES:'1',INCISE_LFM3_HOST_REPORT:'1',INCISE_LFM3_CWD:cwd,INCISE_LFM3_FIXTURE:task.fixture});
 const tools=new Map(),handlers=[];let active=['read','edit','write'];let injected=false;
 const pi={registerTool(t){tools.set(t.name,t);},registerCommand(){},on(n,fn){if(n==='before_agent_start')handlers.push(fn);},getActiveTools(){return active;},setActiveTools(n){active=n;},
  async exec(command,args){try {const r=await exec(command,args,{cwd});
   if(injection && !injected && args[0]==='rows'){injected=true;await run('section-append',path,{section:{heading:'Archive'},text:'External concurrent update.'});}
   return {...r,code:0,killed:false};}catch(e){return {stdout:e.stdout??'',stderr:e.stderr??'',code:e.code??1,killed:false};}}};
 await extension(pi);
 const prompt=`File: \`${task.fixture}\`\n\n${task.instruction}\n\nMake only the requested change. Preserve all other file content and formatting.${task.family==='table-get' ? '\n'+READ_SUFFIX.split('\n')[1] : ''}`;
 let event={prompt,systemPrompt:'CPU-only guarded route test.'};
 for(const fn of handlers){const r=await fn(event,{cwd,model:{id:'lfm3-1.7b-q8'}});if(r?.systemPrompt)event.systemPrompt=r.systemPrompt;}
 return {path,tools,active:()=>active};
}
const readTask=config.tasks.find(t=>t.id==='fresh-read-high-priority');
const editTask=config.tasks.find(t=>t.id==='fresh-add-component');
for(const [id,task] of [['stale-read-before-execution',readTask],['stale-edit-before-execution',editTask]]) {
 const host=await loaded(task,id);const name=task.family==='table-get'?'report_table':host.active().find(n=>n.endsWith('_target'));
 assert(name && host.tools.has(name));
 await run('section-append',host.path,{section:{heading:'Archive'},text:'External concurrent update.'});
 const expected=await readFile(host.path,'utf8');let error;
 try {await host.tools.get(name).execute('cpu',{},new AbortController().signal);}catch(e){error=String(e);}
 records.push({id,kind:'guard',error,pass:!!error && (await readFile(host.path,'utf8'))===expected});
}
{
 const host=await loaded(readTask,'stale-read-during-query',true);let error;
 try {await host.tools.get('report_table').execute('cpu',{});}catch(e){error=String(e);}
 records.push({id:'stale-read-during-query',kind:'guard',error,pass:/changed/i.test(error??'')});
}
{
 const host=await loaded(readTask,'concurrent-report');const before=await readFile(host.path,'utf8');
 const tool=host.tools.get('report_table');
 const results=await Promise.allSettled([tool.execute('cpu-1',{}),tool.execute('cpu-2',{})]);
 let repeat;try{await tool.execute('cpu-3',{});}catch(e){repeat=String(e);}
 records.push({id:'concurrent-and-repeated-report',kind:'guard',statuses:results.map(r=>r.status),pass:results.filter(r=>r.status==='fulfilled').length===1 && !!repeat && (await readFile(host.path,'utf8'))===before && JSON.stringify(host.active())==='["read"]'});
}
const source_hashes = Object.fromEntries(await Promise.all(['bench/lfm3_fresh_boundary.mjs','bench/lfm3_strict_query.ts','bench/lfm3_read_report_v2.ts','bench/lfm3_read_report.ts','bench/lfm3_fresh_tasks_v1.json',...new Set(config.tasks.map(t=>t.fixture))].map(async name=>[name,createHash('sha256').update(await readFile(resolve(root,name))).digest('hex')])));
const evidence={source_hashes,scope:'CPU-only complete-query and stale-source audit; no model inference.',created_at:new Date().toISOString(),records,failures:records.filter(r=>!r.pass),previous_unsupported_routes:records.filter(r=>r.kind==='unsupported-query'&&r.previous_query).length};
await writeFile(output,JSON.stringify(evidence,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({cases:records.length,failures:evidence.failures,previous_unsupported_routes:evidence.previous_unsupported_routes}));
assert.equal(evidence.failures.length,0);
