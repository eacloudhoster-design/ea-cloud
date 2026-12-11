import {createHash} from 'node:crypto';
import {pool} from '@workspace/db';
import {validateAppSessionAccess} from './app-session-access';
import {automaticClientPolicy} from './copy-policy';
import {cloudSourceTemplateRevision} from './cloud-source-package';
import {formatTradeComment} from './trade-comment-format';
/** A single MVCC snapshot replaces repeated network reads, not authorization checks. */
const OWNER_SNAPSHOT_SQL=`WITH entitled AS (
 SELECT l.* FROM licenses l JOIN app_access a ON a.id=$2 WHERE
 (nullif(trim(a.license_key),'') IS NOT NULL AND l.key=trim(a.license_key)) OR
 (nullif(trim(a.license_key),'') IS NULL AND a.mentor_id IS NOT NULL AND lower(trim(a.email))<>'' AND l.mentor_id=a.mentor_id AND lower(trim(l.client_email))=lower(trim(a.email))))
 SELECT to_jsonb(a) AS client,to_jsonb(c) AS command,to_jsonb(s) AS settings,
 coalesce((SELECT json_agg(e) FROM entitled e),'[]') AS licences,
 coalesce((SELECT json_agg(u) FROM users u WHERE u.id IN(SELECT mentor_id FROM entitled)),'[]') AS mentors,
 coalesce((SELECT json_agg(p) FROM mentor_copy_policies p WHERE p.client_id=a.id),'[]') AS policies,
 coalesce((SELECT json_agg(i) FROM (SELECT login,server FROM mt5_account_inventory WHERE owner_kind='client' AND owner_id=a.id AND state='linked') i),'[]') AS owned,
 EXISTS(SELECT 1 FROM mt5_account_inventory WHERE ltrim(login,'0')=ltrim(s.mt5_login,'0') AND server=s.mt5_server) AS explicit_account,
 coalesce((SELECT json_agg(i) FROM (SELECT owner_id,login,server,account_role,state,verified_at FROM mt5_account_inventory WHERE owner_kind='mentor' AND owner_id IN(SELECT mentor_id FROM entitled)) i),'[]') AS sources,
 coalesce((SELECT json_agg(x) FROM (SELECT DISTINCT ON(i.owner_id) i.owner_id,i.login,i.server,i.state,t.observed_at FROM mt5_account_inventory i JOIN mt5_account_inventory_audit t ON t.account_id=i.id AND t.event='selected' WHERE i.owner_kind='mentor' AND i.owner_id IN(SELECT mentor_id FROM entitled) ORDER BY i.owner_id,t.observed_at DESC,t.id DESC) x),'[]') AS selections,
 coalesce((SELECT json_agg(o) FROM (SELECT mentor_id,source_account,source_server,token_hash,template_version,mode,copy_enabled,history_healthy,last_heartbeat_at,revoked_at FROM robot_builds WHERE mentor_id IN(SELECT mentor_id FROM entitled) AND template_version='cloud-master-account-v1') o),'[]') AS observers,
 coalesce((SELECT json_agg(x) FROM (SELECT DISTINCT ON(m.mentor_id) m.mentor_id,m.mt5_login,m.mt5_server,m.connected_at FROM mt5_connections m WHERE m.mentor_id IN(SELECT mentor_id FROM entitled) AND m.status='connected' ORDER BY m.mentor_id,m.connected_at DESC) x),'[]') AS legacy
 FROM app_access a JOIN ea_bot_commands c ON c.owner_id=a.id AND c.id=$1 AND c.action='start' AND c.owner_credential_hash IS NOT NULL
 JOIN ea_bot_runtime r ON r.owner_id=a.id AND r.command_id=c.id AND r.desired=true AND (NOT $3 OR r.state='active')
 LEFT JOIN client_settings s ON s.client_id=a.id WHERE a.id=$2`;
