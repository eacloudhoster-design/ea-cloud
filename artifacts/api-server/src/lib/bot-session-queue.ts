/** Authenticated intent only. The root controller remains the execution authority. */
import {createHash,randomUUID} from 'node:crypto';
import {pool,db,clientSettingsTable} from '@workspace/db';
import {withPoolClient} from '../../../../lib/db/src/pool';
import {eq,sql} from 'drizzle-orm';
import {readSessionCookie} from './browser-session';
export function botSessionQueueEnabled(){return process.env.EA_BOT_SESSION_CONTROL==='queue';}
export async function botSessionStatus(clientId:number){
 const r=await pool.query('SELECT command_id,desired,state,error_code,expires_at,updated_at FROM ea_bot_runtime WHERE owner_id=$1',[clientId]);
 const row=r.rows[0];return row?{commandId:row.command_id,desired:row.desired,state:row.state,errorCode:row.error_code,expiresAt:row.expires_at,updatedAt:row.updated_at}:null;
}
/** One database snapshot prevents mixing pre-Start settings with post-Start runtime. */
export async function botSessionControls(clientId:number){
 const [row]=await db.select({settings:clientSettingsTable,session:sql<any>`(SELECT json_build_object('commandId',command_id,'desired',desired,'state',state,'errorCode',error_code,'expiresAt',expires_at,'updatedAt',updated_at,'ageMs',extract(epoch from clock_timestamp()-updated_at)*1000,'remainingMs',extract(epoch from expires_at-clock_timestamp())*1000) FROM ea_bot_runtime WHERE owner_id=${clientId})`}).from(clientSettingsTable).where(eq(clientSettingsTable.clientId,clientId)).limit(1);
 return row??{settings:undefined,session:null};
}
export async function queueBotSession(req:{headers:{cookie?:string};clientId:number},enabled:boolean,updates:Record<string,unknown>={},expectedCommandId?:string){
 const token=readSessionCookie(req,'client');if(!token)throw Error('BOT_SESSION_REQUIRED');
 if(process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'){const {authenticatedBotIntent}=await import('./bot-intent-transaction');return authenticatedBotIntent(req.clientId,token,enabled,updates,expectedCommandId);}
 const id=randomUUID(),hash=createHash('sha256').update(token).digest('hex');
 return withPoolClient(pool,async db=>{try{
  await db.query('BEGIN');
  if(enabled)await db.query("SET LOCAL lock_timeout = '3s'");
  await db.query('SELECT pg_advisory_xact_lock(hashtext($1))',['ea-bot-owner:'+req.clientId]);
  // A repair retry may replace only the exact intent the owner last submitted.
  // A newer Stop (including one from another device) must always win.
  if(expectedCommandId!==undefined){
   if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(expectedCommandId))throw Error('BOT_CONTROL_CHANGED');
   const current=(await db.query('SELECT command_id FROM ea_bot_runtime WHERE owner_id=$1',[req.clientId])).rows[0];
   if(current?.command_id!==expectedCommandId.toLowerCase())throw Error('BOT_CONTROL_CHANGED');
  }
  // Legacy demo commands are tied to a browser session. Never transfer
  // ownership to another browser or replace a pending/active Start.
  if(enabled){
   const current=(await db.query(`SELECT r.command_id, r.desired, r.state, expires_at, r.updated_at,
      c.session_hash=$2 AS same_session, cs.copying_enabled
      FROM ea_bot_runtime r JOIN ea_bot_commands c ON c.id=r.command_id AND c.owner_id=r.owner_id
      LEFT JOIN client_settings cs ON cs.client_id=r.owner_id
      WHERE r.owner_id=$1 AND r.state IN ('start_requested','starting','active','stopping','stop_requested')`,[req.clientId,hash])).rows[0];
   if(current){
    const session={commandId:current.command_id,desired:current.desired,state:current.state,expiresAt:current.expires_at,updatedAt:current.updated_at};
    if(!current.desired||!current.same_session||Object.keys(updates).length||(current.state==='active'&&(!current.copying_enabled||!freshBotSession(session))))throw Error('BOT_CONTROL_CHANGED');
    await db.query('COMMIT');return session;
   }
  }
  // A queued Start is not copying permission. Stop revokes preference immediately.
  const names:Record<string,string>={lotMode:'lot_mode',fixedLotSize:'fixed_lot_size',riskPercent:'risk_percent',lotMultiplier:'lot_multiplier',maxDailyDrawdown:'max_daily_drawdown',maxOpenTrades:'max_open_trades',maxLotSize:'max_lot_size',symbolFilters:'symbol_filters'};
  const entries=Object.entries(updates);if(entries.some(([k])=>!names[k]))throw Error('INVALID_BOT_SETTINGS');
  const set=entries.map(([k],i)=>names[k]+'=$'+(i+2));
  await db.query('UPDATE client_settings SET copying_enabled=false,updated_at=clock_timestamp()'+(set.length?','+set.join(','):'')+' WHERE client_id=$1',[req.clientId,...entries.map(([,v])=>v)]);
  if(process.env.EA_BOT_AUTHORIZATION_MODE==='authenticated'){
   const proof=await db.query("SELECT s.credential_hash,a.password FROM browser_sessions s JOIN app_access a ON a.id=s.account_id WHERE s.token_hash=$1 AND s.account_id=$2 AND s.kind='client' AND s.expires_at>now() AND s.absolute_expires_at>now()",[hash,req.clientId]);
   const owner=proof.rows[0];if(!owner||createHash('sha256').update(owner.password).digest('hex')!==owner.credential_hash)throw Error('OWNER_SESSION_UNAVAILABLE');
   await db.query("INSERT INTO ea_bot_commands(id,owner_id,action,session_hash,state,owner_credential_hash,consent_started_at) VALUES($1,$2,$3,$4,'pending',$5,clock_timestamp())",[id,req.clientId,enabled?'start':'stop',hash,owner.credential_hash]);
  }else await db.query("INSERT INTO ea_bot_commands(id,owner_id,action,session_hash,state) VALUES($1,$2,$3,$4,'pending')",[id,req.clientId,enabled?'start':'stop',hash]);
  await db.query("INSERT INTO ea_bot_runtime(owner_id,command_id,desired,state) VALUES($1,$2,$3,$4) ON CONFLICT(owner_id) DO UPDATE SET command_id=excluded.command_id,desired=excluded.desired,state=excluded.state,error_code=NULL,expires_at=NULL,updated_at=clock_timestamp()",[req.clientId,id,enabled,enabled?'start_requested':'stop_requested']);
  if(!enabled&&process.env.EA_SCANNER_EXECUTION_QUEUE==='1')await db.query("UPDATE scanner_execution_requests SET state='blocked',error_code='STOP_REQUESTED',updated_at=clock_timestamp() WHERE owner_id=$1 AND state IN ('queued','preparing')",[req.clientId]);
  await db.query('COMMIT');return {commandId:id,desired:enabled,state:enabled?'start_requested':'stop_requested'};
 }catch(e){await db.query('ROLLBACK');throw e;}});
}

