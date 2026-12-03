#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const input = JSON.parse(readFileSync(0, 'utf8'));
const sdk = await import(pathToFileURL(input.sdk).href);
const {createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager} = sdk;
const loader = new DefaultResourceLoader({
  cwd: input.project, agentDir: input.agentDir,
  additionalExtensionPaths: [input.extension], additionalSkillPaths: [input.skills],
  noExtensions: true, noSkills: false, noPromptTemplates: true, noThemes: true,
  noContextFiles: false, disabledBuiltinExtensions: ['mcp'],
});
await loader.reload();
const runtime = await ModelRuntime.create({authPath:join(input.agentDir,'auth.json'),modelsPath:join(input.agentDir,'models.json')});
const definition = {...input.model, samplingParams:{...input.model.samplingParams,seed:input.seed}};
runtime.registerProvider('incise-local-everyday', {baseUrl:input.endpoint,api:'openai-completions',apiKey:'local-benchmark',models:[definition]});
await runtime.refresh({allowNetwork:false});
const model = runtime.getModel('incise-local-everyday', input.model.id);
if (!model) throw new Error('Local model registration failed');
const settings=SettingsManager.inMemory({retry:{enabled:false}});
settings.setCacheWarmingMode('off');
const manager=input.sessionFile ? SessionManager.open(input.sessionFile, input.sessions, input.project) : SessionManager.create(input.project,input.sessions);
const {session}=await createAgentSession({cwd:input.project,agentDir:input.agentDir,model,thinkingLevel:'off',modelRuntime:runtime,
  resourceLoader:loader,sessionManager:manager,settingsManager:settings,
  tools:['+grep','+find','+ls']});
const extensionErrors=[];
await session.bindExtensions({onError:(error)=>extensionErrors.push(error)});
const events=[];let turns=0;let capped=false;let error=null;let abort;
const timer=setTimeout(()=>{capped=true;abort=session.abort();},input.budgetMs);
const unsubscribe=session.subscribe((event)=>{
  if (['turn_start','turn_end','tool_execution_start','tool_execution_end','message_end','extension_error','agent_end'].includes(event.type)) events.push(event);
  if(event.type==='turn_end' && ++turns>=input.maxTurns && session.isStreaming){capped=true;abort=session.abort();}
});
const providerObservations=[];const capabilityObservations=[];
const originalFetch=globalThis.fetch;
globalThis.fetch=async(input,init)=>{
  if(typeof init?.body==='string'){
    try{const payload=JSON.parse(init.body);const url=new URL(typeof input==='string'?input:input.url??String(input));if(Array.isArray(payload.messages)){const target=url.pathname.endsWith('/chat/completions')?providerObservations:capabilityObservations;target.push({payload,activeTools:session.getActiveToolNames(),path:url.pathname});}}catch{}
  }
  return originalFetch(input,init);
};
const start=performance.now();
try {await session.prompt(input.prompt);} catch(e){error=String(e);}
finally {clearTimeout(timer);if(abort)await abort;unsubscribe();globalThis.fetch=originalFetch;}
const messages=session.messages;
const last=messages.at(-1);
const text=(content)=>typeof content==='string'?content:(content??[]).filter(p=>p.type==='text').map(p=>p.text).join('');
const ending=events.filter(e=>e.type==='tool_execution_end').at(-1);
const native=ending?.result?.terminate===true&&!ending.isError?{name:ending.toolName,text:text(ending.result.content),details:ending.result.details}:null;
const result={sessionId:manager.getSessionId(),sessionFile:manager.getSessionFile(),resumedSessionFile:input.sessionFile??null,
  events,messages,providerObservations,capabilityObservations,extensionErrors,error,capped,elapsed_s:(performance.now()-start)/1000,
  final_content:last?.role==='assistant'?text(last.content):'',
  native_completion:native,
  contextFiles:loader.getAgentsFiles().agentsFiles,
  model:input.model.id,activeTools:session.getActiveToolNames()};
session.dispose();
process.stdout.write('INCISE_PI_EVERYDAY_RESULT='+JSON.stringify(result)+'\n');