export async function botOwnerSnapshot(id:string,owner:number,activeOnly=false){
 const {rows}=await pool.query(OWNER_SNAPSHOT_SQL,[id,owner,activeOnly]);return validateOwnerSnapshot(rows[0],owner);
}
function validateOwnerSnapshot(v:any,owner:number){
 const a=v?.client;
 if(!a||v.command.owner_credential_hash!==createHash('sha256').update(a.password).digest('hex'))throw Error('OWNER_SESSION_UNAVAILABLE');
 const access=validateAppSessionAccess({status:a.status,email:a.email,mentorId:a.mentor_id,licenseKey:a.license_key},v.licences.map((l:any)=>({...l,mentorId:l.mentor_id,clientEmail:l.client_email,expiresAt:l.expires_at})));
 if('code' in access)throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
 const mentor=v.mentors.find((m:any)=>m.id===access.mentorId);
 if(!mentor||mentor.status!=='approved'||!['mentor','superadmin'].includes(mentor.role))throw Error('MENTOR_NOT_APPROVED');
 formatTradeComment(mentor.robot_name??'');
 const s=v.settings;if(!s?.mt5_connected)throw Error('ACCOUNT_NOT_CONNECTED');
 let policy=v.policies.find((p:any)=>p.mentor_id===access.mentorId);
 if(!policy&&process.env.EA_AUTOMATIC_LICENSE_ROUTING==='1'){
  const p=automaticClientPolicy({fixedLotSize:s.fixed_lot_size,maxLotSize:s.max_lot_size,maxOpenTrades:s.max_open_trades,maxDailyDrawdown:s.max_daily_drawdown});
  if(p)policy={enabled:true,max_lot_size:p.maxLotSize,max_exposure_lots:p.maxExposureLots,max_open_trades:p.maxOpenTrades,max_daily_drawdown:p.maxDailyDrawdown};
 }
 if(!policy||policy.enabled!==true)throw Error('MENTOR_ALLOCATION_REQUIRED');
 const owned=v.owned;if(!v.explicit_account)owned.push({login:s.mt5_login,server:s.mt5_server});
 const selectedOwned=owned.filter((i:any)=>i.login===s.mt5_login&&i.server===s.mt5_server);
 if(selectedOwned.length!==1)throw Error('ACCOUNT_NOT_CONNECTED');
 const selected=v.selections.find((i:any)=>i.owner_id===access.mentorId),legacy=v.legacy.find((i:any)=>i.mentor_id===access.mentorId);
 const master=selected&&(!legacy||new Date(selected.observed_at).getTime()>=new Date(legacy.connected_at).getTime())?(selected.state==='linked'?selected:null):legacy?{login:String(legacy.mt5_login),server:legacy.mt5_server}:null;
 const sources=v.sources.filter((i:any)=>i.owner_id===access.mentorId&&i.account_role==='mentor'&&i.state==='linked'&&i.verified_at&&master&&i.login===String(master.login)&&i.server===master.server).map((i:any)=>({login:i.login,server:i.server}));
 const sourceObservers=v.observers.filter((o:any)=>o.mentor_id===access.mentorId&&sources.some((s:any)=>s.login===o.source_account&&s.server===o.source_server));
 return {sourceObservers,sourceTemplateRevision:cloudSourceTemplateRevision(),sourceBotName:mentor.robot_name?.trim(),owner_id:owner,mentor_id:access.mentorId,owned:selectedOwned,policy,credentialHash:v.command.owner_credential_hash,settings:{maxLotSize:s.max_lot_size,maxOpenTrades:s.max_open_trades,maxDailyDrawdown:s.max_daily_drawdown,symbolFilters:s.symbol_filters},sources};
}

/** All currently active proofs in one MVCC statement; each tenant fails independently. */
export async function activeOwnerSnapshots(){
 const lateral=OWNER_SNAPSHOT_SQL.replaceAll('$1','outer_runtime.command_id').replaceAll('$2','outer_runtime.owner_id').replaceAll('$3','true');
 const {rows}=await pool.query(`SELECT outer_runtime.owner_id AS requested_owner,outer_runtime.command_id AS requested_command,outer_runtime.aliases,
 extract(epoch FROM outer_runtime.expires_at) AS expires_at,settings.copying_enabled,proof.*
 FROM ea_bot_runtime outer_runtime LEFT JOIN client_settings settings ON settings.client_id=outer_runtime.owner_id
 LEFT JOIN LATERAL (${lateral}) proof ON true WHERE outer_runtime.state='active' AND outer_runtime.desired=true`);
 return rows.map(row=>{
  const base={owner_id:row.requested_owner,command_id:row.requested_command,aliases:row.aliases,expires_at:row.expires_at,copying_enabled:row.copying_enabled};
  try{return {...base,proof:validateOwnerSnapshot(row,row.requested_owner)};}
  catch(error){const code=error instanceof Error?error.message:'';return {...base,error:['OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_NOT_APPROVED','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED','MENTOR_BOT_NAME_REQUIRED'].includes(code)?code:'OWNER_PROOF_UNAVAILABLE'};}
 });
}