export function botSessionActivation(session:any){
 if(!session||!['blocked','held','expired'].includes(session.state))return null;
 const reason:Record<string,string>={MENTOR_ALLOCATION_REQUIRED:'MENTOR_AUTHORIZATION_REQUIRED',EMERGENCY_STOP_ACTIVE:'EMERGENCY_STOP_ACTIVE',DEMO_APPROVAL_REQUIRED:'WORKER_EXECUTION_DISABLED',EXECUTION_RECOVERY_REQUIRED:'RECOVERY_HOLD',ACCOUNT_NOT_CONNECTED:'ACCOUNT_NOT_CONNECTED',OWNER_SESSION_UNAVAILABLE:'STATUS_UNAVAILABLE',OWNER_ENTITLEMENT_UNAVAILABLE:'STATUS_UNAVAILABLE'};
 return {reason:reason[session.errorCode]??'WORKER_EXECUTION_DISABLED',error:session.state==='expired'?'The authorized demo session has expired.':'The execution controller could not authorize this session.',action:'Review the owner-approved session, account policy and safety state before starting again.'};
}
export function freshBotSession(session:any){return session?.state==='active'&&Number.isFinite(Date.parse(session.expiresAt))&&Date.parse(session.expiresAt)>Date.now()&&Number.isFinite(Date.parse(session.updatedAt))&&Date.now()-Date.parse(session.updatedAt)>=-5000&&Date.now()-Date.parse(session.updatedAt)<15000;}

/** Unknown/stale readiness is not an authenticated Stop. */
export function confirmedBotSession(session:any,copyingEnabled:boolean){
 if(!session)return copyingEnabled!==true;
 if(session.state==='active')return copyingEnabled===true&&freshBotSession(session);
 return ['stopped','blocked','held','expired'].includes(session.state)&&copyingEnabled!==true;
}
