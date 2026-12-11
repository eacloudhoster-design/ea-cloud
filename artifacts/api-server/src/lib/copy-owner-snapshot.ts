/** Fresh ownership facts for the private root permit issuer; no credentials leave Node. */
import {createHash} from 'node:crypto';
import {pool} from '@workspace/db';
export async function copyOwnerSnapshot(){
 const {rows}=await pool.query(`WITH authorised AS (SELECT a.id AS owner_id,a.password,c.owner_credential_hash,
 s.mt5_login AS selected_login,s.mt5_server AS selected_server
 FROM ea_bot_runtime r JOIN ea_bot_commands c ON c.id=r.command_id AND c.owner_id=r.owner_id AND c.action='start'
 JOIN app_access a ON a.id=r.owner_id AND a.status='approved'
 JOIN client_settings s ON s.client_id=a.id AND s.mt5_connected=true
 WHERE r.desired=true AND r.state IN ('starting','active')
 AND s.mt5_login ~ '^[0-9]+$' AND s.mt5_server IS NOT NULL
 AND EXISTS(SELECT 1 FROM licenses l JOIN users mentor ON mentor.id=l.mentor_id AND mentor.status='approved' AND mentor.role IN ('mentor','superadmin')
 WHERE ((nullif(trim(a.license_key),'') IS NOT NULL AND l.key=trim(a.license_key)) OR (nullif(trim(a.license_key),'') IS NULL AND a.mentor_id IS NOT NULL AND l.mentor_id=a.mentor_id AND lower(trim(l.client_email))=lower(trim(a.email)) AND lower(trim(a.email))<>''))
 AND (a.mentor_id IS NULL OR l.mentor_id=a.mentor_id)
 AND ((nullif(trim(l.client_email),'') IS NOT NULL AND lower(trim(l.client_email))=lower(trim(a.email))) OR (nullif(trim(l.client_email),'') IS NULL AND nullif(trim(a.license_key),'') IS NOT NULL AND a.mentor_id IS NOT NULL))
 AND lower(trim(l.status))='active' AND (l.expires_at IS NULL OR l.expires_at>now())))
 SELECT a.owner_id,a.password,a.owner_credential_hash,i.login,i.server,i.broker,i.account_mode AS mode
 FROM authorised a JOIN mt5_account_inventory i ON i.owner_kind='client' AND i.owner_id=a.owner_id AND i.account_role='client' AND i.state='linked'
 WHERE NOT EXISTS(SELECT 1 FROM mt5_account_inventory other WHERE ltrim(other.login,'0')=ltrim(i.login,'0') AND other.server=i.server AND (other.owner_kind<>'client' OR other.owner_id<>a.owner_id OR other.account_role<>'client' OR other.state<>'linked'))
 UNION ALL
 SELECT a.owner_id,a.password,a.owner_credential_hash,a.selected_login,a.selected_server,NULL AS broker,NULL AS mode FROM authorised a
 WHERE NOT EXISTS(SELECT 1 FROM mt5_account_inventory i WHERE ltrim(i.login,'0')=ltrim(a.selected_login,'0') AND i.server=a.selected_server)`);
 const approved=new Map<string,any>(),conflicts=new Set<string>();
 for(const row of rows){
  if(!row.password||createHash('sha256').update(row.password).digest('hex')!==row.owner_credential_hash)continue;
  const login=Number(row.login);if(!Number.isSafeInteger(login)||login<=0)continue;
  const key=JSON.stringify([login,row.server]),previous=approved.get(key);
  if(previous&&previous.owner_id!==row.owner_id){conflicts.add(key);continue;}
  approved.set(key,{login,server:row.server,broker:row.broker,mode:row.mode,role:'client',owner_kind:'client',owner_id:row.owner_id});
 }
 return {protocol:'ea-fresh-copy-owners-v1',observed_at:Date.now()/1000,accounts:[...approved].filter(([key])=>!conflicts.has(key)).map(([,v])=>v)};
}
