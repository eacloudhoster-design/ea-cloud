import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {randomBytes,createHash,randomUUID} from 'node:crypto';
import {build} from '../../artifacts/api-server/node_modules/esbuild/lib/main.js';
import express from '../../artifacts/api-server/node_modules/express/index.js';
import {sessionFixture} from './helpers/browser-session-fixture.mjs';
import {appRequest} from './helpers/in-process-http.mjs';
test('real browser sessions, owned engine status, strict broker proof and account binding', {timeout:120000},async()=>{
 const oldFetch=globalThis.fetch;globalThis.__capitalPushCalls=0;process.env.SESSION_SECRET=randomBytes(32).toString('hex');process.env.MT5_VPS_TOKEN=randomBytes(32).toString('hex');process.env.MT5_VPS_URL='http://127.0.0.1:8999';
 const f=await sessionFixture(),dir=await mkdtemp(join(tmpdir(),'ea-engine-api-'));
 try{
  const schema=globalThis.__sessionSchema;
  const {getTableConfig}=await import('../../lib/db/node_modules/drizzle-orm/pg-core/index.js');
  for(const key of ['clientSettingsTable','tradeExecutionsTable','observerAllocationsTable','clientSymbolConfigsTable','symbolPairsTable','mentorCopyPoliciesTable','mentorCopyPolicyAuditTable','mt5ConnectionsTable']){
   const c=getTableConfig(schema[key]);await f.engine.exec(`CREATE TABLE "${c.name}" (${c.columns.map(x=>`"${x.name}" ${x.getSQLType()}${x.primary?' PRIMARY KEY':''}`).join(',')})`);
  }
  await f.engine.exec(await (await import('node:fs/promises')).readFile('migrations/20261111_mt5_provisioning_requests.sql','utf8'));
  await f.engine.exec("ALTER TABLE mt5_provisioning_requests ADD COLUMN IF NOT EXISTS account_mode text DEFAULT 'demo'");
  // PGlite has no concurrent transaction clients. This shim exercises sequential binding only;
  // cross-process advisory locking is separately accepted against real PostgreSQL.
  await f.engine.exec("CREATE FUNCTION pg_advisory_xact_lock(integer) RETURNS void LANGUAGE SQL AS 'SELECT NULL::void'");
  const {drizzle}=await import('../../lib/db/node_modules/drizzle-orm/node-postgres/index.js');
  const query=async(c,p)=>{const r=await f.engine.query(typeof c==='string'?c:c.text,p,{rowMode:c.rowMode==='array'?'array':'object'});return {rows:r.rows,fields:r.fields};};
  globalThis.__sessionPool={query,connect:async()=>({query,release(){}})};
  globalThis.__sessionDb=drizzle(globalThis.__sessionPool);
  await build({stdin:{contents:`export {observerCapabilities} from './artifacts/api-server/src/lib/observer-vps';export {runBotHostCommand} from './artifacts/api-server/src/lib/bot-session-host-ops';export {engineActivationBlock} from './artifacts/api-server/src/lib/bot-activation';export {createMt5ManagementApp} from './artifacts/api-server/src/engine-management-app';export {createReadOnlyEngineApp} from './artifacts/api-server/src/engine-readonly-app';export {default as router} from './artifacts/api-server/src/routes/engine';export {default as settings} from './artifacts/api-server/src/routes/client-settings';export {readBoundAccount} from './artifacts/api-server/src/lib/mt5-account-status';export {encryptMT5Password} from './artifacts/api-server/src/lib/mt5-crypto';export {default as mentorConnections} from './artifacts/api-server/src/routes/mt5-connect';export {bindClientAccount} from './artifacts/api-server/src/lib/bind-client-account';export {processNextProvisioning,recoverAbandonedProvisioning,reconcileUnallocatedProvisioning} from './artifacts/api-server/src/lib/mt5-provisioning-consumer';`,resolveDir:process.cwd()},bundle:true,platform:'node',format:'esm',outfile:join(dir,'api.mjs'),logLevel:'silent',banner:{js:'import {createRequire as makeFixtureRequire} from "node:module";const require=makeFixtureRequire(import.meta.url);'},plugins:[{name:'isolated',setup(b){b.onResolve({filter:/^@workspace\/db$/},()=>({path:'db',namespace:'fixture'}));b.onLoad({filter:/.*/,namespace:'fixture'},()=>({contents:`export const db=globalThis.__sessionDb;export const pool=globalThis.__sessionPool;${Object.keys(schema).filter(k=>k.endsWith('Table')).map(k=>`export const ${k}=globalThis.__sessionSchema.${k};`).join('')}`}));b.onResolve({filter:/\/web-push$/},()=>({path:'push',namespace:'stub'}));b.onLoad({filter:/.*/,namespace:'stub'},()=>({contents:'export const queueBotPush=async()=>{globalThis.__capitalPushCalls++;if(globalThis.__failBotPush)throw Error("fixture-notification-failure")};export const queueSymbolPush=async()=>{};export const queueExecutionPush=async()=>{};'}));}}]});
  const api=await import(pathToFileURL(join(dir,'api.mjs'))),app=express();app.use(express.json());app.use((q,s,n)=>{q.log={info(){},warn(){},error(){}};n();});app.use('/api',f.api.browserSessionMiddleware,api.router,api.settings,api.mentorConnections);
  const request=(path,init={})=>appRequest(app,'https://fixture.invalid/api'+path,init);
  const ready={connection:{verified:true,code:'VERIFIED_DEMO',readOnly:false},copier:{state:'paused',emergencyStopActive:false,unresolvedJournalHolds:0,mentorAllocationApproved:true,workerExecutionPermitted:true}};
  assert.equal(api.engineActivationBlock(ready),null,'A stopped but fully authorized worker can accept Start');
  for(const [section,field,value,reason] of [
   ['connection','readOnly',true,'READ_ONLY_ACCOUNT'],['copier','emergencyStopActive',true,'EMERGENCY_STOP_ACTIVE'],
   ['copier','unresolvedJournalHolds',null,'RECOVERY_HOLD'],['copier','mentorAllocationApproved',false,'MENTOR_AUTHORIZATION_REQUIRED'],
   ['copier','workerExecutionPermitted',false,'WORKER_EXECUTION_DISABLED']]){
   const state=structuredClone(ready);state[section][field]=value;assert.equal(api.engineActivationBlock(state).reason,reason);
  }
  for(const [code,reason] of Object.entries({MT5_GATEWAY_NOT_CONFIGURED:'GATEWAY_NOT_CONFIGURED',MT5_GATEWAY_AUTH_REJECTED:'GATEWAY_AUTHORIZATION_FAILED',MT5_GATEWAY_TIMEOUT:'GATEWAY_UNAVAILABLE',ACCOUNT_NOT_ASSIGNED:'WORKER_ASSIGNMENT_REQUIRED',ACCOUNT_DISCONNECTED:'ACCOUNT_DISCONNECTED'})){
   assert.equal(api.engineActivationBlock({...ready,connection:{verified:false,code}}).reason,reason);
  }

  assert.equal((await request('/app/engine/status',{headers:{Authorization:'Bearer '+Buffer.from('10:client').toString('base64')}})).status,401);
  const login=async(path,body)=>{const r=await appRequest(f.app,'https://fixture.invalid/api'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});assert.equal(r.status,200);return r.headers.get('set-cookie').split(';')[0];};
  const clientCookie=await login('/app/login',{email:'client@example.invalid',password:'Test-only-pass-123!'});
  const mentorCookie=await login('/auth/login',{email:'mentor1@example.invalid',password:'Test-only-pass-123!'});
  assert.equal((await request('/app/trading-controls',{headers:{Authorization:'Bearer '+Buffer.from('10:client').toString('base64')}})).status,401);
  assert.equal((await request('/app/trading-controls',{method:'PATCH',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({maxOpenTrades:-1})})).status,422);
  assert.equal((await request('/admin/mt5/connections',{headers:{Authorization:'Bearer '+Buffer.from('1:mentor').toString('base64')}})).status,401);
  assert.equal((await request('/admin/mt5/status',{headers:{cookie:clientCookie}})).status,401);
  assert.equal((await request('/admin/mt5/status',{headers:{cookie:mentorCookie}})).status,200);
  const policy={enabled:false,lotMode:'fixed',fixedLotSize:.01,allocationPercent:100,maxLotSize:.01,maxExposureLots:.02,maxOpenTrades:2,maxDailyDrawdown:1};
  const policyRequest=(id,value,cookie=mentorCookie)=>request(`/admin/engine/clients/${id}/policy`,{method:'PATCH',headers:{cookie,'Content-Type':'application/json'},body:JSON.stringify(value)});
  assert.equal((await policyRequest(10,policy,clientCookie)).status,401);
  assert.equal((await policyRequest(11,policy)).status,404);
  assert.equal((await policyRequest(10,{...policy,allocationPercent:101})).status,422);
  assert.equal((await policyRequest(10,policy)).status,200);
  let policyRead=await request('/admin/engine/clients/10/policy',{headers:{cookie:mentorCookie}});assert.equal(policyRead.status,200);assert.equal((await policyRead.json()).policy.enabled,false);
  assert.equal((await f.engine.query('SELECT count(*)::int AS n FROM mentor_copy_policy_audit')).rows[0].n,1);
  assert.equal((await f.engine.query('SELECT count(*)::int AS n FROM mentor_copy_policies')).rows[0].n,1);
  process.env.EA_ENGINE_READ_ONLY='1';assert.equal((await policyRequest(10,{...policy,enabled:true})).status,403);delete process.env.EA_ENGINE_READ_ONLY;
  let result=await request('/app/engine/status',{headers:{cookie:clientCookie}});assert.equal(result.status,200);assert.equal((await result.json()).connection.code,'ACCOUNT_NOT_CONFIGURED');
  const ack={success:true,connected:true,simulation:false,account_mode:'demo',broker:'justmarkets',role:'client',login:91,server:'FixtureDemo',execution_enabled:false,emergency_stop_active:true,journal_bound:true,journal_holds:0,open_positions:0,pending_orders:0,currency:'ZAR',balance:1000,equity:1000,password:'upstream-secret'};
  let calls=0,response=ack;globalThis.fetch=async(url,options)=>{calls++;assert.equal(new URL(url).pathname,'/observer/account-status');assert.equal(JSON.parse(options.body).password,'fixture-broker-password');return new Response(JSON.stringify(response),{status:200});};
  for(const change of [{},{success:false},{login:92},{simulation:true},{account_mode:'live'},{execution_enabled:true,emergency_stop_active:true},{execution_enabled:true,emergency_stop_active:false,role:'mentor'},{execution_enabled:true,emergency_stop_active:false,journal_holds:1},null]){
   response=change===null?null:{...ack,...change};if(change && !Object.keys(change).length){assert.ok(await api.readBoundAccount('91','FixtureDemo','fixture-broker-password'));continue;}
   await assert.rejects(api.readBoundAccount('91','FixtureDemo','fixture-broker-password'));
  }
  response=ack;
  const beforeUntrusted=calls;const untrustedConnect=await request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,Origin:'https://attacker.invalid','Content-Type':'application/json'},body:JSON.stringify({login:'91',server:'FixtureDemo',password:'fixture-broker-password'})});assert.equal(untrustedConnect.status,403);assert.equal(calls,beforeUntrusted,'Connect authorization still requires the trusted session/origin');
  await f.engine.exec("INSERT INTO client_settings(client_id,copying_enabled) VALUES(10,true)");
  const connect=()=>request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({login:'91',server:'FixtureDemo',password:'fixture-broker-password'})});
  globalThis.fetch=async()=>Response.json({success:false,code:'ACCOUNT_NOT_ASSIGNED',message:'PRIVATE_VENDOR_SECRET'},{status:403});
  let missing=await connect();assert.equal(missing.status,409);let missingBody=await missing.json();assert.equal(missingBody.code,'ACCOUNT_NOT_ASSIGNED');assert(!JSON.stringify(missingBody).includes('PRIVATE_VENDOR_SECRET'));
  const assignmentBody={login:'00092',server:'FixtureNewDemo',broker:'justmarkets',password:'fixture-broker-password',requestAssignment:true,requestKey:randomBytes(16).toString('hex').replace(/(.{8})(.{4})(.{4})(.{4})(.{12})/,'$1-$2-$3-$4-$5'),accountMode:'demo'};
  const requestAssignment=()=>request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify(assignmentBody)});
  let unavailable=await requestAssignment();assert.equal(unavailable.status,503);assert.equal((await unavailable.json()).code,'PROVISIONING_NOT_CONFIGURED');
  for(const broker of ['custom','oanda']){
    const unsupported=await request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({...assignmentBody,broker})});
    assert.equal(unsupported.status,422);assert.equal((await unsupported.json()).code,'UNSUPPORTED_ACCOUNT_CONFIGURATION');
  }
  process.env.MT5_SELF_SERVICE_PROVISIONING='1';process.env.MT5_PROVISIONING_CONSUMER='0';
  const autoUnassigned=await request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({...assignmentBody,accountMode:undefined})});assert.equal(autoUnassigned.status,202);assert.equal((await autoUnassigned.json()).provisioning.accountMode,'auto','Broker mode discovery is a read-only intent, never guessed demo or live');assert.equal((await f.engine.query('SELECT count(*)::int AS n FROM mt5_provisioning_requests')).rows[0].n,1);
  const accepted=await requestAssignment();assert.equal(accepted.status,202);const job=await accepted.json();assert.equal(job.connected,false);assert.equal(job.provisioning.login,'00092');assert(!JSON.stringify(job).includes('fixture-broker-password'));
  assert.equal((await requestAssignment()).status,202);assert.equal((await f.engine.query('SELECT count(*)::int AS n FROM mt5_provisioning_requests')).rows[0].n,1);
  globalThis.fetch=async()=>Response.json({...ack,login:92,server:'FixtureNewDemo',read_only:true,protocol:'EA_READ_ONLY_STATUS_V1',financial_routes:false,journal_bound:false,journal_holds:null,emergency_stop_active:null});
  const provisioned=await api.processNextProvisioning({provisionDedicatedWorker:async input=>{assert.equal(input.ownerId,10);assert.equal(input.executionEnabled,false);assert.equal(input.server,'FixtureNewDemo');}});
  assert.equal(provisioned.state,'connected');const onboarded=(await f.engine.query('SELECT mt5_login,copying_enabled FROM client_settings WHERE client_id=10')).rows[0];assert.equal(onboarded.mt5_login,'00092');assert.equal(onboarded.copying_enabled,false);
  const finalized=(await f.engine.query('SELECT state,encrypted_password FROM mt5_provisioning_requests')).rows[0];assert.equal(finalized.state,'connected');assert.equal(finalized.encrypted_password,null);
  const staleProvisionId=randomUUID(),retained=[];
  await f.engine.query("INSERT INTO mt5_provisioning_requests(id,owner_kind,owner_id,request_key,request_hash,broker,login,server,account_role,state,updated_at,encrypted_password) SELECT $1,owner_kind,owner_id,$1,request_hash,broker,'12345','RecoveredDemo',account_role,'provisioning',now()-interval '11 minutes','discarded-fixture' FROM mt5_provisioning_requests LIMIT 1",[staleProvisionId]);
  assert.equal(await api.recoverAbandonedProvisioning({provisionDedicatedWorker:async()=>{throw Error('Recovery must never replay provision');},stopRetain:async id=>retained.push(id)}),1);
  assert.deepEqual(retained,[staleProvisionId]);
  const abandoned=(await f.engine.query('SELECT state,encrypted_password FROM mt5_provisioning_requests WHERE id=$1',[staleProvisionId])).rows[0];assert.equal(abandoned.state,'review_required');assert.equal(abandoned.encrypted_password,null);
  assert.equal(await api.recoverAbandonedProvisioning({provisionDedicatedWorker:async()=>{throw Error('No replay');}}),0,'Recovered claims are never retried automatically');
  for (const name of ['20261206_provisioning_safe_recovery_audit.sql','20261207_provisioning_reconciliation_checks.sql']) {
   await f.engine.exec(await (await import('node:fs/promises')).readFile('migrations/'+name,'utf8'));
  }
  await f.engine.query("UPDATE mt5_provisioning_requests SET updated_at=now()-interval '11 minutes' WHERE id=$1",[staleProvisionId]);
  assert.equal(await api.reconcileUnallocatedProvisioning({verifyNoAllocation:async()=>false}),0);
  assert.equal((await f.engine.query('SELECT state FROM mt5_provisioning_requests WHERE id=$1',[staleProvisionId])).rows[0].state,'review_required');
  globalThis.fetch=async()=>Response.json({code:'ACCOUNT_NOT_ASSIGNED'},{status:403});
  const reauthenticated=await request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({...assignmentBody,login:'12345',server:'RecoveredDemo'})});
  assert.equal(reauthenticated.status,202,'A fresh authenticated owner attempt must not reuse an erased held password');
  assert.notEqual((await reauthenticated.json()).provisioning.id,staleProvisionId);
  assert.equal((await f.engine.query('SELECT state FROM mt5_provisioning_requests WHERE id=$1',[staleProvisionId])).rows[0].state,'review_required','Fresh credentials do not erase old uncertainty or bypass private allocation checks');
  await f.engine.query('UPDATE mt5_provisioning_requests SET reconciliation_checked_at=NULL WHERE id=$1',[staleProvisionId]);
  const evidence={verifyNoAllocation:async(id,login,server)=>{assert.equal(id,staleProvisionId);assert.equal(login,'12345');assert.equal(server,'RecoveredDemo');return true;}};
  assert.equal(await api.reconcileUnallocatedProvisioning(evidence),1);
  assert.equal(await api.reconcileUnallocatedProvisioning(evidence),0);
  globalThis.fetch=async()=>Response.json({code:'ACCOUNT_NOT_ASSIGNED'},{status:403});
  const fresh=await request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({...assignmentBody,login:'12345',server:'RecoveredDemo'})});
  // The hook only releases the old request. Broker proof still controls Connected.
  assert.equal(fresh.status,202);const retried=await fresh.json();assert.equal(retried.connected,false);assert.notEqual(retried.provisioning.id,staleProvisionId);
  delete process.env.MT5_SELF_SERVICE_PROVISIONING;delete process.env.MT5_PROVISIONING_CONSUMER;
  globalThis.fetch=async()=>{calls++;return Response.json(response)};

  result=await connect();assert.equal(result.status,200);assert.equal((await result.json()).connected,true);
  const modeRequest=accountMode=>request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({login:'91',server:'FixtureDemo',password:'fixture-broker-password',accountMode})});
  let typed=await modeRequest('demo');assert.equal(typed.status,200);assert.equal((await typed.json()).accountMode,'demo');
  typed=await modeRequest('live');assert.equal(typed.status,422);assert.equal((await typed.json()).code,'ACCOUNT_MODE_MISMATCH');
  typed=await modeRequest('live');assert.equal(typed.status,422);assert.equal((await typed.json()).code,'ACCOUNT_MODE_MISMATCH');
  response={...ack,account_mode:'live',read_only:true,protocol:'EA_READ_ONLY_STATUS_V1',financial_routes:false,journal_bound:false,journal_holds:null,emergency_stop_active:null};
  typed=await modeRequest(undefined);assert.equal(typed.status,200);const liveConnection=await typed.json();assert.equal(liveConnection.accountMode,'live');assert(!JSON.stringify(liveConnection).includes('fixture-broker-password'));
  typed=await modeRequest('demo');assert.equal(typed.status,422);assert.equal((await typed.json()).code,'ACCOUNT_MODE_MISMATCH');
  response={...response,broker:'oanda'};typed=await modeRequest(undefined);assert.equal(typed.status,200);assert.equal((await typed.json()).broker,'oanda');
  response={...response,execution_enabled:true};typed=await modeRequest(undefined);assert.equal(typed.status,422,'Read-only live verification cannot grant execution');
  delete process.env.MT5_LIVE_READONLY_ACCOUNTS;response=ack;
  await f.engine.exec("UPDATE client_settings SET copying_enabled=true WHERE client_id=10");
  typed=await modeRequest('demo');assert.equal(typed.status,200);assert.equal((await typed.json()).copyingEnabled,false);
  assert.equal((await f.engine.query('SELECT copying_enabled FROM client_settings WHERE client_id=10')).rows[0].copying_enabled,false,'Reconnecting never resumes a retained Start preference');

  const exact=await request('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({login:'00091',server:'FixtureDemo',password:'fixture-broker-password',accountMode:'demo'})});assert.equal(exact.status,200);assert.equal((await exact.json()).login,'00091');
  assert.equal((await f.engine.query('SELECT mt5_login FROM client_settings WHERE client_id=10')).rows[0].mt5_login,'00091');
  await assert.rejects(api.bindClientAccount(11,{login:'0000091',server:'FixtureDemo',broker:'justmarkets'},'fixture-only'),/ACCOUNT_ALREADY_BOUND/);
  assert.equal((await request('/app/engine/status',{headers:{cookie:clientCookie}})).status,200);
  assert.equal((await connect()).status,200);
  const stored=(await f.engine.query('SELECT * FROM client_settings WHERE client_id=10')).rows[0];assert.notEqual(stored.encrypted_mt5_password,'fixture-broker-password');assert.equal(stored.copying_enabled,false);
  result=await request('/app/engine/status',{headers:{cookie:clientCookie}});let state=await result.json();assert.equal(state.connection.verified,true);assert.equal(state.copier.executionPermitted,false);assert.equal(state.copier.emergencyStopActive,true);assert.ok(!JSON.stringify(state).includes('upstream-secret'));assert.ok(!JSON.stringify(state).includes(stored.encrypted_mt5_password));
  await f.engine.exec("INSERT INTO app_access(id,email,first_name,last_name,status,mentor_id) VALUES(12,'other@example.invalid','Other','Client','approved',2)");
  await f.engine.exec("UPDATE client_settings SET copying_enabled=true WHERE client_id=10");response={...ack,journal_holds:1};
  result=await request('/app/engine/status',{headers:{cookie:clientCookie}});state=await result.json();assert.equal(state.copier.state,'review_required');assert.equal(state.copier.unresolvedJournalHolds,1);assert.equal(state.copier.executionPermitted,false);response=ack;
  await f.engine.exec("INSERT INTO observer_allocations(id,client_id,source_key,mentor_id,symbol,scale) VALUES('other-mentor',10,'other',2,'PRIVATE_SYMBOL','1')");
  response={...ack,execution_enabled:true,emergency_stop_active:true};result=await request('/app/engine/status',{headers:{cookie:clientCookie}});state=await result.json();assert.equal(state.connection.verified,false);assert.equal(state.copier.executionPermitted,false);
  response={...ack,execution_enabled:true,emergency_stop_active:false};await f.engine.exec("UPDATE client_settings SET mt5_connected=false WHERE client_id=10");result=await request('/app/engine/status',{headers:{cookie:clientCookie}});state=await result.json();assert.equal(state.copier.state,'disconnected');assert.equal(state.copier.executionPermitted,false);
  await f.engine.exec("UPDATE client_settings SET mt5_connected=true WHERE client_id=10");response=ack;
  const before=calls;assert.equal((await request('/admin/engine/clients/12',{headers:{cookie:mentorCookie}})).status,404);
  const own=await request('/admin/engine/clients/10',{headers:{cookie:mentorCookie}});assert.equal(own.status,200);assert.equal((await own.json()).mappings.length,0,'A mentor cannot see prior mentors allocations for a reassigned client');assert.equal(calls,before+1,'Only the owned client may trigger a backend read-only proof; no credential is returned');
  assert.equal((await request('/admin/engine/clients',{headers:{cookie:clientCookie}})).status,401);
  await assert.rejects(api.bindClientAccount(12,{login:'91',server:'FixtureDemo',broker:'justmarkets'},'fixture'),/ACCOUNT_ALREADY_BOUND/);
  await f.engine.exec("INSERT INTO observer_allocations(id,client_id,source_key,mentor_id,symbol,scale) VALUES('alloc',10,'fixture',1,'XAUUSD.fixture','1')");
  await assert.rejects(api.bindClientAccount(10,{login:'92',server:'FixtureDemo',broker:'justmarkets'},'fixture'),/ACCOUNT_REBIND_REQUIRES_RECONCILIATION/);
  // Explicit status-only relay proves connection but cannot assert journal or execution readiness.
  response={...ack,execution_enabled:true,emergency_stop_active:false};
  await f.engine.exec("UPDATE client_settings SET max_lot_size=.1,max_daily_drawdown=1,max_open_trades=2,mt5_connected=true,copying_enabled=true WHERE client_id=10");
  result=await request('/app/engine/status',{headers:{cookie:clientCookie}});state=await result.json();assert.equal(state.copier.state,'allocation_blocked');assert.equal(state.copier.executionPermitted,false);
  await f.engine.exec("UPDATE mentor_copy_policies SET enabled=true WHERE client_id=10");result=await request('/app/engine/status',{headers:{cookie:clientCookie}});state=await result.json();assert.equal(state.copier.state,'worker_permitted');assert.equal(state.copier.executionPermitted,true);assert.equal(state.copier.endToEndAcceptanceVerified,false);
  const validStart=await request('/app/trading-controls',{method:'PATCH',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({copyingEnabled:true})});assert.equal(validStart.status,200);assert.equal((await validStart.json()).botRunning,true,'Valid mocked worker proof accepts Start without any order route');
  const control=body=>request('/app/trading-controls',{method:'PATCH',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify(body)});
  globalThis.__failBotPush=true;
  const callsBeforeStop=calls;
  const stoppedAfterNotificationFailure=await control({copyingEnabled:false});
  assert.equal(stoppedAfterNotificationFailure.status,200,'Notification failure cannot invalidate a committed Stop');
  const stoppedState=await stoppedAfterNotificationFailure.json();assert.equal(stoppedState.botRunning,false);assert.equal(stoppedState.copyingRequested,false);assert.equal(calls,callsBeforeStop,'Stop never waits for gateway proof');
  assert.equal((await f.engine.query('SELECT copying_enabled FROM client_settings WHERE client_id=10')).rows[0].copying_enabled,false);
  const notificationsAfterStop=globalThis.__capitalPushCalls;
  assert.equal((await control({copyingEnabled:false})).status,200);assert.equal(globalThis.__capitalPushCalls,notificationsAfterStop,'Repeated Stop does not duplicate notifications');
  const restartedAfterNotificationFailure=await control({copyingEnabled:true});assert.equal(restartedAfterNotificationFailure.status,200);assert.equal((await restartedAfterNotificationFailure.json()).botRunning,true,'A verified saved Start survives ancillary notification failure');
  globalThis.__failBotPush=false;assert.equal((await control({copyingEnabled:false})).status,200);
  // Real SQL row versions protect against a stale proof after an intervening Stop.
  const proofTransport=globalThis.fetch;let releaseProof,proofEntered;
  const heldProof=new Promise(resolve=>{releaseProof=resolve}),entered=new Promise(resolve=>{proofEntered=resolve});
  globalThis.fetch=async(...args)=>{proofEntered();await heldProof;return proofTransport(...args);};
  const staleStart=control({copyingEnabled:true});await entered;
  const safetyStop=await control({copyingEnabled:false});assert.equal(safetyStop.status,200,'Stop remains available while Start proof is pending');
  releaseProof();const staleResult=await staleStart;assert.equal(staleResult.status,409);assert.equal((await staleResult.json()).code,'BOT_CONTROL_CHANGED');
  assert.equal((await f.engine.query('SELECT copying_enabled FROM client_settings WHERE client_id=10')).rows[0].copying_enabled,false,'A pending Start cannot reverse a later completed Stop');
  globalThis.fetch=proofTransport;
  const freshStart=await control({copyingEnabled:true});assert.equal(freshStart.status,200);assert.equal((await freshStart.json()).botRunning,true);
  await f.engine.exec((await (await import('node:fs/promises')).readFile('migrations/20261111_mt5_account_inventory.sql','utf8')).split('CREATE TABLE mt5_account_inventory (')[1].replace(/^/,'CREATE TABLE mt5_account_inventory ('));
  await f.engine.exec(await (await import('node:fs/promises')).readFile('migrations/20261128_bot_execution_commands.sql','utf8'));
  process.env.EA_BOT_SESSION_CONTROL='queue';
  const queuedStart=await control({copyingEnabled:true});assert.equal(queuedStart.status,202);const startIntent=await queuedStart.json();assert.equal(startIntent.botRunning,false,'Intent is never execution evidence');
  const jobs=await api.runBotHostCommand({action:'poll'});assert.equal(jobs.length,1);const queuedJob=jobs[0];assert.equal((await api.runBotHostCommand({action:'claim',id:queuedJob.id,ownerId:10})).claimed,true);
  await assert.rejects(f.engine.query('INSERT INTO ea_bot_runtime(owner_id,command_id,desired,state) VALUES(12,$1,true,\'start_requested\')',[queuedJob.id]),/foreign key/i,'Another tenant cannot claim the command through runtime metadata');
  const rootProof=await api.runBotHostCommand({action:'authorize',id:queuedJob.id,ownerId:10});assert.equal(rootProof.owner_id,10);assert.equal(rootProof.mentor_id,1,'Original session and mentor licence remain authoritative');
  await api.runBotHostCommand({action:'finish',id:queuedJob.id,ownerId:10,state:'active',aliases:['fixture-demo'],expiresAt:Date.now()/1000+60});
  const clientHash=createHash('sha256').update(clientCookie.split('=')[1]).digest('hex'),mentorHash=createHash('sha256').update(mentorCookie.split('=')[1]).digest('hex');
  const renewal={action:'prepare-policy',clientSessionHash:clientHash,mentorSessionHash:mentorHash,policy:{...policy,enabled:true},apply:true};
  await api.runBotHostCommand(renewal);await api.runBotHostCommand(renewal);
  assert.equal((await f.engine.query('SELECT count(*)::int n FROM mentor_copy_policies')).rows[0].n,1,'Renewing identical owner-approved policy never duplicates or overwrites allocation');
  await assert.rejects(api.runBotHostCommand({...renewal,policy:{...renewal.policy,maxOpenTrades:3}}),/EXISTING_POLICY_REVIEW_REQUIRED/);
  assert.equal((await api.runBotHostCommand({action:'validate-active',id:queuedJob.id,ownerId:10})).owner_id,10);
  await f.engine.exec("UPDATE ea_bot_commands SET created_at=now()-interval '3 minutes'");
  await assert.rejects(api.runBotHostCommand({action:'authorize',id:queuedJob.id,ownerId:10}),/OWNER_SESSION_UNAVAILABLE/,'Old Start is not replayable');
  assert.equal((await api.runBotHostCommand({action:'validate-active',id:queuedJob.id,ownerId:10})).owner_id,10,'An existing bounded active session does not need a new Start');
  const priorExpiry=(await f.engine.query('SELECT expires_at FROM browser_sessions WHERE token_hash=$1',[clientHash])).rows[0].expires_at;
  await f.engine.query("UPDATE browser_sessions SET expires_at=now()-interval '1 second' WHERE token_hash=$1",[clientHash]);
  await assert.rejects(api.runBotHostCommand({action:'validate-active',id:queuedJob.id,ownerId:10}),/OWNER_SESSION_UNAVAILABLE/,'Revoked/expired browser sessions cannot refresh execution heartbeat');
  await f.engine.query('UPDATE browser_sessions SET expires_at=$2 WHERE token_hash=$1',[clientHash,priorExpiry]);

  process.env.EA_OBSERVER_READINESS_SOURCE='controller';process.env.EA_SIGNAL_WORKER_MODE='external';
  assert.equal(await api.observerCapabilities(1),true);await assert.rejects(api.observerCapabilities(2),/No fresh authorized/);
  await f.engine.exec("UPDATE ea_bot_runtime SET updated_at=now()-interval '20 seconds' WHERE owner_id=10");await assert.rejects(api.observerCapabilities(1),/No fresh authorized/);
  await api.runBotHostCommand({action:'heartbeat',id:queuedJob.id,ownerId:10});assert.equal(await api.observerCapabilities(1),true);
  delete process.env.EA_OBSERVER_READINESS_SOURCE;delete process.env.EA_SIGNAL_WORKER_MODE;
  const refreshedActive=await request('/app/trading-controls',{headers:{cookie:clientCookie}});assert.equal((await refreshedActive.json()).botRunning,true,'Refresh combines persisted active session and actual mocked worker proof');
  const queuedStop=await control({copyingEnabled:false});assert.equal(queuedStop.status,202);assert.equal((await queuedStop.json()).botRunning,false);
  assert.equal((await f.engine.query('SELECT copying_enabled FROM client_settings WHERE client_id=10')).rows[0].copying_enabled,false,'Stop revokes copying before host acknowledgement');
  const staleRootAck=await api.runBotHostCommand({action:'finish',id:queuedJob.id,ownerId:10,state:'active',aliases:['fixture-demo'],expiresAt:Date.now()/1000+60});assert.equal(staleRootAck.applied,false,'A late host Start acknowledgement cannot reverse Stop');
  const stopJobs=await api.runBotHostCommand({action:'poll'});const stopJob=stopJobs.find(j=>j.action==='stop');await api.runBotHostCommand({action:'claim',id:stopJob.id,ownerId:10});await api.runBotHostCommand({action:'finish',id:stopJob.id,ownerId:10,state:'stopped',aliases:['fixture-demo']});
  const refreshedStopped=await request('/app/trading-controls',{headers:{cookie:clientCookie}});const refreshedStopState=await refreshedStopped.json();assert.equal(refreshedStopState.botRunning,false);assert.equal(refreshedStopState.executionSession.state,'stopped');
  delete process.env.EA_BOT_SESSION_CONTROL;
  await f.engine.exec("UPDATE client_settings SET copying_enabled=true WHERE client_id=10");
  await f.engine.exec("UPDATE mentor_copy_policies SET enabled=false WHERE client_id=10");
  response={...ack,read_only:true,protocol:'EA_READ_ONLY_STATUS_V1',financial_routes:false,journal_bound:false,journal_holds:null,emergency_stop_active:null,execution_enabled:false};
  result=await request('/app/engine/status',{headers:{cookie:clientCookie}});state=await result.json();assert.equal(state.connection.code,'VERIFIED_DEMO_READ_ONLY');assert.equal(state.copier.state,'read_only');assert.equal(state.copier.executionPermitted,false);assert.equal(state.copier.unresolvedJournalHolds,null);
  for(const bad of [{execution_enabled:true},{journal_bound:true},{journal_holds:0},{financial_routes:true},{protocol:'other'}]){const before=response;response={...response,...bad};await assert.rejects(api.readBoundAccount('91','FixtureDemo','fixture-broker-password'));response=before;}
  response={...ack,role:'mentor'};
  const crossRole=await request('/admin/mt5/connect',{method:'POST',headers:{cookie:mentorCookie,'Content-Type':'application/json'},body:JSON.stringify({login:91,server:'FixtureDemo',password:'fixture-broker-password',broker:'justmarkets'})});assert.equal(crossRole.status,409,'A follower binding cannot become a mentor source');
  response={...ack,role:'mentor',login:93};
  const mentorConnect=await request('/admin/mt5/connect',{method:'POST',headers:{cookie:mentorCookie,'Content-Type':'application/json'},body:JSON.stringify({login:93,server:'FixtureDemo',password:'fixture-broker-password',broker:'justmarkets'})});assert.equal(mentorConnect.status,200);
  const secondMentorCookie=await login('/auth/login',{email:'superadmin2@example.invalid',password:'Test-only-pass-123!'});
  const duplicateSource=await request('/admin/mt5/connect',{method:'POST',headers:{cookie:secondMentorCookie,'Content-Type':'application/json'},body:JSON.stringify({login:93,server:'FixtureDemo',password:'fixture-broker-password',broker:'justmarkets'})});assert.equal(duplicateSource.status,409);
  let mentorStatus=await request('/admin/mt5/status',{headers:{cookie:mentorCookie}});assert.equal(mentorStatus.status,200);assert.equal((await mentorStatus.json()).verified,true);
  const mentorRow=(await f.engine.query('SELECT * FROM mt5_connections')).rows[0];assert.ok(mentorRow.encrypted_mt5_password);assert.ok(!JSON.stringify(await mentorConnect.json()).includes('fixture-broker-password'));
  const disconnected=await request('/admin/mt5/disconnect',{method:'POST',headers:{cookie:mentorCookie,'Content-Type':'application/json'},body:JSON.stringify({id:mentorRow.id})});assert.equal(disconnected.status,200);
  assert.equal((await f.engine.query('SELECT * FROM mt5_connections')).rows[0].encrypted_mt5_password,mentorRow.encrypted_mt5_password);
  assert.equal((await f.engine.query('SELECT * FROM mt5_connections')).rows[0].status,'disconnected');
  response=ack;
  process.env.EA_MT5_MANAGEMENT_ONLY='1';const management=api.createMt5ManagementApp();
  const manage=(path,init={})=>appRequest(management,'https://fixture.invalid/api'+path,init);
  assert.equal((await manage('/app/trading-controls')).status,401);
  assert.equal((await manage('/app/mt5-accounts')).status,401);
  assert.equal((await manage('/app/mt5-accounts',{headers:{cookie:clientCookie}})).status,503,'Inventory remains off until schema and deployment approval');
  assert.equal((await manage('/app/trading-controls',{headers:{cookie:mentorCookie}})).status,401);
  await f.engine.exec('CREATE TEMP TABLE capital_saved_fixture AS SELECT * FROM client_settings WHERE client_id=10; DELETE FROM client_settings WHERE client_id=10');
  const freshControls=await manage('/app/trading-controls',{headers:{cookie:clientCookie}});assert.equal(freshControls.status,200);assert.equal((await freshControls.json()).copyingEnabled,false,'management defaults must not request copying');
  await f.engine.exec('DELETE FROM client_settings WHERE client_id=10; INSERT INTO client_settings SELECT * FROM capital_saved_fixture; DROP TABLE capital_saved_fixture');
  const controlsBefore=await manage('/app/trading-controls',{headers:{cookie:clientCookie}});assert.equal(controlsBefore.status,200);assert.ok(!('encryptedMt5Password' in await controlsBefore.json()));
  const capitalPatch=(body,origin)=>manage('/app/trading-controls',{method:'PATCH',headers:{cookie:clientCookie,'Content-Type':'application/json',...(origin?{Origin:origin}:{})},body:JSON.stringify(body)});
  assert.equal((await capitalPatch({maxOpenTrades:-1})).status,422);
  assert.equal((await capitalPatch({maxOpenTrades:2},'https://attacker.invalid')).status,403);
  const oldPushCalls=globalThis.__capitalPushCalls, gatewayCallsBefore=calls;
  const deniedStart=await capitalPatch({copyingEnabled:true});assert.equal(deniedStart.status,409,'Management runtime must reject copying activation');
  const deniedBody=await deniedStart.json();assert.equal(deniedBody.reason,'DEPLOYMENT_EXECUTION_DISABLED');assert.equal(deniedBody.code,'EXECUTION_NOT_APPROVED');assert(!JSON.stringify(deniedBody).includes('fixture-broker-password'));assert.equal(calls,gatewayCallsBefore,'Management rejection never probes the gateway');
  const managementStatus=await (await manage('/app/trading-controls',{headers:{cookie:clientCookie}})).json();assert.equal(managementStatus.botRunning,false);assert.equal(managementStatus.activation.reason,'DEPLOYMENT_EXECUTION_DISABLED');
  const cap=await capitalPatch({fixedLotSize:.01,maxLotSize:.01,maxOpenTrades:2,copyingEnabled:false});assert.equal(cap.status,200);const savedCap=await cap.json();assert.equal(savedCap.botRunning,false);assert.equal(savedCap.copyingRequested,false);assert.equal(savedCap.clientId,10);assert.equal(savedCap.maxOpenTrades,2);assert.ok(!('encryptedMt5Password' in savedCap));assert.equal(globalThis.__capitalPushCalls,oldPushCalls,'management preferences cannot announce trading started');
  const managementCalls=calls;assert.equal((await manage('/observer/sync-position',{method:'POST',body:'{}'})).status,404);assert.equal(calls,managementCalls);
  assert.equal((await manage('/admin/engine/clients/10/policy',{method:'PATCH',headers:{cookie:mentorCookie,Origin:'https://attacker.invalid','Content-Type':'application/json'},body:JSON.stringify(policy)})).status,403);
  assert.equal((await manage('/admin/engine/clients/10/policy',{method:'PATCH',headers:{cookie:mentorCookie,'Content-Type':'application/json'},body:JSON.stringify(policy)})).status,200);
  result=await manage('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:JSON.stringify({login:91,server:'FixtureDemo',password:'fixture-broker-password'})});assert.equal(result.status,200);
  assert.equal((await manage('/app/mt5-connect',{method:'POST',headers:{Authorization:'Bearer '+Buffer.from('10:client').toString('base64'),'Content-Type':'application/json'},body:'{}'})).status,401);
  const latestClientCipher=(await f.engine.query('SELECT encrypted_mt5_password FROM client_settings WHERE client_id=10')).rows[0].encrypted_mt5_password;
  assert.equal((await manage('/app/mt5-disconnect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:'{}'})).status,200);
  await f.engine.exec("UPDATE client_settings SET mt5_connected=true WHERE client_id=10");delete process.env.EA_MT5_MANAGEMENT_ONLY;
  // Read-only canary consumes existing cookies without refresh/revocation writes.
  await f.engine.exec("UPDATE browser_sessions SET last_seen_at=now()-interval '2 days'");
  const sessionsBefore=(await f.engine.query('SELECT * FROM browser_sessions ORDER BY token_hash')).rows;
  const oldQuery=globalThis.__sessionPool.query,mutations=[];
  globalThis.__sessionPool.query=(sql,...args)=>{const text=typeof sql==='string'?sql:sql.text;if(!/^\s*(SELECT|SHOW)\b/i.test(text))mutations.push(text.split(' ')[0]);return oldQuery(sql,...args);};
  let canary=api.createReadOnlyEngineApp();
  const check=async(path,init={})=>appRequest(canary,'https://fixture.invalid/api'+path,init);
  result=await check('/app/engine/status',{headers:{cookie:clientCookie}});assert.equal(result.status,200);assert.equal((await result.json()).connection.verified,true);
  assert.deepEqual((await f.engine.query('SELECT * FROM browser_sessions ORDER BY token_hash')).rows,sessionsBefore);
  assert.equal((await check('/admin/engine/clients/10/policy',{headers:{cookie:mentorCookie}})).status,200);
  assert.equal((await check('/admin/mt5/status',{headers:{cookie:mentorCookie}})).status,200);
  assert.equal((await check('/admin/mt5/connections',{headers:{cookie:mentorCookie}})).status,200);
  const callsBeforeMutation=calls;
  assert.equal((await check('/app/mt5-connect',{method:'POST',headers:{cookie:clientCookie},body:'{}'})).status,405);assert.equal(calls,callsBeforeMutation);
  assert.equal((await check('/app/trading-controls',{headers:{cookie:clientCookie}})).status,404);
  canary=api.createReadOnlyEngineApp();assert.equal((await check('/app/engine/status',{headers:{cookie:clientCookie}})).status,200,'Canary restart retains existing cookie without jobs or renewal');
  await f.engine.exec("UPDATE browser_sessions SET credential_hash='invalid-fixture' WHERE kind='portal'");
  const invalidBefore=(await f.engine.query("SELECT count(*)::int AS n FROM browser_sessions WHERE kind='portal'")).rows[0].n;
  assert.equal((await check('/admin/engine/clients',{headers:{cookie:mentorCookie}})).status,401);
  assert.equal((await f.engine.query("SELECT count(*)::int AS n FROM browser_sessions WHERE kind='portal'")).rows[0].n,invalidBefore);
  assert.deepEqual(mutations,[],'Canary session verification must never refresh or revoke rows');globalThis.__sessionPool.query=oldQuery;
  result=await request('/app/mt5-disconnect',{method:'POST',headers:{cookie:clientCookie,'Content-Type':'application/json'},body:'{}'});assert.equal(result.status,200);
  const after=(await f.engine.query('SELECT * FROM client_settings WHERE client_id=10')).rows[0];assert.equal(after.mt5_connected,false);assert.equal(after.encrypted_mt5_password,latestClientCipher);assert.equal(after.mt5_login,'91');result=await request('/app/engine/status',{headers:{cookie:clientCookie}});assert.equal((await result.json()).connection.code,'ACCOUNT_DISCONNECTED');
 }finally{globalThis.fetch=oldFetch;await f.engine.close();await rm(dir,{recursive:true,force:true});}
});
