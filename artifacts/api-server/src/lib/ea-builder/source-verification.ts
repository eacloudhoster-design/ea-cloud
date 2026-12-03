import {sql,type SQLWrapper} from 'drizzle-orm';
import {mt5ConnectionsTable} from '@workspace/db';
/** Existing legacy/inventory proofs in the caller's fresh SQL snapshot. */
export function sourceVerificationPredicate(mentorId:number,account:string|SQLWrapper,server:string|SQLWrapper){
 if(typeof account==='string'&&(!Number.isSafeInteger(Number(account))||Number(account)<1))return sql<boolean>`false`;
 const safe=sql`CASE WHEN ${account} ~ '^[0-9]{1,16}$' THEN (${account})::numeric BETWEEN 1 AND 9007199254740991 ELSE false END`;
 return sql<boolean>`(${safe} AND (EXISTS(SELECT 1 FROM ${mt5ConnectionsTable} WHERE mentor_id=${mentorId} AND mt5_login::text=ltrim(${account},'0') AND mt5_server=${server} AND status='connected' AND connected_at>now()-interval '24 hours') OR EXISTS(SELECT 1 FROM mt5_account_inventory WHERE owner_kind='mentor' AND owner_id=${mentorId} AND account_role='mentor' AND login=${account} AND server=${server} AND state='linked' AND verified_at>now()-interval '24 hours')))`;
}
