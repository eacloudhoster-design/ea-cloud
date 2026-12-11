/** Root-only shared-DB command bridge; no HTTP listener, SDK or order operations. */
import {readFileSync,openSync,fstatSync,closeSync,constants} from 'node:fs';
import {createHash} from 'node:crypto';
process.on('uncaughtException',()=>{process.stderr.write('PRIVATE_BOT_HOST_UNAVAILABLE\n');process.exit(1);});
process.on('unhandledRejection',()=>{process.stderr.write('PRIVATE_BOT_HOST_UNAVAILABLE\n');process.exit(1);});
const path=process.env.EA_ENGINE_DATABASE_CONFIG;
if(process.getuid?.()!==0||!path||process.env.NODE_TLS_REJECT_UNAUTHORIZED==='0')throw Error('PRIVATE_BOT_HOST_REQUIRED');
const fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW);let binding;
try{const s=fstatSync(fd);if(s.uid!==0||s.mode&0o077||s.size>32768)throw Error();binding=JSON.parse(readFileSync(fd,'utf8'));}finally{closeSync(fd);}
const url=new URL(binding.DATABASE_URL);url.searchParams.set('sslmode','verify-full');process.env.DATABASE_URL=url.href;process.env.SESSION_SECRET=binding.SESSION_SECRET;
process.env.EA_DB_CONNECTION_MAX='1';process.env.EA_DB_APPLICATION_NAME='ea-cloud-enrollment-maintenance';
const {pool}=await import('@workspace/db');
const enrollmentActions=new Set(['refresh-master-verification','defer-provisioning-capacity','provision-once','reconcile-provisioning','inspect-readonly-enrollment','finalize-readonly-enrollment']);
const stream=process.argv.includes('--serve-enrollment');
let input:any;
if(!stream){const chunks:Buffer[]=[];let size=0;for await(const c of process.stdin){size+=c.length;if(size>8192)throw Error('INVALID_HOST_COMMAND');chunks.push(c);}input=JSON.parse(Buffer.concat(chunks).toString());}
if(stream||enrollmentActions.has(input.action)){
 const privateToken=(file:string)=>{const f=openSync(file,constants.O_RDONLY|constants.O_NOFOLLOW);try{const s=fstatSync(f);if(!s.isFile()||s.uid!==0||s.mode&0o077||s.size>4096)throw Error('PRIVATE_PROVISIONER_BINDING_REQUIRED');return readFileSync(f,'utf8').trim();}finally{closeSync(f);}};
 process.env.MT5_ACCOUNT_INVENTORY='1';process.env.MT5_SELF_SERVICE_PROVISIONING='1';process.env.MT5_LIVE_READONLY_ACCOUNTS='1';
 process.env.MT5_PROVISIONER_URL='http://127.0.0.1:10040';process.env.MT5_PROVISIONER_TOKEN=privateToken('/etc/ea-cloud/private-provisioner/token');
 process.env.MT5_VPS_URL='http://127.0.0.1:8005';process.env.MT5_VPS_TOKEN=privateToken('/etc/ea-cloud/readonly-relay/relay-token');
 delete process.env.RENDER;delete process.env.MT5_ACCESS_CLIENT_ID;delete process.env.MT5_ACCESS_CLIENT_SECRET;delete process.env.MT5_ACCESS_REQUIRED;
}
const {runBotHostCommand}=await import('./bot-session-host-ops');
async function execute(input:any){
 try{return await runBotHostCommand(input);}catch(error){
  const allowed=['OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED','EXISTING_POLICY_REVIEW_REQUIRED','ACCOUNT_OWNERSHIP_REQUIRED','SCANNER_ACCESS_DENIED','SCANNER_WORKER_POLICY_REQUIRED','SCANNER_ORDER_BLOCKED','MT5_QUOTES_UNAVAILABLE'];
  const code=error instanceof Error&&allowed.includes(error.message)?error.message:'BOT_HOST_OPERATION_HELD';
  if(!stream)process.exitCode=1;return {error:code};
 }
}
try{
 if(stream){
  const {createInterface}=await import('node:readline');
  for await(const line of createInterface({input:process.stdin,crlfDelay:Infinity})){
   let result:any;
   try{if(Buffer.byteLength(line)>8192)throw Error();const command=JSON.parse(line);if(!enrollmentActions.has(command.action))throw Error();result=await execute(command);}catch{result={error:'INVALID_HOST_COMMAND'};}
   process.stdout.write(JSON.stringify(result)+'\n');
  }
 }else process.stdout.write(JSON.stringify(await execute(input)));
}finally{await pool.end();}
