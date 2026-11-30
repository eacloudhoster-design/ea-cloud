/** Root-only reconciliation of an existing authenticated read-only enrollment. No execution grant. */
import {pool} from '@workspace/db';
import {resolveAppSessionAccess} from './app-session-access';
import {readBoundAccount} from './mt5-account-status';
import {linkOwnedAccount,selectOwnedAccount} from './mt5-account-inventory';
import {bindClientAccount} from './bind-client-account';
import {encryptMT5Password} from './mt5-crypto';
import {uuidPattern} from './mt5-provisioning';
export async function inspectReadonlyEnrollment(id:string){
 if(!uuidPattern.test(id))throw Error('INVALID_RECONCILIATION');
 const row=(await pool.query("SELECT * FROM mt5_provisioning_requests WHERE id=$1 AND state='review_required' AND expires_at>now()",[id])).rows[0];
 if(!row)throw Error('ORIGINAL_ENROLLMENT_UNAVAILABLE');
 const owner=(await pool.query(row.owner_kind==='mentor'?'SELECT * FROM users WHERE id=$1':'SELECT * FROM app_access WHERE id=$1',[row.owner_id])).rows[0];
 if(!owner)throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
 if(row.owner_kind==='mentor'){
  if(owner.status!=='approved'||!['mentor','superadmin'].includes(owner.role))throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
  const newer=await pool.query("SELECT 1 FROM mt5_connections WHERE mentor_id=$1 AND connected_at>$2 UNION ALL SELECT 1 FROM mt5_account_inventory_audit a JOIN mt5_account_inventory i ON i.id=a.account_id WHERE i.owner_kind='mentor' AND i.owner_id=$1 AND a.observed_at>$2 AND a.event IN ('selected','disconnected') LIMIT 1",[row.owner_id,row.created_at]);
  if(newer.rows.length)throw Error('SOURCE_SELECTION_CHANGED');
 }else{
  const access=await resolveAppSessionAccess({status:owner.status,email:owner.email,mentorId:owner.mentor_id,licenseKey:owner.license_key});
  if('code' in access)throw Error('OWNER_ENTITLEMENT_UNAVAILABLE');
 }
 const latest=(await pool.query('SELECT id FROM mt5_provisioning_requests WHERE owner_kind=$1 AND owner_id=$2 ORDER BY created_at DESC LIMIT 1',[row.owner_kind,row.owner_id])).rows[0];
 if(latest?.id!==id)throw Error('ENROLLMENT_SUPERSEDED');
 return row;
}
export async function finalizeReadonlyEnrollment(id:string,password:string){
 const row=await inspectReadonlyEnrollment(id);
 const owner={kind:row.owner_kind as 'mentor'|'client',id:row.owner_id};
 const proof=await readBoundAccount(row.login,row.server,password,owner);
 if(proof.read_only!==true||proof.execution_enabled!==false||proof.role!==row.owner_kind||proof.broker!==row.broker||(row.account_mode!=='auto'&&row.account_mode!==proof.account_mode)||(proof.account_mode==='live'&&process.env.MT5_LIVE_READONLY_ACCOUNTS!=='1'))throw Error('READONLY_PROOF_REQUIRED');
 await inspectReadonlyEnrollment(id);
 if(row.owner_kind==='mentor'){
  const linked=await linkOwnedAccount(owner,{login:row.login,server:row.server,password,broker:row.broker});await selectOwnedAccount(owner,linked.id);
 }else await bindClientAccount(row.owner_id,{login:row.login,server:row.server,broker:row.broker},encryptMT5Password(password),{pauseCopying:true});
 const changed=await pool.query("WITH changed AS (UPDATE mt5_provisioning_requests SET state='connected',account_mode=$2,error_code=NULL,encrypted_password=NULL,updated_at=now() WHERE id=$1 AND state='review_required' AND expires_at>now() RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,'connected' FROM changed RETURNING request_id",[id,proof.account_mode]);
 if(changed.rows.length!==1)throw Error('ENROLLMENT_CHANGED_REVIEW_REQUIRED');
 return {connected:true,executionEnabled:false,accountMode:proof.account_mode};
}
