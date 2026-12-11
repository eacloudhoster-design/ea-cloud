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
// Commands are serial; one connection preserves shared database headroom.
process.env.EA_DB_CONNECTION_MAX='1';
process.env.EA_DB_APPLICATION_NAME='ea-cloud-bot-controller';
if(process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'){
 const privateToken=(path:string)=>{const f=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW);try{const m=fstatSync(f);if(!m.isFile()||m.uid!==0||m.mode&0o077)throw Error('PRIVATE_EXECUTION_TOKEN_REQUIRED');return readFileSync(f,'utf8').trim();}finally{closeSync(f);}};
 process.env.OBSERVER_MT5_VPS_URL='http://127.0.0.1:8004';process.env.OBSERVER_MT5_VPS_TOKEN=privateToken('/etc/ea-cloud/engine-router/router-token');
 process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS_SOURCE='gateway';delete process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS;delete process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS_FILE;process.env.OBSERVER_MT5_ATOMIC_SYNC='1';
}
const {pool}=await import('@workspace/db');
import {createInterface} from 'node:readline';
const {runBotHostCommand}=await import('./bot-session-host-ops');
const allowed=new Set(['active-owner-snapshots','heartbeat-batch','copy-owners','watch','poll','validate-active','heartbeat','latest','authorize','claim','finish','prepare-policy','renew','source-package','activate-source','scanner-poll','scanner-authorize','scanner-execute','scanner-block','scanner-cleanup']);
try {
 for await(const line of createInterface({input:process.stdin,crlfDelay:Infinity})) {
  let output;
  try {
   if(Buffer.byteLength(line)>8192)throw Error('INVALID_HOST_COMMAND');
   const input=JSON.parse(line);if(!allowed.has(input.action))throw Error('INVALID_HOST_COMMAND');
   output=await runBotHostCommand(input);
  } catch(error) {
   const code=error instanceof Error&&['OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED','EXISTING_POLICY_REVIEW_REQUIRED','ACCOUNT_OWNERSHIP_REQUIRED','SCANNER_ACCESS_DENIED','SCANNER_WORKER_POLICY_REQUIRED','SCANNER_ORDER_BLOCKED','MT5_QUOTES_UNAVAILABLE'].includes(error.message)?error.message:'BOT_HOST_OPERATION_HELD';output={error:code};
  }
  process.stdout.write(JSON.stringify(output)+'\n');
 }
}finally{await pool.end();}
