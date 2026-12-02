import {AsyncLocalStorage} from 'node:async_hooks';
const context=new AsyncLocalStorage<{start:number;startedAtMs:number;stages:Array<{stage:string;startMs:number;elapsedMs:number;ok:boolean}>}>();
/** Numeric timings only: never capture SQL, payloads, passwords or driver errors. */
export async function traceExecution<T>(run:()=>Promise<T>):Promise<T>{return context.run({start:performance.now(),startedAtMs:Date.now(),stages:[]},run);}
export async function executionStage<T>(stage:string,run:()=>PromiseLike<T>|T):Promise<T>{
 const trace=context.getStore();if(!trace)return await run();
 const start=performance.now();let ok=false;
 try{const value=await run();ok=true;return value;}finally{if(trace.stages.length<128)trace.stages.push({stage,startMs:Math.round(start-trace.start),elapsedMs:Math.round(performance.now()-start),ok});}
}
export function executionTrace(){const t=context.getStore();return t?{startedAtMs:t.startedAtMs,elapsedMs:Math.round(performance.now()-t.start),stages:[...t.stages],durationsOverlap:true}:null;}
