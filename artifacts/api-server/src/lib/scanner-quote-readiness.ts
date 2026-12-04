/** Retry only read-only quote warmup, never financial dispatch. */
export async function waitForScannerQuote<T>(read:()=>Promise<T>,authorize:()=>Promise<unknown>,deadline:number,clock=Date.now,pause=(ms:number)=>new Promise<void>(resolve=>setTimeout(resolve,ms))):Promise<T>{
 let last:unknown=Error('MT5_QUOTES_UNAVAILABLE');
 while(clock()<deadline){
  await authorize();
  try{return await read();}catch(error){last=error;}
  if(clock()>=deadline)break;
  await pause(Math.min(250,deadline-clock()));
 }
 throw last;
}
