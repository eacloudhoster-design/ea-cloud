import {readLiveReceivingPermit,LIVE_COPY_PERMIT} from './live-copy-permit';
/** Dormant VPS queue consumer. Only an explicit bounded operator permit can boot it. */
import {readFileSync,lstatSync} from 'node:fs';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
const directory=process.env.CREDENTIALS_DIRECTORY;
if(!directory||process.env.NODE_TLS_REJECT_UNAUTHORIZED==='0')throw Error('PRIVATE_COPY_CREDENTIALS_REQUIRED');
const read=(name:string)=>readFileSync(join(directory,name),'utf8');
let permit=JSON.parse(read('copy-authorization'));
process.env.COPY_ENGINE_LIVE_PERMIT_FILE=LIVE_COPY_PERMIT;
function gate(){
 permit=readLiveReceivingPermit();
 process.env.COPY_ENGINE_RECEIVING_PERMIT_ACCOUNTS=JSON.stringify(permit.accounts);
 const path='/run/ea-cloud-execution-gate/state.json',m=lstatSync(path),parent=lstatSync('/run/ea-cloud-execution-gate');
 const mirror=JSON.parse(readFileSync(path,'utf8')),now=Date.now()/1000;
 if(!permit.idle&&(permit.protocol!=='ea-copy-session-v1'||permit.confirmed!==true||!Number.isFinite(permit.issued_at)||!Number.isFinite(permit.expires_at)||permit.issued_at>now||permit.expires_at<=now||permit.expires_at-permit.issued_at>3600||!Array.isArray(permit.accounts)||!permit.accounts.length)||m.isSymbolicLink()||parent.isSymbolicLink()||m.uid!==0||parent.uid!==0||((m.mode|parent.mode)&0o022)!==0||mirror.stops_active!==false||!Number.isFinite(mirror.observed_at)||!Number.isFinite(mirror.expires_at)||now<mirror.observed_at||now-mirror.observed_at>3||mirror.expires_at<=now||mirror.expires_at>mirror.observed_at+3){const error=Object.assign(Error('COPY_SESSION_OR_EMERGENCY_GATE_CLOSED'),{gateObservation:{now,permitIssuedAt:permit.issued_at,permitExpiresAt:permit.expires_at,observedAt:mirror.observed_at,mirrorExpiresAt:mirror.expires_at,stopsActive:mirror.stops_active}});throw error;}
}
gate();
const original=JSON.parse(read('backend.json'));const database=new URL(original.DATABASE_URL);database.searchParams.set('sslmode','verify-full');
if(!['postgres:','postgresql:'].includes(database.protocol)||typeof original.SESSION_SECRET!=='string'||original.SESSION_SECRET.length<16)throw Error('ORIGINAL_COPY_BACKEND_REQUIRED');
process.env.EA_DB_CONNECTION_IDLE_MS='120000';
process.env.EA_DB_CONNECTION_MIN='3';
// Shared Aiven service: 20 slots, 3 reserved; preserve controller/API headroom.
process.env.EA_DB_CONNECTION_MAX='3';
process.env.EA_DB_APPLICATION_NAME='ea-cloud-copier';
process.env.DATABASE_URL=database.href;process.env.SESSION_SECRET=original.SESSION_SECRET;
process.env.OBSERVER_MT5_VPS_TOKEN=read('engine-router-token').trim();process.env.OBSERVER_MT5_VPS_URL='http://127.0.0.1:8004';
process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS_FILE='/run/ea-engine-assignments/assignments.json';
process.env.EA_SIGNAL_WORKER_MODE='local';
process.env.COPY_ENGINE_RECEIVING_PERMIT_ACCOUNTS=JSON.stringify(permit.accounts);process.env.COPY_ENGINE_MULTI_ACCOUNT='1';delete process.env.EA_RELEASE_MODE;process.env.EA_MT5_MANAGEMENT_ONLY='0';
const {receivingSessions}=await import('./observer-vps');
// An idle permit has no recipients or dispatch authority. Do not couple
// database prewarming to an MT5 gateway that may still be binding its listener.
const active=permit.idle?[]:await receivingSessions();
if(!permit.idle&&(!active.length||active.some(v=>!permit.accounts.some((a:any)=>a.login===v.login&&a.server===v.server&&a.owner_id===v.owner_id))))throw Error('RECEIVING_SESSION_OUTSIDE_OPERATOR_PERMIT');
gate();
const {reconcileOnStartup,startWorker,stopWorker,drainWorker,wakeWorker}=await import('./signal-worker');
const {createSignalListener}=await import('./signal-notifications');
const {pool}=await import('@workspace/db');const {logger}=await import('./logger');
let ending=false;let timer:ReturnType<typeof setInterval>;
const listener=createSignalListener(()=>pool.connect(),()=>wakeWorker(logger),state=>logger.info({state},'[SignalWorker] notification connection'));
async function end(){if(ending)return;ending=true;clearInterval(timer);stopWorker();await listener.close();await drainWorker();await pool.end();process.exit(0);}
process.on('SIGTERM',()=>void end());process.on('SIGINT',()=>void end());
await reconcileOnStartup(logger);
// Retain all three budgeted connections: LISTEN plus two warm query clients.
const {warmExecutionPool}=await import('./warm-execution-pool');
await warmExecutionPool(pool);logger.info({total:pool.totalCount,idle:pool.idleCount},'Execution database connections prewarmed');
let dispatching=false;
function reconcileDispatch(){gate();if(permit.idle){if(dispatching){stopWorker();dispatching=false;}}else if(!dispatching){startWorker(logger);dispatching=true;wakeWorker(logger);}}
reconcileDispatch();void listener.start();
timer=setInterval(()=>{try{reconcileDispatch()}catch(error){logger.error({code:'COPY_SESSION_OR_EMERGENCY_GATE_CLOSED',gateObservation:(error as any)?.gateObservation??null},'Copier safety gate stopped dispatch');void end()}},500);
// systemctl Start must wait for verified DB access and consumer reconciliation.
if(process.env.NOTIFY_SOCKET)execFileSync('/usr/bin/systemd-notify',['--ready','--status=Authorized copier initialized'],{stdio:'ignore',timeout:5000});
