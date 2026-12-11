import {createHash} from 'node:crypto';
import {pool,db,appAccessTable} from '@workspace/db';
import {eq} from 'drizzle-orm';
import {resolveAppSessionAccess} from './app-session-access';
import {validateCopyPolicy,automaticClientPolicy} from './copy-policy';
export async function runBotHostCommand(input:any){
if(typeof input.action==='string'&&input.action.startsWith('scanner-')){const {runScannerHostCommand}=await import('./scanner-host-ops');return runScannerHostCommand(input);}
const id=input.id,owner=input.ownerId;
const validOwner=()=>{if(!Number.isSafeInteger(owner)||owner<=0)throw Error('INVALID_HOST_COMMAND');};
let result:any;
switch(input.action){
 case 'refresh-master-verification':{
  const {refreshMasterVerification}=await import('./refresh-master-verification');result=await refreshMasterVerification(input.after);break;
 }
 case 'inspect-readonly-enrollment':{
  const {inspectReadonlyEnrollment}=await import('./reconcile-readonly-enrollment');const r=await inspectReadonlyEnrollment(input.requestId);
  result={requestId:r.id,ownerKind:r.owner_kind,ownerId:r.owner_id,login:r.login,server:r.server,broker:r.broker,accountMode:r.account_mode,executionEnabled:false};break;
 }
 case 'finalize-readonly-enrollment':{
  const {finalizeReadonlyEnrollment}=await import('./reconcile-readonly-enrollment');result=await finalizeReadonlyEnrollment(input.requestId,input.password);break;
 }
 case 'reconcile-provisioning':{
  const {reconcileUnallocatedProvisioning}=await import('./mt5-provisioning-consumer');const {createDedicatedWorkerPort}=await import('./mt5-provisioning-port');
  result={reconciled:await reconcileUnallocatedProvisioning(createDedicatedWorkerPort())};break;
 }
 case 'defer-provisioning-capacity':{
  const r=await pool.query("WITH cleared AS (UPDATE mt5_provisioning_requests SET error_code=NULL WHERE state='connected' AND error_code='PROVISIONING_CAPACITY_UNAVAILABLE' RETURNING id),changed AS (UPDATE mt5_provisioning_requests SET error_code='PROVISIONING_CAPACITY_UNAVAILABLE',updated_at=now() WHERE state='queued' AND expires_at>now() AND error_code IS DISTINCT FROM 'PROVISIONING_CAPACITY_UNAVAILABLE' RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,'capacity_deferred_no_allocation' FROM changed RETURNING request_id");result={deferred:r.rows.length,executionEnabled:false};break;
 }
 case 'provision-once':{
  const {expireQueuedProvisioning,processNextProvisioning,recoverAbandonedProvisioning}=await import('./mt5-provisioning-consumer');const {createDedicatedWorkerPort}=await import('./mt5-provisioning-port');
  const port=createDedicatedWorkerPort();await expireQueuedProvisioning();await recoverAbandonedProvisioning(port);result=await processNextProvisioning(port);break;
 }
 case 'poll':result=(await pool.query("SELECT c.id,c.owner_id,c.action,c.state,c.created_at FROM ea_bot_commands c JOIN ea_bot_runtime r ON r.command_id=c.id AND r.owner_id=c.owner_id WHERE c.state IN ('pending','claimed') ORDER BY CASE WHEN c.action='stop' THEN 0 ELSE 1 END,c.sequence LIMIT 64")).rows;break;
 case 'active-owner-snapshots':{
  if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated')throw Error('PRODUCTION_AUTHORIZATION_REQUIRED');
  const {activeOwnerSnapshots}=await import('./bot-owner-snapshot');result=await activeOwnerSnapshots();break;
 }
 case 'heartbeat-batch':{
  if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated'||!Array.isArray(input.sessions)||input.sessions.some((s:any)=>!Number.isSafeInteger(s.owner_id)||s.owner_id<1||typeof s.command_id!=='string'))throw Error('INVALID_HEARTBEAT_BATCH');
  const r=await pool.query(`UPDATE ea_bot_runtime r SET updated_at=clock_timestamp()
  FROM jsonb_to_recordset($1::jsonb) AS proof(owner_id integer,command_id text),client_settings settings
  WHERE r.owner_id=proof.owner_id AND r.command_id::text=proof.command_id AND r.state='active' AND r.desired=true
  AND settings.client_id=r.owner_id AND settings.copying_enabled=true AND r.expires_at>clock_timestamp() RETURNING r.owner_id`,[JSON.stringify(input.sessions)]);
  result={updated:r.rows.length};break;
 }
 case 'heartbeat':validOwner();await pool.query("UPDATE ea_bot_runtime SET updated_at=clock_timestamp() WHERE owner_id=$1 AND command_id=$2 AND state='active'",[owner,id]);result={updated:true};break;
 case 'watch':result=(await pool.query("SELECT r.owner_id,r.command_id,r.state,r.aliases,c.copying_enabled,extract(epoch FROM r.updated_at) updated_at,extract(epoch FROM r.expires_at) expires_at FROM ea_bot_runtime r LEFT JOIN client_settings c ON c.client_id=r.owner_id WHERE r.state IN ('active','starting','stopping')")).rows;break;
 case 'claim':{
  validOwner();const r=await pool.query("WITH claimed AS (UPDATE ea_bot_commands c SET state='claimed',updated_at=clock_timestamp() FROM ea_bot_runtime r WHERE c.id=$1 AND c.owner_id=$2 AND c.state='pending' AND r.command_id=c.id AND r.owner_id=c.owner_id RETURNING c.action) UPDATE ea_bot_runtime r SET state=CASE WHEN claimed.action='start' THEN 'starting' ELSE 'stopping' END,updated_at=clock_timestamp() FROM claimed WHERE r.owner_id=$2 AND r.command_id=$1 RETURNING claimed.action",[id,owner]);
  result={claimed:r.rows.length===1};break;
 }
 case 'latest':validOwner();result={latest:(await pool.query('SELECT 1 FROM ea_bot_runtime WHERE owner_id=$1 AND command_id=$2 AND desired=true',[owner,id])).rows.length===1};break;
 case 'prepare-policy':{
  if(!/^[a-f0-9]{64}$/.test(input.clientSessionHash)||!/^[a-f0-9]{64}$/.test(input.mentorSessionHash))throw Error('OWNER_SESSION_UNAVAILABLE');
  const clientSession=(await pool.query("SELECT s.*,a.password FROM browser_sessions s JOIN app_access a ON a.id=s.account_id WHERE s.token_hash=$1 AND s.kind='client' AND s.expires_at>now() AND s.absolute_expires_at>now()",[input.clientSessionHash])).rows[0];
  const mentorSession=(await pool.query("SELECT s.*,u.password,u.status,u.role FROM browser_sessions s JOIN users u ON u.id=s.account_id WHERE s.token_hash=$1 AND s.kind='portal' AND s.expires_at>now() AND s.absolute_expires_at>now()",[input.mentorSessionHash])).rows[0];
  if(!clientSession||!mentorSession||[clientSession,mentorSession].some(s=>s.credential_hash!==createHash('sha256').update(s.password).digest('hex'))||mentorSession.status!=='approved'||!['mentor','superadmin'].includes(mentorSession.role))throw Error('OWNER_SESSION_UNAVAILABLE');
  const [client]=await db.select().from(appAccessTable).where(eq(appAccessTable.id,clientSession.account_id)).limit(1);const access=await resolveAppSessionAccess(client);if('code' in access||access.mentorId!==mentorSession.account_id)throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
  const policy=validateCopyPolicy(input.policy);if(policy.enabled!==true)throw Error('MENTOR_ALLOCATION_REQUIRED');
  if(input.apply===true){
   const c=await pool.connect();try{await c.query('BEGIN');await c.query('SELECT pg_advisory_xact_lock(hashtext($1))',['ea-bot-policy:'+client.id]);
    const old=await c.query('SELECT * FROM mentor_copy_policies WHERE client_id=$1 AND mentor_id=$2 FOR UPDATE',[client.id,access.mentorId]);
    const fields:Record<string,string>={enabled:'enabled',lotMode:'lot_mode',fixedLotSize:'fixed_lot_size',allocationPercent:'allocation_percent',maxLotSize:'max_lot_size',maxExposureLots:'max_exposure_lots',maxOpenTrades:'max_open_trades',maxDailyDrawdown:'max_daily_drawdown'};
    if(old.rows.length&&Object.entries(fields).some(([k,column])=>['enabled','lotMode'].includes(k)?old.rows[0][column]!==policy[k as keyof typeof policy]:Number(old.rows[0][column])!==Number(policy[k as keyof typeof policy])))throw Error('EXISTING_POLICY_REVIEW_REQUIRED');
    if(!old.rows.length)await c.query('INSERT INTO mentor_copy_policies(client_id,mentor_id,enabled,lot_mode,fixed_lot_size,allocation_percent,max_lot_size,max_exposure_lots,max_open_trades,max_daily_drawdown) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',[client.id,access.mentorId,true,policy.lotMode,policy.fixedLotSize,policy.allocationPercent,policy.maxLotSize,policy.maxExposureLots,policy.maxOpenTrades,policy.maxDailyDrawdown]);
    await c.query('INSERT INTO mentor_copy_policy_audit(client_id,mentor_id,action,snapshot) VALUES($1,$2,$3,$4)',[client.id,access.mentorId,old.rows.length?'demo_session_renewal':'demo_session_approval',JSON.stringify(policy)]);
    await c.query('COMMIT');}catch(e){await c.query('ROLLBACK');throw e;}finally{c.release();}
  }
  result={owner_id:client.id,mentor_id:access.mentorId,policyApplied:input.apply===true};break;
 }
 case 'copy-owners':{
  if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated')throw Error('PRODUCTION_AUTHORIZATION_REQUIRED');
  const {copyOwnerSnapshot}=await import('./copy-owner-snapshot');result=await copyOwnerSnapshot();break;
 }
 case 'validate-active':
 case 'authorize':{
  validOwner();if(process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'){const {botOwnerSnapshot}=await import('./bot-owner-snapshot');result=await botOwnerSnapshot(id,owner,input.action==='validate-active');break;}
  const r=process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'?await pool.query("SELECT c.session_hash,c.created_at,c.owner_credential_hash AS credential_hash FROM ea_bot_commands c WHERE c.id=$1 AND c.owner_id=$2 AND c.action='start' AND c.owner_credential_hash IS NOT NULL AND EXISTS(SELECT 1 FROM ea_bot_runtime r WHERE r.command_id=c.id AND r.owner_id=c.owner_id AND r.desired=true AND (NOT $3 OR r.state='active'))",[id,owner,input.action==='validate-active']):await pool.query("SELECT c.session_hash,c.created_at,s.credential_hash FROM ea_bot_commands c JOIN browser_sessions s ON s.token_hash=c.session_hash AND s.account_id=c.owner_id AND s.kind='client' WHERE c.id=$1 AND c.owner_id=$2 AND c.action='start' AND s.expires_at>now() AND s.absolute_expires_at>now() AND ($3 OR $4 OR c.created_at>now()-interval '2 minutes') AND (NOT $3 OR EXISTS(SELECT 1 FROM ea_bot_runtime r WHERE r.command_id=c.id AND r.owner_id=c.owner_id AND r.state='active' AND r.desired=true))",[id,owner,input.action==='validate-active',process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated']);
  const [client]=await db.select().from(appAccessTable).where(eq(appAccessTable.id,owner)).limit(1);
  if(!r.rows[0]||!client||r.rows[0].credential_hash!==createHash('sha256').update(client.password).digest('hex'))throw Error('OWNER_SESSION_UNAVAILABLE');
  const access=await resolveAppSessionAccess(client);if('code' in access)throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
  let policy=(await pool.query('SELECT * FROM mentor_copy_policies WHERE mentor_id=$1 AND client_id=$2',[access.mentorId,owner])).rows[0];
  const settings=(await pool.query('SELECT * FROM client_settings WHERE client_id=$1',[owner])).rows[0];if(!settings?.mt5_connected)throw Error('ACCOUNT_NOT_CONNECTED');
  if(!policy&&process.env.EA_AUTOMATIC_LICENSE_ROUTING==='1'){const derived=automaticClientPolicy({fixedLotSize:settings.fixed_lot_size,maxLotSize:settings.max_lot_size,maxOpenTrades:settings.max_open_trades,maxDailyDrawdown:settings.max_daily_drawdown});if(derived)policy={enabled:true,max_lot_size:derived.maxLotSize,max_exposure_lots:derived.maxExposureLots,max_open_trades:derived.maxOpenTrades,max_daily_drawdown:derived.maxDailyDrawdown};}
  if(!policy||policy.enabled!==true)throw Error('MENTOR_ALLOCATION_REQUIRED');
  const owned=(await pool.query("SELECT login,server FROM mt5_account_inventory WHERE owner_kind='client' AND owner_id=$1 AND state='linked'",[owner])).rows;
  const explicit=await pool.query("SELECT 1 FROM mt5_account_inventory WHERE ltrim(login,'0')=ltrim($1,'0') AND server=$2 LIMIT 1",[settings.mt5_login,settings.mt5_server]);if(!explicit.rows.length)owned.push({login:settings.mt5_login,server:settings.mt5_server});
  if(process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'){const {licensedMentorBot}=await import('./trade-comment');await licensedMentorBot(owner);}
  let sources=(await pool.query("SELECT login,server FROM mt5_account_inventory WHERE owner_kind='mentor' AND owner_id=$1 AND account_role='mentor' AND state='linked' AND (verified_at>now()-interval '24 hours' OR ($2 AND verified_at IS NOT NULL))",[access.mentorId,process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'])).rows;
  if(process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'){const {selectedMentorAccount}=await import('./mentor-source-account');const master=await selectedMentorAccount(access.mentorId);sources=master?sources.filter((s:any)=>s.login===String(master.login)&&s.server===master.server):[];}
  const selectedOwned=owned.filter((a:any)=>a.login===settings.mt5_login&&a.server===settings.mt5_server);
  if(selectedOwned.length!==1)throw Error('ACCOUNT_NOT_CONNECTED');
  result={owner_id:owner,mentor_id:access.mentorId,owned:selectedOwned,policy,credentialHash:r.rows[0].credential_hash,settings:{maxLotSize:settings.max_lot_size,maxOpenTrades:settings.max_open_trades,maxDailyDrawdown:settings.max_daily_drawdown,symbolFilters:settings.symbol_filters},sources};break;
 }
 case 'source-package':{
  if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated')throw Error('PRODUCTION_AUTHORIZATION_REQUIRED');
  const proof=await runBotHostCommand({action:'authorize',id,ownerId:owner});
  const {cloudSourcePackage}=await import('./cloud-source-package');result=await cloudSourcePackage(proof,input);break;
 }
 case 'activate-source':{
  if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated')throw Error('PRODUCTION_AUTHORIZATION_REQUIRED');
  const proof=await runBotHostCommand({action:'authorize',id,ownerId:owner});
  const healthy=proof.sourceObservers?.filter((r:any)=>!r.revoked_at&&r.mode==='existing-observer'&&r.copy_enabled===true&&r.history_healthy===true&&r.last_heartbeat_at&&Date.now()-new Date(r.last_heartbeat_at).getTime()>=-5000&&Date.now()-new Date(r.last_heartbeat_at).getTime()<30000);
  // Already enabled in this fresh entitlement/source snapshot: no second
  // transaction is needed to re-enable an unchanged observer.
  if(healthy?.length===1&&proof.sourceObservers?.filter((r:any)=>!r.revoked_at&&r.mode==='existing-observer').length===1){result={sourceEnabled:true,reused:true};break;}
  const {robotBuildsTable}=await import('@workspace/db');const {enableObserver,lockMentor}=await import('./ea-builder/routing');
  result=await db.transaction(async tx=>{await lockMentor(tx,proof.mentor_id);
   const robots=await tx.select().from(robotBuildsTable).where(eq(robotBuildsTable.mentorId,proof.mentor_id)).for('update');
   const eligible=robots.filter(r=>!r.revokedAt&&r.templateVersion==='cloud-master-account-v1'&&r.mode==='existing-observer'&&proof.sources.some((a:any)=>a.login===r.sourceAccount&&a.server===r.sourceServer));
   if(eligible.length!==1)throw Error('MENTOR_SOURCE_NOT_READY');
   const robot=eligible[0];if(!robot.historyHealthy||!robot.lastHeartbeatAt||Date.now()-new Date(robot.lastHeartbeatAt).getTime()>30000)throw Error('MENTOR_SOURCE_NOT_READY');
   if(!robot.copyEnabled){const error=await enableObserver(tx,robot,true,true,true);if(error)throw Error('MENTOR_SOURCE_NOT_READY');}
   return {sourceEnabled:true};
  });break;
 }
 case 'renew':{
  validOwner();if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated')throw Error('PRODUCTION_AUTHORIZATION_REQUIRED');
  const c=await pool.connect();try{await c.query('BEGIN');await c.query('SELECT pg_advisory_xact_lock(hashtext($1))',['ea-bot-owner:'+owner]);
   const prior=(await c.query("SELECT c.session_hash,c.owner_credential_hash,c.consent_started_at,a.password FROM ea_bot_commands c JOIN ea_bot_runtime r ON r.command_id=c.id AND r.owner_id=c.owner_id JOIN app_access a ON a.id=c.owner_id WHERE c.id=$1 AND c.owner_id=$2 AND r.desired=true AND r.state='active' AND c.action='start' AND c.owner_credential_hash=$3",[id,owner,input.credentialHash])).rows[0];
   if(!prior||createHash('sha256').update(prior.password).digest('hex')!==input.credentialHash)throw Error('OWNER_SESSION_UNAVAILABLE');
   const {randomUUID}=await import('node:crypto');const next=randomUUID();
   await c.query("INSERT INTO ea_bot_commands(id,owner_id,action,session_hash,state,owner_credential_hash,consent_started_at) VALUES($1,$2,'start',$3,'pending',$4,$5)",[next,owner,prior.session_hash,prior.owner_credential_hash,prior.consent_started_at]);
   await c.query("UPDATE ea_bot_runtime SET command_id=$2,state='start_requested',error_code=NULL,expires_at=NULL,updated_at=clock_timestamp() WHERE owner_id=$1 AND command_id=$3",[owner,next,id]);
   await c.query('UPDATE client_settings SET copying_enabled=false,updated_at=clock_timestamp() WHERE client_id=$1',[owner]);await c.query('COMMIT');result={id:next,owner_id:owner,action:'start',state:'pending'};
  }catch(error){await c.query('ROLLBACK');throw error;}finally{c.release();}break;
 }
 case 'finish':{
  validOwner();if(!['active','stopped','blocked','held','expired'].includes(input.state)||!Array.isArray(input.aliases)||input.aliases.some((a:any)=>typeof a!=='string'||!/^[a-z][a-z0-9-]{0,47}$/.test(a))||!['OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED','DEMO_APPROVAL_REQUIRED','EMERGENCY_STOP_ACTIVE','WORKER_SESSION_UNAVAILABLE','SESSION_SUPERSEDED','EXECUTION_RECOVERY_REQUIRED',null].includes(input.errorCode??null))throw Error('INVALID_HOST_RESULT');
  const c=await pool.connect();try{await c.query('BEGIN');await c.query('SELECT pg_advisory_xact_lock(hashtext($1))',['ea-bot-owner:'+owner]);
   const applied=await c.query(`WITH applied AS (
    UPDATE ea_bot_runtime SET state=$3,desired=($3='active'),error_code=$4,aliases=$5::jsonb,expires_at=to_timestamp($6),updated_at=clock_timestamp()
    WHERE owner_id=$1 AND command_id=$2 AND ($3<>'active' OR desired=true) RETURNING owner_id
   ), settings AS (
    UPDATE client_settings SET copying_enabled=($3='active'),updated_at=clock_timestamp() WHERE client_id IN(SELECT owner_id FROM applied) RETURNING client_id
   ), command AS (
    UPDATE ea_bot_commands SET state=CASE WHEN EXISTS(SELECT 1 FROM applied) THEN $3 ELSE 'superseded' END,
    error_code=CASE WHEN EXISTS(SELECT 1 FROM applied) THEN $4 ELSE error_code END,updated_at=clock_timestamp() WHERE id=$2 RETURNING id
   ) SELECT EXISTS(SELECT 1 FROM applied) AS applied`,[owner,id,input.state,input.errorCode??null,JSON.stringify(input.aliases),input.expiresAt??null]);
   result={applied:applied.rows[0]?.applied===true};
   await c.query('COMMIT');}catch(e){await c.query('ROLLBACK');throw e;}finally{c.release();}break;
 }
 default:throw Error('INVALID_HOST_COMMAND');
 }

return result;
}
