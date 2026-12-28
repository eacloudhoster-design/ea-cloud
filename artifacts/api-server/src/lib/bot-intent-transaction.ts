/** Short authenticated intent transaction; all owner/Stop fences stay serialized. */
import {createHash,randomUUID} from 'node:crypto';
import {pool} from '@workspace/db';
import {withPoolClient} from '../../../../lib/db/src/pool';
import {freshBotSession} from './bot-session-queue';
export async function authenticatedBotIntent(clientId:number,token:string,enabled:boolean,updates:Record<string,unknown>,expectedCommandId?:string){
 const names:Record<string,string>={lotMode:'lot_mode',fixedLotSize:'fixed_lot_size',riskPercent:'risk_percent',lotMultiplier:'lot_multiplier',maxDailyDrawdown:'max_daily_drawdown',maxOpenTrades:'max_open_trades',maxLotSize:'max_lot_size',symbolFilters:'symbol_filters'};
 const entries=Object.entries(updates);if(entries.some(([key])=>!names[key]))throw Error('INVALID_BOT_SETTINGS');
 if(expectedCommandId!==undefined&&!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(expectedCommandId))throw Error('BOT_CONTROL_CHANGED');
 const hash=createHash('sha256').update(token).digest('hex'),id=randomUUID();
 return withPoolClient(pool,async c=>{try{
  await c.query('BEGIN');
  if(enabled)await c.query("SET LOCAL lock_timeout = '3s'");
  await c.query('SELECT pg_advisory_xact_lock(hashtext($1))',['ea-bot-owner:'+clientId]);
  const proof=(await c.query(`SELECT a.password,b.credential_hash,r.command_id,r.desired,r.state,r.expires_at,r.updated_at,cs.copying_enabled,prior.owner_credential_hash
  FROM browser_sessions b JOIN app_access a ON a.id=b.account_id AND a.status='approved'
  LEFT JOIN ea_bot_runtime r ON r.owner_id=a.id LEFT JOIN client_settings cs ON cs.client_id=a.id
  LEFT JOIN ea_bot_commands prior ON prior.id=r.command_id AND prior.owner_id=a.id
  WHERE b.token_hash=$1 AND b.account_id=$2 AND b.kind='client' AND b.expires_at>now() AND b.absolute_expires_at>now()`,[hash,clientId])).rows[0];
  if(!proof||createHash('sha256').update(proof.password).digest('hex')!==proof.credential_hash)throw Error('OWNER_SESSION_UNAVAILABLE');
  if(expectedCommandId!==undefined&&proof.command_id!==expectedCommandId.toLowerCase())throw Error('BOT_CONTROL_CHANGED');
  const session={commandId:proof.command_id,desired:proof.desired,state:proof.state,expiresAt:proof.expires_at,updatedAt:proof.updated_at};
  if(enabled&&!entries.length&&proof.desired===true&&proof.owner_credential_hash===proof.credential_hash&&((proof.copying_enabled===true&&freshBotSession(session))||['start_requested','starting'].includes(proof.state))){await c.query('COMMIT');return session;}
  // A stale heartbeat is ambiguous. Require a confirmed Stop before
  // replacing an outstanding Start, even from a second settings screen.
  if(enabled&&['start_requested','starting','active','stop_requested','stopping'].includes(proof.state))throw Error('BOT_CONTROL_CHANGED');
  const parameters:any[]=[clientId,id,enabled?'start':'stop',hash,proof.credential_hash,enabled,enabled?'start_requested':'stop_requested'];
  const fields=entries.map(([key,value])=>{parameters.push(value);return names[key]+'=$'+parameters.length;});
  const scanner=!enabled&&process.env.EA_SCANNER_EXECUTION_QUEUE==='1'?`,scanner AS (UPDATE scanner_execution_requests SET state='blocked',error_code='STOP_REQUESTED',updated_at=clock_timestamp() WHERE owner_id=$1 AND state IN ('queued','preparing') RETURNING id)`:'';
  // The advisory lock is held through commit. A repeated Stop always creates a
  // new nonce, so a previously preparing Start cannot finish over that Stop.
  await c.query(`WITH settings AS (
   UPDATE client_settings SET copying_enabled=false,updated_at=clock_timestamp()${fields.length?','+fields.join(','):''} WHERE client_id=$1 RETURNING client_id
  ),command AS (
   INSERT INTO ea_bot_commands(id,owner_id,action,session_hash,state,owner_credential_hash,consent_started_at)
   VALUES($2,$1,$3,$4,'pending',$5,clock_timestamp()) RETURNING id
  ),runtime AS (
   INSERT INTO ea_bot_runtime(owner_id,command_id,desired,state) SELECT $1,id,$6,$7 FROM command
   ON CONFLICT(owner_id) DO UPDATE SET command_id=excluded.command_id,desired=excluded.desired,state=excluded.state,error_code=NULL,expires_at=NULL,updated_at=clock_timestamp() RETURNING command_id
  )${scanner} SELECT command_id FROM runtime`,parameters);
  await c.query('COMMIT');return {commandId:id,desired:enabled,state:enabled?'start_requested':'stop_requested'};
 }catch(error){await c.query('ROLLBACK');throw error;}});
}
