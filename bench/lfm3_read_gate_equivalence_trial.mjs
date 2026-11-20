/** CPU-only exact recorded-wire replay or scripted calls. No live fetch path exists. */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { createSession, run } from './pi_trial.mjs';
import { checkpointRecorder } from './lfm3_diagnostic_trial.mjs';

const request=JSON.parse(readFileSync(0,'utf8'));
const rounds=request.rounds??[request];
if(!rounds.length || rounds.some(r=>!Array.isArray(r.replayWires)&&!Array.isArray(r.mockCalls)))throw new Error('CPU replay responses are required for every round.');
const originalFetch=globalThis.fetch;
let count=0,roundIndex=0,inRound=0;
globalThis.fetch=async (_input,init)=>{
 if(typeof init?.body!=='string')throw new Error('Non-provider network request blocked.');
 const payload=JSON.parse(init.body);
 if(!Array.isArray(payload.messages))throw new Error('Unexpected network request blocked.');
 const round=rounds[roundIndex],index=inRound++;count++;
 writeFileSync(join(request.traceDir,`request-${String(count).padStart(4,'0')}.json`),init.body+'\n',{flag:'wx'});
 if(round.externalChange && index===0){
  execFileSync(process.env.INCISE_BIN,['section-append',request.fixture,'--section','Archive','--text','External concurrent update.','--quiet']);
  execFileSync(process.env.INCISE_BIN,['check',request.fixture,'--json']);
 }
 let wire;
 if(round.replayWires){
  if(index>=round.replayWires.length)throw new Error('Recorded responses exhausted; inference blocked.');
  wire=round.replayWires[index];
 }else{
  const call=round.mockCalls[index];
  const args=call?.currentSource?{...call.arguments,content:readFileSync(request.fixture,'utf8')}:call?.arguments;
  const delta=call?{tool_calls:[{index:0,id:`mock-${roundIndex}-${index}`,type:'function',function:{name:call.name,arguments:JSON.stringify(args)}}]}:{content:'Done.'};
  const chunks=[{choices:[{index:0,delta:{role:'assistant',...delta},finish_reason:null}]},
   {choices:[{index:0,delta:{},finish_reason:call?'tool_calls':'stop'}],usage:{prompt_tokens:1,completion_tokens:1,total_tokens:2}}]
   .map(c=>({id:`cpu-${roundIndex}-${index}`,object:'chat.completion.chunk',...c}));
  wire=chunks.map(c=>`data: ${JSON.stringify(c)}\n\n`).join('')+'data: [DONE]\n\n';
 }
 return new Response(wire,{status:200,headers:{'Content-Type':'text/event-stream'}});
};
let session,unsubscribe,result;
try{
 session=await createSession(request);unsubscribe=session.subscribe(checkpointRecorder(request));
 for(roundIndex=0;roundIndex<rounds.length;roundIndex++){
  inRound=0;const round=rounds[roundIndex];
  result=await run({...request,prompt:round.prompt??request.prompt,maxTurns:round.maxTurns??request.maxTurns},session);
  if(round.replayWires && inRound!==round.replayWires.length)throw new Error(`Replay consumed ${inRound}/${round.replayWires.length} responses.`);
 }
 process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify({...result,recorded_requests:count,cpu_replay:true})}\n`);
}finally{globalThis.fetch=originalFetch;unsubscribe?.();session?.dispose();}
