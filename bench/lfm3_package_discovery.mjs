/** CPU-only compilation through the frozen package archives; no inference. */
import { pathToFileURL } from 'node:url';
import { readFile, writeFile, mkdtemp, mkdir, copyFile, realpath } from 'node:fs/promises';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { resolve, dirname, join } from 'node:path';
const exec=promisify(execFile);
const config=JSON.parse(await readFile(process.argv[2],'utf8'));
const rows=[];
for(const condition of config.conditions){
 const {default:extension}=await import(pathToFileURL(config.extensions[condition]).href);
 for(const task of config.tasks){
  const cwd=await realpath(await mkdtemp(join(config.work,'discovery-')));
  const path=resolve(cwd,task.fixture);await mkdir(dirname(path),{recursive:true});await copyFile(resolve(config.root,task.fixture),path);
  const tools=new Map(),handlers=[];let active=['read','edit','write',...config.standard];
  const pi={registerTool(t){tools.set(t.name,t);},registerCommand(){},on(n,f){if(n==='before_agent_start')handlers.push(f);},getActiveTools(){return active;},setActiveTools(n){active=n;},async exec(c,a){try{return {...await exec(c,a,{cwd}),code:0,killed:false};}catch(e){return {stdout:e.stdout??'',stderr:e.stderr??'',code:e.code??1,killed:false};}}};
  Object.assign(process.env,{INCISE_BIN:config.binary,INCISE_PROFILE:config.profile??'lfm3-routed'});
  await extension(pi);
  let event={prompt:task.prompt,systemPrompt:'CPU package route discovery.'};
  for(const fn of handlers){const r=await fn(event,{cwd,model:{id:'lfm3-1.7b-q8'}});if(r?.systemPrompt)event.systemPrompt=r.systemPrompt;}
  const target=active.filter(n=>tools.has(n)&&!config.standard.includes(n));
  rows.push({task_id:task.id,condition,target:target.length===1?target[0]:null,active_tools:active});
 }
}
await writeFile(config.output,JSON.stringify({rows},null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({cases:rows.length,routed:rows.filter(r=>r.target).length}));
