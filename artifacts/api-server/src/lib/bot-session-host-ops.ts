import {createHash} from 'node:crypto';
import {pool,db,appAccessTable} from '@workspace/db';
import {eq} from 'drizzle-orm';
import {resolveAppSessionAccess} from './app-session-access';
import {validateCopyPolicy} from './copy-policy';
export async function runBotHostCommand(input:any){
const id=input.id,owner=input.ownerId;
const validOwner=()=>{if(!Number.isSafeInteger(owner)||owner<=0)throw Error('INVALID_HOST_COMMAND');};
let result:any;
switch(input.action){
 case 'inspect-readonly-enrollment':{
  const {inspectReadonlyEnrollment}=await import('./reconcile-readonly-enrollment');const r=await inspectReadonlyEnrollment(input.requestId);
  result={requestId:r.id,ownerKind:r.owner_kind,ownerId:r.owner_id,login:r.login,server:r.server,broker:r.broker,accountMode:r.account_mode,executionEnabled:false};break;
 }
 case 'finalize-readonly-enrollment':{
  const {finalizeReadonlyEnrollment}=await import('./reconcile-readonly-enrollment');result=await finalizeReadonlyEnrollment(input.requestId,input.password);break;
 }
 case 'provision-once':{
  const {expireQueuedProvisioning,processNextProvisioning,recoverAbandonedProvisioning}=await import('./mt5-provisioning-consumer');const {createDedicatedWorkerPort}=await import('./mt5-provisioning-port');
  const port=createDedicatedWorkerPort();await expireQueuedProvisioning();await recoverAbandonedProvisioning(port);result=await processNextProvisioning(port);break;
 }
 case 'poll':result=(await pool.query("SELECT c.id,c.owner_id,c.action,c.state FROM ea_bot_commands c JOIN ea_bot_runtime r ON r.command_id=c.id AND r.owner_id=c.owner_id WHERE c.state IN ('pending','claimed') ORDER BY CASE WHEN c.action='stop' THEN 0 ELSE 1 END,c.sequence LIMIT 64")).rows;break;
 case 'heartbeat':validOwner();await pool.query("UPDATE ea_bot_runtime SET updated_at=clock_timestamp() WHERE owner_id=$1 AND command_id=$2 AND state='active'",[owner,id]);result={updated:true};break;
 case 'watch':result=(await pool.query("SELECT r.owner_id,r.command_id,r.state,r.aliases,c.copying_enabled,extract(epoch FROM r.expires_at) expires_at FROM ea_bot_runtime r LEFT JOIN client_settings c ON c.client_id=r.owner_id WHERE r.state IN ('active','starting','stopping')")).rows;break;
 case 'claim':{
  validOwner();const r=await pool.query("UPDATE ea_bot_commands c SET state='claimed',updated_at=clock_timestamp() FROM ea_bot_runtime r WHERE c.id=$1 AND c.owner_id=$2 AND c.state='pending' AND r.command_id=c.id RETURNING c.action",[id,owner]);
  if(r.rows.length)await pool.query("UPDATE ea_bot_runtime SET state=$3,updated_at=clock_timestamp() WHERE owner_id=$1 AND command_id=$2",[owner,id,r.rows[0].action==='start'?'starting':'stopping']);result={claimed:r.rows.length===1};break;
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
 case 'validate-active':
 case 'authorize':{
  validOwner();const r=await pool.query("SELECT c.session_hash,c.created_at,s.credential_hash FROM ea_bot_commands c JOIN browser_sessions s ON s.token_hash=c.session_hash AND s.account_id=c.owner_id AND s.kind='client' WHERE c.id=$1 AND c.owner_id=$2 AND c.action='start' AND s.expires_at>now() AND s.absolute_expires_at>now() AND ($3 OR c.created_at>now()-interval '2 minutes') AND (NOT $3 OR EXISTS(SELECT 1 FROM ea_bot_runtime r WHERE r.command_id=c.id AND r.owner_id=c.owner_id AND r.state='active' AND r.desired=true))",[id,owner,input.action==='validate-active']);
  const [client]=await db.select().from(appAccessTable).where(eq(appAccessTable.id,owner)).limit(1);
  if(!r.rows[0]||!client||r.rows[0].credential_hash!==createHash('sha256').update(client.password).digest('hex'))throw Error('OWNER_SESSION_UNAVAILABLE');
  const access=await resolveAppSessionAccess(client);if('code' in access)throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
  const policy=(await pool.query('SELECT * FROM mentor_copy_policies WHERE mentor_id=$1 AND client_id=$2 AND enabled=true',[access.mentorId,owner])).rows[0];if(!policy)throw Error('MENTOR_ALLOCATION_REQUIRED');
  const settings=(await pool.query('SELECT mt5_login,mt5_server,mt5_connected FROM client_settings WHERE client_id=$1',[owner])).rows[0];if(!settings?.mt5_connected)throw Error('ACCOUNT_NOT_CONNECTED');
  const owned=(await pool.query("SELECT login,server FROM mt5_account_inventory WHERE owner_kind='client' AND owner_id=$1 AND state='linked'",[owner])).rows;
  const explicit=await pool.query("SELECT 1 FROM mt5_account_inventory WHERE ltrim(login,'0')=ltrim($1,'0') AND server=$2 LIMIT 1",[settings.mt5_login,settings.mt5_server]);if(!explicit.rows.length)owned.push({login:settings.mt5_login,server:settings.mt5_server});
  result={owner_id:owner,mentor_id:access.mentorId,owned,policy};break;
 }
 case 'finish':{
  validOwner();if(!['active','stopped','blocked','held','expired'].includes(input.state)||!Array.isArray(input.aliases)||input.aliases.some((a:any)=>typeof a!=='string'||!/^[a-z][a-z0-9-]{0,47}$/.test(a))||!['OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED','DEMO_APPROVAL_REQUIRED','EMERGENCY_STOP_ACTIVE','WORKER_SESSION_UNAVAILABLE','SESSION_SUPERSEDED','EXECUTION_RECOVERY_REQUIRED',null].includes(input.errorCode??null))throw Error('INVALID_HOST_RESULT');
  const c=await pool.connect();try{await c.query('BEGIN');await c.query('SELECT pg_advisory_xact_lock(hashtext($1))',['ea-bot-owner:'+owner]);
   const rows=await c.query('SELECT command_id FROM ea_bot_runtime WHERE owner_id=$1 FOR UPDATE',[owner]);
   if(rows.rows[0]?.command_id!==id){await c.query("UPDATE ea_bot_commands SET state='superseded',updated_at=clock_timestamp() WHERE id=$1",[id]);result={applied:false};}
   else{await c.query('UPDATE client_settings SET copying_enabled=$2,updated_at=clock_timestamp() WHERE client_id=$1',[owner,input.state==='active']);await c.query('UPDATE ea_bot_commands SET state=$2,error_code=$3,updated_at=clock_timestamp() WHERE id=$1',[id,input.state,input.errorCode??null]);await c.query('UPDATE ea_bot_runtime SET state=$3,desired=($3=\'active\'),error_code=$4,aliases=$5::jsonb,expires_at=to_timestamp($6),updated_at=clock_timestamp() WHERE owner_id=$1 AND command_id=$2',[owner,id,input.state,input.errorCode??null,JSON.stringify(input.aliases),input.expiresAt??null]);result={applied:true};}
   await c.query('COMMIT');}catch(e){await c.query('ROLLBACK');throw e;}finally{c.release();}break;
 }
 default:throw Error('INVALID_HOST_COMMAND');
 }

return result;
}
