/** Notifications are hints only. Durable queue claims remain authoritative. */
export const SIGNAL_CHANNEL='ea_copy_signals';
export interface SignalListenerClient {
 query(text:string):Promise<unknown>;
 on(event:string,listener:(...args:any[])=>void):unknown;
 removeListener(event:string,listener:(...args:any[])=>void):unknown;
 release(destroy?:boolean):void;
}
export function createSignalListener(connect:()=>Promise<SignalListenerClient>,wake:()=>void,report:(state:string)=>void=()=>{}) {
 let closed=false,client:SignalListenerClient|null=null,retry:ReturnType<typeof setTimeout>|undefined,pending:Promise<void>|null=null,attempt=0;
 const notify=(message:any)=>{if(message?.channel===SIGNAL_CHANNEL&&!closed)wake();};
 const detach=(c:SignalListenerClient)=>{c.removeListener('notification',notify);c.removeListener('error',lost);c.removeListener('end',lost);};
 const schedule=()=>{if(closed||retry)return;retry=setTimeout(()=>{retry=undefined;void start();},Math.min(5000,200*2**Math.min(attempt++,5)));retry.unref?.();};
 const lost=()=>{const c=client;client=null;if(c){detach(c);c.on('error',()=>{});c.release(true);}report('disconnected');schedule();};
 function start():Promise<void>{
  if(closed||client)return Promise.resolve();if(pending)return pending;
  pending=(async()=>{let c:SignalListenerClient|undefined;try{
   c=await connect();if(closed){c.release();return;}
   client=c;c.on('error',lost);c.on('end',lost);c.on('notification',notify);
   await c.query('LISTEN '+SIGNAL_CHANNEL);
   if(closed||client!==c)return;
   attempt=0;report('connected');wake(); // Catch up commits missed before LISTEN/reconnect.
  }catch{if(c&&client===c){client=null;detach(c);c.on('error',()=>{});c.release(true);}report('connect_failed');schedule();}
  finally{pending=null;if(!closed&&!client&&!retry)schedule();}})();return pending;
 }
 async function close(){closed=true;if(retry)clearTimeout(retry);await pending;const c=client;client=null;if(c){detach(c);try{await c.query('UNLISTEN '+SIGNAL_CHANNEL);}finally{c.release();}}}
 return {start,close};
}
