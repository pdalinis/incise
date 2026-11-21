#!/usr/bin/env node
/** Scripted preflight or live local inference with full copied-wiki checkpoints. */
import { createHash } from 'node:crypto';
import { copyFileSync, lstatSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { realpath } from 'node:fs/promises';
import { dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createSession, run } from './pi_trial.mjs';
import { responseCapture } from './lfm3_profile_capture.mjs';
import { responseAudit } from './wiki_capture_audit.mjs';

process.umask(0o077);
const request=JSON.parse(readFileSync(0,'utf8'));
const scripted=request.mode==='scripted';
if((!scripted&&request.mode!=='live') || (scripted&&!Array.isArray(request.mockCalls)) || (!scripted&&request.mockCalls!==undefined))throw new Error('Choose an explicit scripted or live wiki trial.');
if(['rubric','expected_files','goldens','tasks'].some(k=>Object.hasOwn(request,k)))throw new Error('Grading data must never enter a model worker input.');
if(request.endpoint!==(scripted?'http://127.0.0.1:1/v1':'http://127.0.0.1:8082/v1'))throw new Error('The wiki worker permits only the declared local endpoint.');
if(request.extension!==fileURLToPath(new URL('./wiki_host_extension.ts',import.meta.url)))throw new Error('Use the shared copied-wiki host.');
if(await realpath(request.cwd)!==request.cwd || process.env.INCISE_WIKI_CWD!==request.cwd)throw new Error('Use one canonical copied cwd for the host and model.');
for(const path of [request.agentDir,request.traceDir]){
 const rel=relative(request.cwd,resolve(path));if(!rel||(!isAbsolute(rel)&&rel.split(/[\\/]/)[0]!=='..'))throw new Error('Agent state and traces must stay outside the model-visible wiki.');
}
if(!Number.isInteger(request.maxTurns)||request.maxTurns<1||request.maxTurns>32||!Number.isFinite(request.deadlineSeconds)||request.deadlineSeconds<1||request.deadlineSeconds>1800)throw new Error('Freeze bounded turn and deadline limits.');
const cachePolicy=request.cachePolicy??'disabled';
if(!['disabled','within-session'].includes(cachePolicy))throw new Error('Choose a declared prompt-cache policy.');
const readStatus=request.readStatus??'plain';
if(!['plain','eof'].includes(readStatus)||(process.env.INCISE_WIKI_READ_STATUS??'plain')!==readStatus)throw new Error('Worker and host reader mode differ.');

const originalFetch=globalThis.fetch;let count=0;
const expectedFirst=request.firstRequestCapsule?JSON.parse(readFileSync(request.firstRequestCapsule,'utf8')):undefined;
if(expectedFirst)expectedFirst.seed=request.seed;
let firstSeen=false;
let providerGuardError;
function refuseProvider(message){providerGuardError=new Error(message);throw providerGuardError;}
const allowedFetch=async(input,init)=>{
 const url=new URL(typeof input==='string'?input:input instanceof URL?input.href:input.url);
 if(url.origin!=='http://127.0.0.1:8082'||!['/v1/chat/completions','/slots'].includes(url.pathname))refuseProvider('Non-model network access refused.');
 if(url.pathname==='/v1/chat/completions'&&!firstSeen){
  firstSeen=true;
  if(!expectedFirst||JSON.stringify(JSON.parse(init.body))!==JSON.stringify(expectedFirst))refuseProvider('First provider request differs from the preregistered CPU capsule; inference refused.');
 }
 return originalFetch(input,{...init,redirect:'error'});
};
if(request.captureAudit!==undefined&&request.captureAudit!=='terminal-v1')throw new Error('Unknown byte-capture audit policy.');
const audit=request.captureAudit==='terminal-v1'?responseAudit(request,allowedFetch):undefined;
const capture=responseCapture(request,audit?.fetch??allowedFetch);
const providerFetch=scripted?async(_input,init)=>{
 if(typeof init?.body!=='string'||!Array.isArray(JSON.parse(init.body).messages))throw new Error('Unexpected network call in scripted wiki trial.');
 const index=count++;if(index>request.mockCalls.length)throw new Error('Scripted responses exhausted; no live fallback exists.');
 writeFileSync(join(request.traceDir,`request-${String(count).padStart(4,'0')}.json`),init.body+'\n',{flag:'wx'});
 const call=request.mockCalls[index];const delta=call?{tool_calls:[{index:0,id:`mock-${index}`,type:'function',function:{name:call.name,arguments:JSON.stringify(call.arguments)}}]}:{content:'Done.'};
 const chunks=[{choices:[{index:0,delta:{role:'assistant',...delta},finish_reason:null}]},{choices:[{index:0,delta:{},finish_reason:call?'tool_calls':'stop'}],usage:{prompt_tokens:1,completion_tokens:1,total_tokens:2}}]
  .map(c=>({id:`cpu-${index}`,object:'chat.completion.chunk',...c}));
 return new Response(chunks.map(c=>`data: ${JSON.stringify(c)}\n\n`).join('')+'data: [DONE]\n\n',{headers:{'Content-Type':'text/event-stream'}});
}:capture.fetch;
let providerRequests=0;
globalThis.fetch=async(input,init)=>{
 if(cachePolicy==='within-session'&&typeof init?.body==='string'){
  const payload=JSON.parse(init.body);
  if(Array.isArray(payload.messages)){
   payload.cache_prompt=providerRequests++>0;
   init={...init,body:JSON.stringify(payload)};
  }
 }
 return providerFetch(input,init);
};

function snapshot(){
 const files={},paths={};
 function visit(dir){for(const entry of readdirSync(dir,{withFileTypes:true})){
  const path=join(dir,entry.name),name=relative(request.cwd,path).split('\\').join('/');
  if(entry.isSymbolicLink())throw new Error('Checkpoint found a symlink; preserve and stop.');
  if(entry.isDirectory())visit(path);
  else if(entry.isFile()&&lstatSync(path).isFile()){const bytes=readFileSync(path);files[name]=createHash('sha256').update(bytes).digest('hex');paths[name]=path;}
  else throw new Error('Checkpoint found a special file; preserve and stop.');
 }}
 visit(request.cwd);return {files,paths};
}
let session,unsubscribe,timer,abortPromise,checkpointError,timedOut=false,turn=0,previous=snapshot().files;
writeFileSync(join(request.traceDir,'initial-files.json'),JSON.stringify(previous)+'\n',{flag:'wx'});
try{
 session=await createSession(request);
 const boundary=globalThis[Symbol.for('incise.private-wiki-boundary')];
 if(!boundary||boundary.root!==request.cwd)throw new Error('Copied-wiki boundary did not load.');
 unsubscribe=session.subscribe(event=>{
  if(event.type!=='turn_end'||++turn>request.maxTurns)return;
  try{
   const current=snapshot(),changed=Object.keys(current.files).filter(n=>current.files[n]!==previous[n]);
   const dir=join(request.traceDir,`turn-${String(turn).padStart(4,'0')}`);mkdirSync(dir,{mode:0o700});
   for(const name of changed){const dest=join(dir,'documents',name);mkdirSync(dirname(dest),{recursive:true,mode:0o700});copyFileSync(current.paths[name],dest);}
   writeFileSync(join(dir,'checkpoint.json'),JSON.stringify({turn,files:current.files,changed,deleted:Object.keys(previous).filter(n=>!Object.hasOwn(current.files,n)),message:event.message,tool_results:event.toolResults??[]})+'\n',{flag:'wx'});
   previous=current.files;
  }catch(error){checkpointError=error;abortPromise??=session.abort();}
 });
 timer=setTimeout(()=>{timedOut=true;abortPromise??=session.abort();},request.deadlineSeconds*1000);
 const result=await run(request,session);if(abortPromise)await abortPromise;
 if(providerGuardError)throw providerGuardError;
 let captureError;
 if(!scripted){try{await capture.drain();}catch(error){if(!timedOut&&!result.capped)throw error;captureError=String(error);}}
 if(audit)await audit.drain();
 if(checkpointError)throw checkpointError;
 writeFileSync(join(request.traceDir,'host-audit.json'),JSON.stringify({audit:boundary.audit,checks:boundary.checks})+'\n',{flag:'wx'});
 const final=snapshot();
 process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify({...result,timed_out:timedOut,capture_error:captureError,cpu_scripted:scripted,recorded_requests:scripted?count:capture.count,final_files:final.files,observer_checks:boundary.checks.length,denied_host_operations:boundary.audit.filter(a=>!a.allowed).length})}\n`);
}finally{clearTimeout(timer);globalThis.fetch=originalFetch;unsubscribe?.();session?.dispose();}
