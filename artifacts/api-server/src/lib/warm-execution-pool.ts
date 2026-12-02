/** Read-only startup work, before READY/dispatch. No authorization is cached. */
export async function warmExecutionPool(pool:{connect:()=>Promise<{query:(sql:string)=>Promise<unknown>;release:(destroy?:boolean)=>void}>}){
 await Promise.all(Array.from({length:3},async()=>{
  const client=await pool.connect();let failed=true;
  try{await client.query('SELECT 1');failed=false;}finally{client.release(failed);}
 }));
}
