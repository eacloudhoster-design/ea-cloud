import {pool} from '@workspace/db';
import {selectedMentorAccount} from './mentor-source-account';
import {readBoundAccount} from './mt5-account-status';
import {decryptMT5Password} from './mt5-crypto';
/** Private root maintenance: renew proof only after real broker identity succeeds.
 * No source activation, licence changes, execution grant or order operation.
 */
export async function refreshMasterVerification(after:unknown){
 const cursor=typeof after==='string'&&/^[0-9a-f-]{36}$/i.test(after)?after:'';
 const row=(await pool.query(`SELECT i.* FROM mt5_account_inventory i JOIN users u ON u.id=i.owner_id
 WHERE i.owner_kind='mentor' AND i.account_role='mentor' AND i.state='linked'
 AND u.status='approved' AND u.role IN ('mentor','superadmin') AND i.verified_at IS NOT NULL
 AND i.verified_at<now()-interval '1 hour'
 ORDER BY CASE WHEN i.id::text>$1 THEN 0 ELSE 1 END,i.id LIMIT 1`,[cursor])).rows[0];
 if(!row)return {checkedId:null,refreshed:false};
 const result={checkedId:row.id,refreshed:false};
 try{
  const selected=await selectedMentorAccount(row.owner_id);
  if(!selected||String(selected.login)!==row.login||selected.server!==row.server)return result;
  const proof=await readBoundAccount(row.login,row.server,decryptMT5Password(row.encrypted_password),{kind:'mentor',id:row.owner_id});
  if(!proof.success||!proof.connected||proof.simulation!==false||proof.role!=='mentor'||proof.read_only!==true||proof.execution_enabled!==false||String(proof.login)!==row.login||proof.server!==row.server||proof.broker!==row.broker||proof.account_mode!==row.account_mode)return result;
  const current=await selectedMentorAccount(row.owner_id);
  if(!current||String(current.login)!==row.login||current.server!==row.server)return result;
  const updated=await pool.query(`UPDATE mt5_account_inventory i SET verified_at=now()
   WHERE i.id=$1 AND i.owner_kind='mentor' AND i.owner_id=$2 AND i.state='linked'
   AND i.login=$3 AND i.server=$4 AND i.broker=$5 AND i.account_mode=$6 AND i.encrypted_password=$7
   AND EXISTS(SELECT 1 FROM users u WHERE u.id=i.owner_id AND u.status='approved' AND u.role IN ('mentor','superadmin')) RETURNING i.id`,[row.id,row.owner_id,row.login,row.server,row.broker,row.account_mode,row.encrypted_password]);
  return {...result,refreshed:updated.rows.length===1};
 }catch{return result;}
}
